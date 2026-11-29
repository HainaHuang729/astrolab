"""Workspace and multi-document history state management for AstroLab."""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from backend.engine.stf import compute_auto_stf

MAX_HISTORY = 20
MMAP_CACHE_DIR = Path(tempfile.mkdtemp(prefix="astrolab_mmap_"))
MMAP_THRESHOLD_BYTES = int(float(os.environ.get("ASTROLAB_MMAP_THRESHOLD_MB", "4")) * 1024 * 1024)
atexit.register(shutil.rmtree, MMAP_CACHE_DIR, ignore_errors=True)


def to_luminance(data: np.ndarray) -> np.ndarray:
    """Convert a mono (H, W) or RGB (H, W, 3) float32 image to Rec.709 luminance (H, W)."""
    if data.ndim == 2:
        return data.astype(np.float32, copy=False)
    return (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]).astype(
        np.float32
    )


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
    ) -> None:
        self.label = label
        self.params = params
        self.op = op
        self.enabled = enabled
        self.mask_snapshot = mask_snapshot
        self.mask_inverted = mask_inverted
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
    mask_enabled: bool = True
    mask_inverted: bool = False
    mask_show_overlay: bool = False
    history: list[HistoryEntry] = field(default_factory=list)
    history_index: int = 0
    mmap_threshold_bytes: int | None = None

    def _sync_mmap_cache(self) -> None:
        threshold = (
            MMAP_THRESHOLD_BYTES
            if self.mmap_threshold_bytes is None
            else int(self.mmap_threshold_bytes)
        )
        for idx, entry in enumerate(self.history):
            if idx != self.history_index and entry.nbytes >= threshold:
                entry.offload_to_disk(MMAP_CACHE_DIR)

    def __post_init__(self) -> None:
        self.data = np.clip(self.data.astype(np.float32, copy=False), 0.0, 1.0)
        if not self.stf_params:
            self.stf_params = compute_auto_stf(self.data, linked=self.stf_linked)
        if not self.history:
            self.history = [
                HistoryEntry(label="原始图像", params={}, data=self.data.copy())
            ]
            self.history_index = 0

    @property
    def height(self) -> int:
        return int(self.data.shape[0])

    @property
    def width(self) -> int:
        return int(self.data.shape[1])

    @property
    def channels(self) -> int:
        return 1 if self.data.ndim == 2 else int(self.data.shape[2])

    def refresh_auto_stf(self) -> dict[str, list[float]]:
        """Recompute Auto-STF parameters from the current image data."""
        self.stf_params = compute_auto_stf(self.data, linked=self.stf_linked)
        return self.stf_params

    def push_history(
        self,
        label: str,
        params: dict[str, Any],
        new_data: np.ndarray,
        op: str = "",
        mask_snapshot: np.ndarray | None = None,
        mask_inverted: bool = False,
    ) -> None:
        """Commit new image state and maintain bounded undo/redo history."""
        clipped = np.clip(new_data.astype(np.float32, copy=False), 0.0, 1.0)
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
            )
        )
        if len(self.history) > MAX_HISTORY:
            overflow = len(self.history) - MAX_HISTORY
            for old in self.history[:overflow]:
                old.cleanup()
            self.history = self.history[overflow:]
        self.history_index = len(self.history) - 1
        self.data = clipped
        self._sync_mmap_cache()

    def export_recipe(self) -> dict[str, Any]:
        """Export current active enabled history chain as a replayable CLI/UI recipe JSON."""
        steps = [
            {"op": h.op, "label": h.label, "params": h.params}
            for h in self.history[1 : self.history_index + 1]
            if h.op and h.enabled
        ]
        return {
            "version": "5.5",
            "name": f"{self.name.rsplit('.', 1)[0]}_recipe",
            "steps": steps,
        }

    def replay_pipeline(self) -> None:
        """Re-execute all enabled steps from history[0] so earlier edits/toggles propagate downstream."""
        from backend.registry import run_registered_process

        cur = self.history[0].data.copy()
        for entry in self.history[1:]:
            if entry.enabled and entry.op:
                out, _ = run_registered_process(entry.op, cur, entry.params)
                out_f = np.clip(out.astype(np.float32, copy=False), 0.0, 1.0)
                if (
                    entry.mask_snapshot is not None
                    and entry.mask_snapshot.shape[:2] == cur.shape[:2] == out_f.shape[:2]
                ):
                    m = entry.mask_snapshot
                    w = m[..., np.newaxis] if (out_f.ndim == 3 and cur.ndim == 3) else m
                    if out_f.ndim == cur.ndim:
                        out_f = cur * (1.0 - w) + out_f * w
                cur = np.clip(out_f.astype(np.float32, copy=False), 0.0, 1.0)
                entry.data = cur.copy()
            elif not entry.enabled:
                entry.data = cur.copy()
            else:
                # Non-registered snapshot: advance from its stored output
                cur = entry.data.copy()
        self.data = self.history[self.history_index].data.copy()
        self._sync_mmap_cache()

    def toggle_step(self, index: int) -> bool:
        """Mute/unmute a step >= 1 and recompute all downstream snapshots."""
        if index <= 0 or index >= len(self.history):
            return False
        if not self.history[index].op:
            return False
        self.history[index].enabled = not self.history[index].enabled
        self.replay_pipeline()
        return True

    def edit_step(self, index: int, new_params: dict[str, Any]) -> bool:
        """Update parameters of an earlier step and recompute all downstream snapshots."""
        if index <= 0 or index >= len(self.history):
            return False
        if not self.history[index].op:
            return False
        self.history[index].params = dict(new_params)
        self.history[index].enabled = True
        self.replay_pipeline()
        return True

    def delete_step(self, index: int) -> bool:
        """Delete a step >= 1 and recompute downstream snapshots."""
        if index <= 0 or index >= len(self.history):
            return False
        self.history[index].cleanup()
        del self.history[index]
        self.history_index = min(self.history_index, len(self.history) - 1)
        self.replay_pipeline()
        return True

    def get_version_data(self, version: str = "current") -> np.ndarray:
        """Return image array for 'current', 'previous', or 'initial'."""
        if version == "initial":
            return self.history[0].data
        if version == "previous":
            idx = max(0, self.history_index - 1)
            return self.history[idx].data
        return self.data

    def undo(self) -> bool:
        if self.history_index <= 0:
            return False
        self.history_index -= 1
        self.data = self.history[self.history_index].data.copy()
        self._sync_mmap_cache()
        return True

    def redo(self) -> bool:
        if self.history_index >= len(self.history) - 1:
            return False
        self.history_index += 1
        self.data = self.history[self.history_index].data.copy()
        self._sync_mmap_cache()
        return True

    def jump_history(self, index: int) -> bool:
        if index < 0 or index >= len(self.history):
            return False
        self.history_index = index
        self.data = self.history[index].data.copy()
        return True

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "width": self.width,
            "height": self.height,
            "channels": self.channels,
            "has_wcs": ("CRVAL1" in self.header and "CRVAL2" in self.header),
            "header": {
                k: self.header[k]
                for k in ("OBJECT", "CRVAL1", "CRVAL2", "CD1_1", "CD2_2", "CTYPE1", "CTYPE2", "PIXSCALE")
                if k in self.header
            },
            "stf_enabled": self.stf_enabled,
            "stf_linked": self.stf_linked,
            "stf_params": self.stf_params,
            "mask_doc_id": self.mask_doc_id,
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
                }
                for i, h in enumerate(self.history)
            ],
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
        return {
            "mmap_entries": mmap_entries,
            "mmap_bytes": mmap_bytes,
            "ram_entries": ram_entries,
            "ram_bytes": ram_bytes,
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
    ) -> Document:
        doc_id = uuid.uuid4().hex[:10]
        doc = Document(
            id=doc_id,
            name=name,
            data=data,
            header=header or {},
            stf_enabled=stf_enabled,
            stf_linked=stf_linked,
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
        for entry in doc.history:
            entry.cleanup()
        for other in self.documents.values():
            if other.mask_doc_id == doc_id:
                other.mask_doc_id = None
                other.mask_show_overlay = False

    def resolve_mask(self, doc: Document) -> np.ndarray | None:
        """Return active 2D float32 mask array matching doc's dimensions, or None."""
        if not doc.mask_doc_id or not doc.mask_enabled:
            return None
        mask_doc = self.documents.get(doc.mask_doc_id)
        if mask_doc is None:
            return None
        if mask_doc.height != doc.height or mask_doc.width != doc.width:
            return None
        m = to_luminance(mask_doc.data)
        if doc.mask_inverted:
            m = 1.0 - m
        return np.clip(m, 0.0, 1.0)

    def apply_with_mask(
        self,
        doc: Document,
        label: str,
        params: dict[str, Any],
        new_data: np.ndarray,
        respect_mask: bool = True,
        op: str = "",
    ) -> Document:
        """Blend new_data with doc.data if a mask is active, then push to history."""
        out = np.clip(new_data.astype(np.float32, copy=False), 0.0, 1.0)
        applied_mask: np.ndarray | None = None
        if respect_mask:
            mask = self.resolve_mask(doc)
            if mask is not None:
                if out.ndim == 3 and doc.data.ndim == 3:
                    m = mask[..., np.newaxis]
                elif out.ndim == 2 and doc.data.ndim == 2:
                    m = mask
                else:
                    m = None
                if m is not None:
                    out = doc.data * (1.0 - m) + out * m
                    applied_mask = mask.copy()
        doc.push_history(
            label,
            params,
            out,
            op=op,
            mask_snapshot=applied_mask,
            mask_inverted=doc.mask_inverted if applied_mask is not None else False,
        )
        return doc


workspace = WorkspaceState()
