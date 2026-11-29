"""Non-destructive `.astrolab` ZIP project serialization & deterministic pipeline restoration."""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any

import numpy as np

from backend.state import Document, HistoryEntry


def _encode_npy(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    np.save(buf, arr.astype(np.float32, copy=False), allow_pickle=False)
    return buf.getvalue()


def _decode_npy(raw: bytes) -> np.ndarray:
    buf = io.BytesIO(raw)
    return np.load(buf, allow_pickle=False).astype(np.float32)


def save_project_bytes(doc: Document) -> bytes:
    """Serialize a Document's initial frame, header, STF, masks, and full editable history into `.astrolab` ZIP bytes."""
    buf = io.BytesIO()
    steps_meta: list[dict[str, Any]] = []
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("initial.npy", _encode_npy(doc.history[0].data))
        for idx, entry in enumerate(doc.history[1:], start=1):
            has_mask = entry.mask_snapshot is not None
            if has_mask and entry.mask_snapshot is not None:
                zf.writestr(f"mask_{idx}.npy", _encode_npy(entry.mask_snapshot))
            # If an entry has no registered op, persist its binary snapshot so even arbitrary images survive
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
                    "has_mask": has_mask,
                    "has_data": has_data,
                }
            )

        manifest = {
            "version": "4.5",
            "name": doc.name,
            "header": doc.header,
            "stf_enabled": doc.stf_enabled,
            "stf_linked": doc.stf_linked,
            "stf_params": doc.stf_params,
            "history_index": doc.history_index,
            "steps": steps_meta,
        }
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    return buf.getvalue()


def load_project_bytes(raw: bytes, workspace_registry: Any) -> Document:
    """Restore a `.astrolab` archive into the WorkspaceState by replaying registered operations."""
    try:
        zf_ctx = zipfile.ZipFile(io.BytesIO(raw), mode="r")
    except zipfile.BadZipFile as exc:
        raise ValueError("无效的 .astrolab 工程文件（非 ZIP 格式）") from exc

    with zf_ctx as zf:
        if "manifest.json" not in zf.namelist() or "initial.npy" not in zf.namelist():
            raise ValueError("工程文件缺少 manifest.json 或 initial.npy")
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        initial_data = _decode_npy(zf.read("initial.npy"))

        doc = workspace_registry.create_document(
            name=str(manifest.get("name", "Restored_Project.fits")),
            data=initial_data,
            header=dict(manifest.get("header") or {}),
            stf_enabled=bool(manifest.get("stf_enabled", True)),
            stf_linked=bool(manifest.get("stf_linked", True)),
        )
        if manifest.get("stf_params"):
            doc.stf_params = manifest["stf_params"]

        steps = manifest.get("steps") or []
        for idx, st in enumerate(steps, start=1):
            mask_snap = None
            if st.get("has_mask") and f"mask_{idx}.npy" in zf.namelist():
                mask_snap = _decode_npy(zf.read(f"mask_{idx}.npy"))
            step_data = (
                _decode_npy(zf.read(f"step_{idx}.npy"))
                if st.get("has_data") and f"step_{idx}.npy" in zf.namelist()
                else initial_data.copy()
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
                )
            )

        target_idx = int(manifest.get("history_index", len(doc.history) - 1))
        doc.history_index = max(0, min(target_idx, len(doc.history) - 1))
        doc.replay_pipeline()
        if doc.stf_enabled and not manifest.get("stf_params"):
            doc.refresh_auto_stf()
        return doc
