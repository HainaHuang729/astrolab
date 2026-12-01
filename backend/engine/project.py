"""Non-destructive `.astrolab` ZIP project serialization & deterministic pipeline/mask/snapshot restoration."""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

import numpy as np

from backend.engine.image_wcs import image_wcs, replace_image_wcs
from backend.state import Document, HistoryEntry, SnapshotBranch


def _encode_npy(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    np.save(buf, arr.astype(np.float32, copy=False), allow_pickle=False)
    return buf.getvalue()


def _decode_npy(raw: bytes) -> np.ndarray:
    buf = io.BytesIO(raw)
    return np.load(buf, allow_pickle=False).astype(np.float32)


def save_project_bytes(doc: Document) -> bytes:
    """Serialize a Document's initial frame, header, STF, parametric/raster masks, history, and snapshots into `.astrolab` ZIP."""
    doc.capture_current_wcs()
    buf = io.BytesIO()
    steps_meta: list[dict[str, Any]] = []
    snapshots_meta: list[dict[str, Any]] = []

    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("initial.npy", _encode_npy(doc.history[0].data))
        for idx, entry in enumerate(doc.history[1:], start=1):
            has_mask = entry.mask_snapshot is not None
            if has_mask and entry.mask_snapshot is not None:
                zf.writestr(f"mask_{idx}.npy", _encode_npy(entry.mask_snapshot))
            has_data = not bool(entry.op)
            if has_data:
                zf.writestr(f"step_{idx}.npy", _encode_npy(entry.data))
            steps_meta.append(
                {
                    "label": entry.label,
                    "op": entry.op,
                    "params": entry.params,
                    "enabled": entry.enabled,
                    "mask_inverted": entry.mask_inverted,
                    "mask_spec": entry.mask_spec,
                    "has_mask": has_mask,
                    "has_data": has_data,
                    "wcs": entry.wcs,
                }
            )

        for s_idx, snap in enumerate(doc.snapshots, start=1):
            zf.writestr(f"snap_{s_idx}.npy", _encode_npy(snap.entry.data))
            snapshots_meta.append(
                {
                    "id": snap.id,
                    "name": snap.name,
                    "created_at": snap.created_at,
                    "stf_enabled": snap.stf_enabled,
                    "stf_linked": snap.stf_linked,
                    "stf_params": snap.stf_params,
                    "viewport_adjust": snap.viewport_adjust,
                    "steps_meta": snap.steps_meta,
                    "wcs": snap.entry.wcs,
                    "file": f"snap_{s_idx}.npy",
                }
            )

        manifest = {
            "version": "9.0",
            "name": doc.name,
            "header": doc.header,
            "initial_wcs": doc.history[0].wcs,
            "stf_enabled": doc.stf_enabled,
            "stf_linked": doc.stf_linked,
            "stf_params": doc.stf_params,
            "mask_spec": doc.mask_spec,
            "mask_enabled": doc.mask_enabled,
            "mask_inverted": doc.mask_inverted,
            "mask_show_overlay": doc.mask_show_overlay,
            "history_index": doc.history_index,
            "steps": steps_meta,
            "snapshots": snapshots_meta,
        }
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    return buf.getvalue()


def load_project_bytes(raw: bytes, workspace_registry: Any) -> Document:
    """Restore a `.astrolab` archive into the WorkspaceState by replaying registered operations, masks, and snapshots."""
    try:
        zf_ctx = zipfile.ZipFile(io.BytesIO(raw), mode="r")
    except zipfile.BadZipFile as exc:
        raise ValueError("无效的 .astrolab 工程文件（非 ZIP 格式）") from exc

    with zf_ctx as zf:
        names = set(zf.namelist())
        if "manifest.json" not in names or "initial.npy" not in names:
            raise ValueError("工程文件缺少 manifest.json 或 initial.npy")
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        initial_data = _decode_npy(zf.read("initial.npy"))

        steps = manifest.get("steps") or []
        has_history_wcs = "initial_wcs" in manifest
        source_header = dict(manifest.get("header") or {})
        if not has_history_wcs:
            # Older archives only stored the active WCS. It may describe the source or
            # a subsequently solved geometry. An enabled crop or rotation makes that ambiguous.
            spatial_history = [*steps]
            for snapshot in manifest.get("snapshots") or []:
                spatial_history.extend(snapshot.get("steps_meta") or [])
            if any(step.get("enabled", True) and step.get("op") in {"geometry", "auto_crop"}
                   for step in spatial_history):
                source_header = replace_image_wcs(source_header, {})

        doc = workspace_registry.create_document(
            name=str(manifest.get("name", "Restored_Project.fits")),
            data=initial_data,
            header=source_header,
            stf_enabled=bool(manifest.get("stf_enabled", True)),
            stf_linked=bool(manifest.get("stf_linked", True)),
        )
        try:
            if has_history_wcs:
                doc.history[0].wcs = dict(manifest["initial_wcs"])
            if manifest.get("stf_params"):
                doc.stf_params = manifest["stf_params"]
            if manifest.get("mask_spec"):
                doc.mask_spec = dict(manifest["mask_spec"])
            doc.mask_enabled = bool(manifest.get("mask_enabled", True))
            doc.mask_inverted = bool(manifest.get("mask_inverted", False))
            doc.mask_show_overlay = bool(manifest.get("mask_show_overlay", False))

            for idx, st in enumerate(steps, start=1):
                mask_snap = None
                if st.get("has_mask") and f"mask_{idx}.npy" in names:
                    mask_snap = _decode_npy(zf.read(f"mask_{idx}.npy"))
                step_data = (
                    _decode_npy(zf.read(f"step_{idx}.npy"))
                    if st.get("has_data") and f"step_{idx}.npy" in names
                    else initial_data
                )
                doc.history.append(
                    HistoryEntry(
                        label=str(st.get("label", st.get("op", f"Step {idx}"))),
                        params=dict(st.get("params") or {}),
                        data=step_data,
                        op=str(st.get("op", "")),
                        enabled=bool(st.get("enabled", True)),
                        mask_snapshot=mask_snap,
                        mask_inverted=bool(st.get("mask_inverted", False)),
                        mask_spec=dict(st["mask_spec"]) if st.get("mask_spec") else None,
                        wcs=st.get("wcs", image_wcs(doc.header)),
                    )
                )

            for sm in manifest.get("snapshots") or []:
                s_file = sm.get("file", "")
                if s_file and s_file in names:
                    s_arr = _decode_npy(zf.read(s_file))
                    s_entry = HistoryEntry(
                        label=str(sm.get("name", "快照")), params={}, data=s_arr,
                        wcs=sm.get("wcs", image_wcs(doc.header) if s_arr.shape[:2] == initial_data.shape[:2] else {}),
                    )
                    doc.snapshots.append(
                        SnapshotBranch(
                            id=str(sm.get("id", "snap")),
                            name=str(sm.get("name", "快照")),
                            created_at=float(sm.get("created_at", 0.0)),
                            entry=s_entry,
                            stf_enabled=bool(sm.get("stf_enabled", True)),
                            stf_linked=bool(sm.get("stf_linked", True)),
                            stf_params=dict(sm.get("stf_params") or {}),
                            viewport_adjust=dict(sm.get("viewport_adjust") or {}),
                            steps_meta=list(sm.get("steps_meta") or []),
                        )
                    )

            target_idx = int(manifest.get("history_index", len(doc.history) - 1))
            doc.history_index = max(0, min(target_idx, len(doc.history) - 1))
            doc.replay_pipeline(rebuild_wcs=not has_history_wcs)
            if doc.stf_enabled and not manifest.get("stf_params"):
                doc.refresh_auto_stf()
        except Exception:
            workspace_registry.delete_doc(doc.id)
            raise
        return doc
