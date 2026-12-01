"""Workspace, multi-document history, parametric local masks, virtual snapshots, and mmap cache management."""

from __future__ import annotations

import atexit
import json
import os
import shutil
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from backend.engine.image_wcs import image_wcs, replace_image_wcs, transform_image_wcs
from backend.engine.io_handler import build_exif_card
from backend.engine.pyramid import pyramid_cache
from backend.engine.stf import compute_auto_stf

MAX_HISTORY = 20
PARALLEL_OPEN_PIXELS = 16 * 1024 * 1024
MMAP_CACHE_DIR = Path(tempfile.mkdtemp(prefix="astrolab_mmap_"))
MMAP_THRESHOLD_BYTES = int(float(os.environ.get("ASTROLAB_MMAP_THRESHOLD_MB", "4")) * 1024 * 1024)
atexit.register(shutil.rmtree, MMAP_CACHE_DIR, ignore_errors=True)


def _initial_image_buffers(data: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Normalize an image and make an independent original snapshot for undo and replay."""
    if data.shape[0] * data.shape[1] < PARALLEL_OPEN_PIXELS:
        current = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
        return current, current.copy()

    current = np.empty(data.shape, dtype=np.float32)
    original = np.empty_like(current)

    def normalize_rows(start: int) -> None:
        """Clip a stripe and copy it into history while its pixels are still in cache."""
        rows = slice(start, start + 64)
        np.clip(data[rows].astype(np.float32, copy=False), 0.0, 1.0, out=current[rows])
        original[rows] = current[rows]

    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(normalize_rows, range(0, data.shape[0], 64)))
    return current, original


def to_luminance(data: np.ndarray) -> np.ndarray:
    """Convert a mono (H, W) or RGB (H, W, 3) float32 image to Rec.709 luminance (H, W)."""
    if data.ndim == 2:
        return data.astype(np.float32, copy=False)
    return (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]).astype(
        np.float32
    )


def _blend_exact_mask(base: np.ndarray, processed: np.ndarray, mask_2d: np.ndarray) -> np.ndarray:
    """Blend processed into base using mask_2d in [0,1] with exact bit-accurate preservation where mask == 0."""
    m = np.clip(mask_2d.astype(np.float32, copy=False), 0.0, 1.0)
    if base.ndim == 3 and processed.ndim == 3:
        w = m[..., np.newaxis]
    elif base.ndim == 2 and processed.ndim == 2:
        w = m
    else:
        return np.clip(processed.astype(np.float32, copy=False), 0.0, 1.0)

    blended = base * (1.0 - w) + processed * w
    out = np.where(w <= 0.0, base, np.where(w >= 1.0, processed, blended))
    return np.clip(out.astype(np.float32, copy=False), 0.0, 1.0)


class HistoryEntry:
    """Single immutable processing snapshot with transparent disk-backed mmap offloading."""

    def __init__(
        self,
        label: str,
        params: dict[str, Any],
        data: np.ndarray,
        op: str = "",
        enabled: bool = True,
        mask_snapshot: np.ndarray | None = None,
        mask_inverted: bool = False,
        mask_spec: dict[str, Any] | None = None,
        wcs: dict[str, Any] | None = None,
    ) -> None:
        self.label = label
        self.params = params
        self.op = op
        self.enabled = enabled
        self.wcs = dict(wcs or {})
        self.mask_snapshot = mask_snapshot
        self.mask_inverted = mask_inverted
        self.mask_spec = dict(mask_spec) if mask_spec is not None else None
        self._data: np.ndarray | None = None
        self._mmap_path: Path | None = None
        self._shape: tuple[int, ...] = tuple(data.shape)
        self._dtype: np.dtype = np.dtype(np.float32)
        self.data = data

    @property
    def nbytes(self) -> int:
        if self._data is not None:
            return int(self._data.nbytes)
        if self._shape:
            n = 1
            for dim in self._shape:
                n *= int(dim)
            return n * int(self._dtype.itemsize)
        return 0

    @property
    def is_mmapped(self) -> bool:
        return self._mmap_path is not None and self._data is None

    @property
    def data(self) -> np.ndarray:
        if self._data is not None:
            return self._data
        if self._mmap_path is not None and self._mmap_path.exists():
            return np.memmap(self._mmap_path, dtype=self._dtype, mode="r", shape=self._shape)
        raise RuntimeError("历史快照 mmap 缓存文件不存在")

    @data.setter
    def data(self, value: np.ndarray) -> None:
        arr = np.ascontiguousarray(value.astype(np.float32, copy=False))
        if self._mmap_path is not None:
            self.cleanup()
        self._shape = tuple(arr.shape)
        self._dtype = arr.dtype
        self._data = arr

    def offload_to_disk(self, cache_dir: Path | None = None) -> bool:
        if self._data is None:
            return self._mmap_path is not None
        target_dir = cache_dir or MMAP_CACHE_DIR
        target_dir.mkdir(parents=True, exist_ok=True)
        path = target_dir / f"hist_{uuid.uuid4().hex[:12]}.dat"
        mm = np.memmap(path, dtype=self._dtype, mode="w+", shape=self._shape)
        mm[:] = self._data
        mm.flush()
        del mm
        self._mmap_path = path
        self._data = None
        return True

    def cleanup(self) -> None:
        if self._mmap_path is not None:
            try:
                self._mmap_path.unlink(missing_ok=True)
            except Exception:
                pass
            self._mmap_path = None


@dataclass
class SnapshotBranch:
    """Non-destructive virtual copy / snapshot branch attached to a Document."""

    id: str
    name: str
    created_at: float
    entry: HistoryEntry
    stf_enabled: bool = True
    stf_linked: bool = True
    stf_params: dict[str, list[float]] = field(default_factory=dict)
    viewport_adjust: dict[str, float] = field(default_factory=dict)
    steps_meta: list[dict[str, Any]] = field(default_factory=list)

    @property
    def width(self) -> int:
        return int(self.entry._shape[1])

    @property
    def height(self) -> int:
        return int(self.entry._shape[0])

    @property
    def channels(self) -> int:
        return 1 if len(self.entry._shape) == 2 else int(self.entry._shape[2])

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "created_at": round(self.created_at, 3),
            "width": self.width,
            "height": self.height,
            "channels": self.channels,
            "step_count": len(self.steps_meta),
            "stf_enabled": self.stf_enabled,
            "stf_linked": self.stf_linked,
            "stf_params": self.stf_params,
            "viewport_adjust": self.viewport_adjust,
        }

    def cleanup(self) -> None:
        self.entry.cleanup()


@dataclass
class Document:
    """Represents an open 32-bit floating-point astrophotography image."""

    id: str
    name: str
    data: np.ndarray
    header: dict[str, Any] = field(default_factory=dict)
    stf_enabled: bool = True
    stf_linked: bool = True
    stf_params: dict[str, list[float]] = field(default_factory=dict)
    mask_doc_id: str | None = None
    mask_spec: dict[str, Any] | None = None
    mask_enabled: bool = True
    mask_inverted: bool = False
    mask_show_overlay: bool = False
    history: list[HistoryEntry] = field(default_factory=list)
    history_index: int = 0
    snapshots: list[SnapshotBranch] = field(default_factory=list)
    revision: int = 1
    mask_revision: int = 0
    source_path: str | None = None
    raw_source_cache_path: Path | None = None
    mmap_threshold_bytes: int | None = None
    _mask_spec_cache: tuple[str, tuple[int, int], np.ndarray] | None = field(default=None, repr=False)

    def _bump_revision(self) -> None:
        self.revision += 1
        self._mask_spec_cache = None
        pyramid_cache.invalidate_doc(self.id)

    def bump_mask_revision(self) -> None:
        self.mask_revision += 1
        self._mask_spec_cache = None

    def _sync_mmap_cache(self) -> None:
        threshold = (
            MMAP_THRESHOLD_BYTES
            if self.mmap_threshold_bytes is None
            else int(self.mmap_threshold_bytes)
        )
        for idx, entry in enumerate(self.history):
            if idx != self.history_index and entry.nbytes >= threshold:
                entry.offload_to_disk(MMAP_CACHE_DIR)
        for snap in self.snapshots:
            if snap.entry.nbytes >= threshold:
                snap.entry.offload_to_disk(MMAP_CACHE_DIR)

    def __post_init__(self) -> None:
        if self.history:
            self.data = np.clip(self.data.astype(np.float32, copy=False), 0.0, 1.0)
        else:
            self.data, original = _initial_image_buffers(self.data)
            self.history = [
                HistoryEntry(label="原始图像", params={}, data=original, wcs=image_wcs(self.header))
            ]
            self.history_index = 0
        if not self.stf_params:
            self.stf_params = compute_auto_stf(self.data, linked=self.stf_linked)

    @property
    def height(self) -> int:
        return int(self.data.shape[0])

    @property
    def width(self) -> int:
        return int(self.data.shape[1])

    @property
    def channels(self) -> int:
        return 1 if self.data.ndim == 2 else int(self.data.shape[2])

    @property
    def has_active_mask(self) -> bool:
        return bool(self.mask_enabled and (self.mask_doc_id or self.mask_spec))

    def refresh_auto_stf(self) -> dict[str, list[float]]:
        """Recompute Auto-STF parameters from the current image data."""
        self.stf_params = compute_auto_stf(self.data, linked=self.stf_linked)
        return self.stf_params

    def resolve_parametric_mask(self) -> np.ndarray | None:
        """Rasterize or retrieve cached 2D float32 mask for self.mask_spec."""
        if not self.mask_spec:
            return None
        from backend.engine.mask import rasterize_mask_spec

        spec_key = json.dumps(self.mask_spec, sort_keys=True, ensure_ascii=False)
        shape = (self.height, self.width)
        if self._mask_spec_cache is not None:
            c_key, c_shape, c_arr = self._mask_spec_cache
            if c_key == spec_key and c_shape == shape:
                return c_arr
        arr = rasterize_mask_spec(self.mask_spec, shape, data=self.data)
        self._mask_spec_cache = (spec_key, shape, arr)
        return arr

    def capture_current_wcs(self) -> None:
        wcs = image_wcs(self.header)
        current = self.history[self.history_index]
        if wcs == current.wcs:
            return
        current.wcs = wcs

        def changes_grid(index: int) -> bool:
            previous, entry = self.history[index - 1:index + 1]
            return (
                entry._shape[:2] != previous._shape[:2]
                or entry.enabled and entry.op in {"geometry", "auto_crop"}
                or "snapshot_id" in entry.params
            )

        # A solve or header edit also applies to neighboring versions on the same grid.
        for index in range(self.history_index, 0, -1):
            if changes_grid(index):
                break
            self.history[index - 1].wcs = wcs.copy()
        for index in range(self.history_index + 1, len(self.history)):
            if changes_grid(index):
                break
            self.history[index].wcs = wcs.copy()

    def _activate_history(self, index: int) -> None:
        entry = self.history[index]
        self.history_index = index
        self.data = entry.data.copy()
        self.header = replace_image_wcs(self.header, entry.wcs)
        self._bump_revision()
        self._sync_mmap_cache()

    def push_history(
        self,
        label: str,
        params: dict[str, Any],
        new_data: np.ndarray,
        op: str = "",
        mask_snapshot: np.ndarray | None = None,
        mask_inverted: bool = False,
        mask_spec: dict[str, Any] | None = None,
        meta: dict[str, Any] | None = None,
        wcs: dict[str, Any] | None = None,
    ) -> None:
        """Commit new image state and maintain bounded undo/redo history."""
        clipped = np.clip(new_data.astype(np.float32, copy=False), 0.0, 1.0)
        self.capture_current_wcs()
        if wcs is None:
            wcs = transform_image_wcs(
                image_wcs(self.header), self.data.shape, new_data.shape, meta,
                masked=mask_snapshot is not None or mask_spec is not None,
            )
        if self.history_index < len(self.history) - 1:
            for stale in self.history[self.history_index + 1 :]:
                stale.cleanup()
            self.history = self.history[: self.history_index + 1]
        self.history.append(
            HistoryEntry(
                label=label,
                params=dict(params),
                data=clipped.copy(),
                op=op,
                mask_snapshot=mask_snapshot.copy() if mask_snapshot is not None else None,
                mask_inverted=bool(mask_inverted),
                mask_spec=dict(mask_spec) if mask_spec is not None else None,
                wcs=wcs,
            )
        )
        if len(self.history) > MAX_HISTORY:
            overflow = len(self.history) - MAX_HISTORY
            for old in self.history[:overflow]:
                old.cleanup()
            self.history = self.history[overflow:]
        self.history_index = len(self.history) - 1
        self.data = clipped
        self.header = replace_image_wcs(self.header, wcs)
        self._bump_revision()
        self._sync_mmap_cache()

    def export_recipe(self) -> dict[str, Any]:
        """Export current active enabled history chain as a replayable CLI/UI recipe JSON."""
        steps = []
        for h in self.history[1 : self.history_index + 1]:
            if h.op and h.enabled:
                item: dict[str, Any] = {"op": h.op, "label": h.label, "params": h.params}
                if h.mask_spec:
                    item["mask_spec"] = h.mask_spec
                    item["mask_inverted"] = h.mask_inverted
                steps.append(item)
        return {
            "version": "9.0",
            "name": f"{self.name.rsplit('.', 1)[0]}_recipe",
            "steps": steps,
        }

    def replay_pipeline(self, start: int = 1, *, rebuild_wcs: bool = True) -> None:
        """Re-execute all enabled steps from history[0] so earlier edits/toggles propagate downstream."""
        from backend.engine.mask import rasterize_mask_spec
        from backend.registry import run_registered_process

        cur = self.history[start - 1].data.copy()
        wcs = self.history[start - 1].wcs
        for entry in self.history[start:]:
            if entry.enabled and entry.op:
                out, meta = run_registered_process(entry.op, cur, entry.params)
                out_f = np.clip(out.astype(np.float32, copy=False), 0.0, 1.0)
                mask_arr: np.ndarray | None = None
                if entry.mask_snapshot is not None and entry.mask_snapshot.shape[:2] == cur.shape[:2]:
                    mask_arr = entry.mask_snapshot
                elif entry.mask_spec is not None:
                    mask_arr = rasterize_mask_spec(entry.mask_spec, cur.shape[:2], data=cur)
                    if entry.mask_inverted:
                        mask_arr = np.where(mask_arr >= 1.0, 0.0, np.where(mask_arr <= 0.0, 1.0, 1.0 - mask_arr)).astype(np.float32)

                masked = mask_arr is not None and cur.shape[:2] == out_f.shape[:2]
                if masked:
                    out_f = _blend_exact_mask(cur, out_f, mask_arr)
                if rebuild_wcs:
                    wcs = transform_image_wcs(wcs, cur.shape, out_f.shape, meta, masked=masked)
                    entry.wcs = wcs
                cur = np.clip(out_f.astype(np.float32, copy=False), 0.0, 1.0)
                entry.data = cur.copy()
            elif not entry.enabled:
                entry.data = cur.copy()
                if rebuild_wcs:
                    entry.wcs = wcs.copy()
            else:
                cur = entry.data.copy()
                wcs = entry.wcs
        self._activate_history(self.history_index)

    def toggle_step(self, index: int) -> bool:
        """Mute/unmute a step >= 1 and recompute all downstream snapshots."""
        if index <= 0 or index >= len(self.history):
            return False
        if not self.history[index].op:
            return False
        self.capture_current_wcs()
        self.history[index].enabled = not self.history[index].enabled
        self.replay_pipeline(start=index)
        return True

    def edit_step(self, index: int, new_params: dict[str, Any]) -> bool:
        """Update parameters of an earlier step and recompute all downstream snapshots."""
        if index <= 0 or index >= len(self.history):
            return False
        if not self.history[index].op:
            return False
        self.capture_current_wcs()
        self.history[index].params = dict(new_params)
        self.history[index].enabled = True
        self.replay_pipeline(start=index)
        return True

    def delete_step(self, index: int) -> bool:
        """Delete a step >= 1 and recompute downstream snapshots."""
        if index <= 0 or index >= len(self.history):
            return False
        self.capture_current_wcs()
        self.history[index].cleanup()
        del self.history[index]
        if self.history_index >= index:
            self.history_index = max(index - 1, self.history_index - 1)
        self.replay_pipeline(start=index)
        return True

    def create_snapshot(
        self,
        name: str | None = None,
        viewport_adjust: dict[str, float] | None = None,
    ) -> SnapshotBranch:
        """Save a non-destructive virtual copy / snapshot branch of the current state."""
        snap_id = uuid.uuid4().hex[:8]
        label_name = (name or "").strip() or f"快照 #{len(self.snapshots) + 1}"
        steps_meta = [
            {
                "label": h.label,
                "op": h.op,
                "params": dict(h.params),
                "enabled": h.enabled,
                "mask_inverted": h.mask_inverted,
                "mask_spec": dict(h.mask_spec) if h.mask_spec else None,
            }
            for h in self.history[1 : self.history_index + 1]
        ]
        snap_entry = HistoryEntry(label=label_name, params={}, data=self.data.copy(), wcs=image_wcs(self.header))
        snap = SnapshotBranch(
            id=snap_id,
            name=label_name,
            created_at=time.time(),
            entry=snap_entry,
            stf_enabled=self.stf_enabled,
            stf_linked=self.stf_linked,
            stf_params={k: list(v) for k, v in (self.stf_params or {}).items()},
            viewport_adjust=dict(viewport_adjust or {}),
            steps_meta=steps_meta,
        )
        self.snapshots.append(snap)
        self._sync_mmap_cache()
        return snap

    def get_snapshot(self, snap_id: str) -> SnapshotBranch:
        for s in self.snapshots:
            if s.id == snap_id:
                return s
        raise KeyError(f"快照不存在: {snap_id}")

    def restore_snapshot(self, snap_id: str) -> SnapshotBranch:
        """Switch current document state to the target snapshot branch."""
        snap = self.get_snapshot(snap_id)
        self.stf_enabled = snap.stf_enabled
        self.stf_linked = snap.stf_linked
        self.stf_params = {k: list(v) for k, v in snap.stf_params.items()}
        self.push_history(
            label=f"切换快照「{snap.name}」",
            params={"snapshot_id": snap.id, "snapshot_name": snap.name},
            new_data=snap.entry.data.copy(),
            wcs=snap.entry.wcs,
        )
        return snap

    def delete_snapshot(self, snap_id: str) -> bool:
        for i, s in enumerate(self.snapshots):
            if s.id == snap_id:
                s.cleanup()
                del self.snapshots[i]
                return True
        return False

    def get_version_data(self, version: str = "current") -> np.ndarray:
        """Return the current, previous, initial, historical, or snapshot image array."""
        if version == "initial":
            return self.history[0].data
        if version == "previous":
            idx = max(0, self.history_index - 1)
            return self.history[idx].data
        if version.startswith("history:"):
            try:
                idx = int(version.removeprefix("history:"))
            except ValueError:
                raise KeyError(version) from None
            if not 0 <= idx < len(self.history):
                raise KeyError(version)
            return self.history[idx].data
        if version.startswith("snap:"):
            sid = version.split(":", 1)[1]
            return self.get_snapshot(sid).entry.data
        return self.data

    def undo(self) -> bool:
        if self.history_index <= 0:
            return False
        self.capture_current_wcs()
        self._activate_history(self.history_index - 1)
        return True

    def redo(self) -> bool:
        if self.history_index >= len(self.history) - 1:
            return False
        self.capture_current_wcs()
        self._activate_history(self.history_index + 1)
        return True

    def jump_history(self, index: int) -> bool:
        if index < 0 or index >= len(self.history):
            return False
        self.capture_current_wcs()
        self._activate_history(index)
        return True

    def cleanup_all(self) -> None:
        for entry in self.history:
            entry.cleanup()
        for snap in self.snapshots:
            snap.cleanup()
        if self.raw_source_cache_path is not None:
            try:
                self.raw_source_cache_path.unlink(missing_ok=True)
            except Exception:
                pass
            self.raw_source_cache_path = None
        pyramid_cache.invalidate_doc(self.id)

    def summary(self) -> dict[str, Any]:
        keep_hdr_keys = (
            "OBJECT",
            "CRVAL1",
            "CRVAL2",
            "CD1_1",
            "CD2_2",
            "CTYPE1",
            "CTYPE2",
            "PIXSCALE",
            "FOCALLEN",
            "FOCAL35",
            "XPIXSZ",
            "EXIF_SCALE",
            "MAKE",
            "MODEL",
            "INSTRUME",
            "LENS",
            "APERTURE",
            "EXPTIME",
            "EXPSHUT",
            "ISOSPEED",
            "RAW_MODE",
            "BAYERPAT",
            "CAMWB",
        )
        return {
            "id": self.id,
            "name": self.name,
            "width": self.width,
            "height": self.height,
            "channels": self.channels,
            "revision": self.revision,
            "mask_revision": self.mask_revision,
            "has_wcs": ("CRVAL1" in self.header and "CRVAL2" in self.header),
            "can_redecode_raw": bool(self.source_path or (self.raw_source_cache_path and self.raw_source_cache_path.exists())),
            "header": {k: self.header[k] for k in keep_hdr_keys if k in self.header},
            "exif": build_exif_card(self.header, self.width, self.height),
            "stf_enabled": self.stf_enabled,
            "stf_linked": self.stf_linked,
            "stf_params": self.stf_params,
            "mask_doc_id": self.mask_doc_id,
            "mask_spec": self.mask_spec,
            "has_active_mask": self.has_active_mask,
            "mask_enabled": self.mask_enabled,
            "mask_inverted": self.mask_inverted,
            "mask_show_overlay": self.mask_show_overlay,
            "history_index": self.history_index,
            "history": [
                {
                    "index": i,
                    "label": h.label,
                    "op": h.op,
                    "params": h.params,
                    "enabled": h.enabled,
                    "has_mask": bool(h.mask_snapshot is not None or h.mask_spec is not None),
                    "mask_spec": h.mask_spec,
                }
                for i, h in enumerate(self.history)
            ],
            "snapshots": [s.summary() for s in self.snapshots],
        }


class WorkspaceState:
    """In-memory registry of open AstroLab documents."""

    def __init__(self) -> None:
        self.documents: dict[str, Document] = {}
        self.mmap_threshold_bytes: int = MMAP_THRESHOLD_BYTES

    def cache_stats(self) -> dict[str, Any]:
        mmap_entries = 0
        mmap_bytes = 0
        ram_entries = 0
        ram_bytes = 0
        for doc in self.documents.values():
            for entry in doc.history:
                if entry.is_mmapped:
                    mmap_entries += 1
                    mmap_bytes += entry.nbytes
                else:
                    ram_entries += 1
                    ram_bytes += entry.nbytes
            for snap in doc.snapshots:
                if snap.entry.is_mmapped:
                    mmap_entries += 1
                    mmap_bytes += snap.entry.nbytes
                else:
                    ram_entries += 1
                    ram_bytes += snap.entry.nbytes
        return {
            "mmap_entries": mmap_entries,
            "mmap_bytes": mmap_bytes,
            "ram_entries": ram_entries,
            "ram_bytes": ram_bytes,
            "cached_frames": mmap_entries + ram_entries,
            "threshold_bytes": self.mmap_threshold_bytes,
            "cache_dir": str(MMAP_CACHE_DIR),
        }

    def create_document(
        self,
        name: str,
        data: np.ndarray,
        header: dict[str, Any] | None = None,
        stf_enabled: bool = True,
        stf_linked: bool = True,
        source_path: str | None = None,
        raw_bytes_for_redecode: bytes | None = None,
    ) -> Document:
        doc_id = uuid.uuid4().hex[:10]
        raw_cache_path: Path | None = None
        if raw_bytes_for_redecode is not None:
            ext = os.path.splitext(name)[1].lower() or ".raw"
            MMAP_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            raw_cache_path = MMAP_CACHE_DIR / f"rawsrc_{doc_id}{ext}"
            raw_cache_path.write_bytes(raw_bytes_for_redecode)

        doc = Document(
            id=doc_id,
            name=name,
            data=data,
            header=header or {},
            stf_enabled=stf_enabled,
            stf_linked=stf_linked,
            source_path=source_path,
            raw_source_cache_path=raw_cache_path,
            mmap_threshold_bytes=self.mmap_threshold_bytes,
        )
        self.documents[doc_id] = doc
        return doc

    def get_doc(self, doc_id: str) -> Document:
        doc = self.documents.get(doc_id)
        if doc is None:
            raise KeyError(f"文档不存在: {doc_id}")
        return doc

    def delete_doc(self, doc_id: str) -> None:
        if doc_id not in self.documents:
            raise KeyError(f"文档不存在: {doc_id}")
        doc = self.documents.pop(doc_id)
        doc.cleanup_all()
        from backend.engine.memory_guard import release_os_heap_arenas
        release_os_heap_arenas()
        for other in self.documents.values():
            if other.mask_doc_id == doc_id:
                other.mask_doc_id = None
                other.mask_show_overlay = False
                other.bump_mask_revision()

    def resolve_mask(self, doc: Document) -> np.ndarray | None:
        """Return active 2D float32 mask array matching doc's dimensions, or None."""
        if not doc.mask_enabled:
            return None

        if doc.mask_spec is not None:
            m = doc.resolve_parametric_mask()
            if m is not None and m.shape[:2] == (doc.height, doc.width):
                if doc.mask_inverted:
                    m = np.where(m >= 1.0, 0.0, np.where(m <= 0.0, 1.0, 1.0 - m)).astype(np.float32)
                return np.clip(m, 0.0, 1.0)

        if not doc.mask_doc_id:
            return None
        mask_doc = self.documents.get(doc.mask_doc_id)
        if mask_doc is None:
            return None
        if mask_doc.height != doc.height or mask_doc.width != doc.width:
            return None
        m = to_luminance(mask_doc.data)
        if doc.mask_inverted:
            m = np.where(m >= 1.0, 0.0, np.where(m <= 0.0, 1.0, 1.0 - m)).astype(np.float32)
        return np.clip(m, 0.0, 1.0)

    def apply_with_mask(
        self,
        doc: Document,
        label: str,
        params: dict[str, Any],
        new_data: np.ndarray,
        respect_mask: bool = True,
        op: str = "",
        meta: dict[str, Any] | None = None,
    ) -> Document:
        """Blend new_data with doc.data if a mask is active (exact 0-delta outside mask), then push to history."""
        out = np.clip(new_data.astype(np.float32, copy=False), 0.0, 1.0)
        applied_mask: np.ndarray | None = None
        applied_spec: dict[str, Any] | None = None
        used_inverted = False

        if respect_mask:
            mask = self.resolve_mask(doc)
            if mask is not None and out.shape[:2] == doc.data.shape[:2]:
                out = _blend_exact_mask(doc.data, out, mask)
                used_inverted = bool(doc.mask_inverted)
                if doc.mask_spec is not None:
                    kind = str(doc.mask_spec.get("type") or doc.mask_spec.get("mode") or "").lower()
                    applied_spec = dict(doc.mask_spec)
                    # For purely geometric masks (gradient/radial), parametric spec alone reproduces exact float32 mask!
                    # For data-dependent semantic masks (sky_ground), also keep snapshot so downstream changes never shift horizon.
                    if kind in ("sky_ground", "sky", "ground"):
                        applied_mask = mask.copy()
                else:
                    applied_mask = mask.copy()

        doc.push_history(
            label,
            params,
            out,
            op=op,
            mask_snapshot=applied_mask,
            mask_inverted=used_inverted,
            mask_spec=applied_spec,
            meta=meta,
        )
        return doc


workspace = WorkspaceState()
