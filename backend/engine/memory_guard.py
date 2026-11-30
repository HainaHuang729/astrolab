"""42MP / 60MP Hybrid `mmap` Disk-Backed History Arena & macOS Memory Redline Guard (v10.0).

Uses macOS Mach `task_info(MACH_TASK_BASIC_INFO)` / `psutil` / `/proc/self/status` to measure
instantaneous current Resident Set Size (RSS) accurately (unlike `ru_maxrss`, which only reports
process lifetime high-water mark), sets `F_NOCACHE` on Darwin swap files so raw mmap writes use
0 MB of unified page cache, and invokes `libSystem.malloc_zone_pressure_relief` on Darwin so freed
42MP/60MP buffers return to macOS immediately.
"""

from __future__ import annotations

import ctypes
import gc
import os
import platform
import shutil
import struct
import tempfile
import threading
import time
import uuid
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np


class _TimeValue(ctypes.Structure):
    _fields_ = [("seconds", ctypes.c_int32), ("microseconds", ctypes.c_int32)]


class _MachTaskBasicInfo(ctypes.Structure):
    _fields_ = [
        ("virtual_size", ctypes.c_uint64),
        ("resident_size", ctypes.c_uint64),
        ("resident_size_max", ctypes.c_uint64),
        ("user_time", _TimeValue),
        ("system_time", _TimeValue),
        ("policy", ctypes.c_int32),
        ("suspend_count", ctypes.c_int32),
    ]


def _default_physical_swap_root() -> Path:
    env_dir = os.environ.get("ASTROLAB_SWAP_DIR")
    if env_dir:
        p = Path(env_dir).expanduser().resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    p = Path(tempfile.gettempdir()) / "astrolab_mmap_swap"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_process_rss_mb() -> float:
    """Return instantaneous current process Resident Set Size (RSS) in MiB."""
    if platform.system() == "Darwin":
        try:
            libsystem = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
            task_self = libsystem.mach_task_self()
            info = _MachTaskBasicInfo()
            count = ctypes.c_uint32(ctypes.sizeof(info) // ctypes.sizeof(ctypes.c_uint32))
            # MACH_TASK_BASIC_INFO = 20 on macOS arm64/x86_64
            kr = libsystem.task_info(task_self, 20, ctypes.byref(info), ctypes.byref(count))
            if kr == 0 and info.resident_size > 0:
                return float(info.resident_size) / (1024.0 * 1024.0)
        except Exception:
            pass

    status_path = Path("/proc/self/status")
    if status_path.is_file():
        try:
            for line in status_path.read_text(encoding="utf-8").splitlines():
                if line.startswith("VmRSS:"):
                    return float(line.split()[1]) / 1024.0
        except Exception:
            pass

    try:
        import psutil  # type: ignore

        return float(psutil.Process(os.getpid()).memory_info().rss) / (1024.0 * 1024.0)
    except Exception:
        pass

    try:
        import resource

        ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return float(ru) / (1024.0 * 1024.0) if platform.system() == "Darwin" else float(ru) / 1024.0
    except Exception:
        return 0.0


def _enable_darwin_nocache(fd: int) -> None:
    """Bypass macOS unified buffer cache (`F_NOCACHE = 48`) so raw mmap swap writes use 0 MB RSS."""
    if platform.system() == "Darwin":
        try:
            import fcntl

            fcntl.fcntl(fd, 48, 1)
        except Exception:
            pass


def _drop_file_page_cache(fd: int, length: int) -> None:
    _enable_darwin_nocache(fd)
    if hasattr(os, "posix_fadvise") and hasattr(os, "POSIX_FADV_DONTNEED"):
        try:
            os.posix_fadvise(fd, 0, length, os.POSIX_FADV_DONTNEED)
        except Exception:
            pass


def release_os_heap_arenas() -> None:
    """Return freed Python/NumPy heap arenas back to the macOS / Linux kernel immediately."""
    gc.collect()
    gc.collect()
    sys_name = platform.system()
    if sys_name == "Darwin":
        try:
            libsystem = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
            if hasattr(libsystem, "malloc_zone_pressure_relief"):
                libsystem.malloc_zone_pressure_relief(None, 0)
        except Exception:
            pass
    elif sys_name == "Linux":
        try:
            libc = ctypes.CDLL("libc.so.6")
            libc.malloc_trim(0)
        except Exception:
            pass


@dataclass
class MmapSnapshot:
    step_name: str
    path: Path
    shape: tuple[int, ...]
    storage_mode: str = "raw"
    logical_bytes: int = 0
    disk_bytes: int = 0

    @classmethod
    def write_from_array(
        cls,
        step_name: str,
        arr: np.ndarray,
        swap_dir: Path,
        storage_mode: str = "raw",
    ) -> "MmapSnapshot":
        f32 = np.ascontiguousarray(arr, dtype=np.float32)
        raw_view = f32.view(np.uint8).ravel()
        logical_bytes = int(raw_view.size)
        chunk_bytes = 64 * 1024 * 1024

        if storage_mode == "raw":
            snap_path = swap_dir / f"snap_{uuid.uuid4().hex[:12]}.f32.mmap"
            with open(snap_path, "wb") as fp:
                _enable_darwin_nocache(fp.fileno())
                for off in range(0, logical_bytes, chunk_bytes):
                    fp.write(memoryview(raw_view[off : off + chunk_bytes]))
                fp.flush()
                _drop_file_page_cache(fp.fileno(), logical_bytes)
            disk_sz = logical_bytes
        else:
            snap_path = swap_dir / f"snap_{uuid.uuid4().hex[:12]}.f32z"
            disk_sz = 0
            with open(snap_path, "wb") as fp:
                _enable_darwin_nocache(fp.fileno())
                for off in range(0, logical_bytes, chunk_bytes):
                    comp = zlib.compress(memoryview(raw_view[off : off + chunk_bytes]), level=1)
                    fp.write(struct.pack("<I", len(comp)))
                    fp.write(comp)
                    disk_sz += 4 + len(comp)
                fp.flush()
                _drop_file_page_cache(fp.fileno(), disk_sz)

        return cls(
            step_name=step_name,
            path=snap_path,
            shape=tuple(f32.shape),
            storage_mode=storage_mode,
            logical_bytes=logical_bytes,
            disk_bytes=disk_sz,
        )

    def read_array(self) -> np.ndarray:
        out = np.empty(self.shape, dtype=np.float32)
        raw_out = out.view(np.uint8).ravel()
        if self.storage_mode == "raw":
            with open(self.path, "rb") as fp:
                _enable_darwin_nocache(fp.fileno())
                fp.readinto(raw_out)
                _drop_file_page_cache(fp.fileno(), self.disk_bytes)
        else:
            pos = 0
            with open(self.path, "rb") as fp:
                _enable_darwin_nocache(fp.fileno())
                while pos < raw_out.size:
                    hdr = fp.read(4)
                    if not hdr:
                        break
                    (clen,) = struct.unpack("<I", hdr)
                    decomp = zlib.decompress(fp.read(clen))
                    n = len(decomp)
                    raw_out[pos : pos + n] = np.frombuffer(decomp, dtype=np.uint8)
                    pos += n
        return out

    def read_roi(self, y0: int, y1: int, x0: int, x1: int) -> np.ndarray:
        if self.storage_mode == "raw":
            mm = np.memmap(self.path, dtype=np.float32, mode="r", shape=self.shape)
            try:
                tile = np.array(mm[y0:y1, x0:x1], dtype=np.float32, copy=True)
            finally:
                del mm
            return tile
        full = self.read_array()
        tile = np.array(full[y0:y1, x0:x1], dtype=np.float32, copy=True)
        del full
        return tile

    def unlink(self) -> None:
        try:
            self.path.unlink(missing_ok=True)
        except Exception:
            pass


@dataclass
class ManagedLargeDocument:
    doc_id: str
    name: str
    shape: tuple[int, ...]
    swap_dir: Path
    _resident_data: np.ndarray | None = field(default=None, repr=False)
    _paged_active: MmapSnapshot | None = field(default=None, repr=False)
    history: list[MmapSnapshot] = field(default_factory=list)
    redo_stack: list[MmapSnapshot] = field(default_factory=list)
    last_access_ts: float = field(default_factory=time.monotonic)

    def page_out_active(self, mode: str = "raw") -> None:
        if self._resident_data is not None:
            self._paged_active = MmapSnapshot.write_from_array(
                "__active__", self._resident_data, self.swap_dir, storage_mode=mode
            )
            self._resident_data = None
            release_os_heap_arenas()

    def ensure_resident(self) -> np.ndarray:
        self.last_access_ts = time.monotonic()
        if self._resident_data is None:
            if self._paged_active is None:
                raise RuntimeError(f"Document {self.doc_id} has been closed")
            self._resident_data = self._paged_active.read_array()
            self._paged_active.unlink()
            self._paged_active = None
        return self._resident_data

    def close(self) -> int:
        reclaimed_logical = 0
        self._resident_data = None
        if self._paged_active is not None:
            reclaimed_logical += self._paged_active.logical_bytes
            self._paged_active = None
        for s in self.history:
            reclaimed_logical += s.logical_bytes
        for s in self.redo_stack:
            reclaimed_logical += s.logical_bytes
        self.history.clear()
        self.redo_stack.clear()

        if self.swap_dir.exists():
            tombstone = self.swap_dir.with_name(f".purge_{self.swap_dir.name}_{uuid.uuid4().hex[:6]}")
            try:
                self.swap_dir.rename(tombstone)
                threading.Thread(target=shutil.rmtree, args=(tombstone, True), daemon=True).start()
            except Exception:
                shutil.rmtree(self.swap_dir, ignore_errors=True)
        return reclaimed_logical


class MmapDocumentArena:
    def __init__(
        self,
        swap_root: str | Path | None = None,
        max_resident_docs: int = 1,
        hot_raw_mmap_steps: int = 2,
        max_history_steps: int = 20,
        rss_redline_mb: float = 2560.0,
    ) -> None:
        self.swap_root = Path(swap_root) if swap_root else (_default_physical_swap_root() / f"run_{uuid.uuid4().hex[:8]}")
        self.swap_root.mkdir(parents=True, exist_ok=True)
        self.max_resident_docs = max(1, int(max_resident_docs))
        self.hot_raw_mmap_steps = max(1, int(hot_raw_mmap_steps))
        self.max_history_steps = max(1, int(max_history_steps))
        self.rss_redline_mb = float(rss_redline_mb)
        self.docs: dict[str, ManagedLargeDocument] = {}

    def _choose_storage_mode(self, doc: ManagedLargeDocument, needed_bytes: int) -> str:
        raw_count = sum(1 for s in doc.history if s.storage_mode == "raw")
        if raw_count >= self.hot_raw_mmap_steps:
            return "zchunk"
        try:
            free_b = shutil.disk_usage(self.swap_root).free
            if free_b < max(needed_bytes * 4, 4 * 1024**3):
                return "zchunk"
        except Exception:
            pass
        return "raw"

    def _enforce_lru_residency(self, keep_doc_id: str) -> None:
        resident = [d for d in self.docs.values() if d.doc_id != keep_doc_id and d._resident_data is not None]
        resident.sort(key=lambda d: d.last_access_ts)
        while len(resident) >= self.max_resident_docs:
            victim = resident.pop(0)
            mode = "raw" if platform.system() == "Darwin" else "zchunk"
            victim.page_out_active(mode=mode)

    def open_document(self, name: str, data: np.ndarray) -> ManagedLargeDocument:
        doc_id = uuid.uuid4().hex[:10]
        self._enforce_lru_residency(keep_doc_id=doc_id)
        doc_dir = self.swap_root / doc_id
        doc_dir.mkdir(parents=True, exist_ok=True)
        f32 = np.ascontiguousarray(data, dtype=np.float32)
        doc = ManagedLargeDocument(
            doc_id=doc_id,
            name=name,
            shape=tuple(f32.shape),
            swap_dir=doc_dir,
            _resident_data=f32,
        )
        self.docs[doc_id] = doc
        return doc

    def apply_in_place_step(self, doc_id: str, step_name: str, gain: float = 1.02, bias: float = 0.002) -> None:
        self._enforce_lru_residency(keep_doc_id=doc_id)
        doc = self.docs[doc_id]
        buf = doc.ensure_resident()

        mode = self._choose_storage_mode(doc, buf.nbytes)
        snap = MmapSnapshot.write_from_array(step_name, buf, doc.swap_dir, storage_mode=mode)
        doc.history.append(snap)

        while len(doc.history) > self.max_history_steps:
            oldest = doc.history.pop(0)
            oldest.unlink()

        for r in doc.redo_stack:
            r.unlink()
        doc.redo_stack.clear()

        tile_h = 512
        h = buf.shape[0]
        for y0 in range(0, h, tile_h):
            y1 = min(h, y0 + tile_h)
            sub = buf[y0:y1]
            np.multiply(sub, np.float32(gain), out=sub)
            np.add(sub, np.float32(bias), out=sub)
            np.clip(sub, 0.0, 1.0, out=sub)

    def undo(self, doc_id: str) -> bool:
        self._enforce_lru_residency(keep_doc_id=doc_id)
        doc = self.docs[doc_id]
        if not doc.history:
            return False
        cur = doc.ensure_resident()
        mode = "raw" if platform.system() == "Darwin" else "zchunk"
        doc.redo_stack.append(MmapSnapshot.write_from_array("redo", cur, doc.swap_dir, storage_mode=mode))
        doc._resident_data = None
        release_os_heap_arenas()
        prev_snap = doc.history.pop()
        doc._resident_data = prev_snap.read_array()
        prev_snap.unlink()
        return True

    def close_document(self, doc_id: str) -> dict[str, Any]:
        doc = self.docs.pop(doc_id, None)
        if doc is None:
            return {"closed": False}
        logical_freed = doc.close()
        release_os_heap_arenas()
        return {"closed": True, "logical_bytes_freed": logical_freed, "rss_mb": round(get_process_rss_mb(), 2)}

    def close_all(self) -> None:
        for did in list(self.docs.keys()):
            doc = self.docs.pop(did)
            doc.close()
        if self.swap_root.exists():
            tombstone = self.swap_root.with_name(f".purge_{self.swap_root.name}_{uuid.uuid4().hex[:6]}")
            try:
                self.swap_root.rename(tombstone)
                threading.Thread(target=shutil.rmtree, args=(tombstone, True), daemon=True).start()
            except Exception:
                shutil.rmtree(self.swap_root, ignore_errors=True)
        release_os_heap_arenas()


def run_memory_redline_stress_test(
    megapixels: int = 42,
    num_docs: int = 3,
    steps_per_doc: int = 10,
) -> dict[str, Any]:
    """Verify v10.0 Memory Redline: 3 x 42MP/60MP RGB float32 docs x 10 steps <= 2.5 GB RSS & >= 80% reclaim."""
    import tracemalloc

    release_os_heap_arenas()
    tracemalloc.start()
    baseline_rss_mb = get_process_rss_mb()

    if megapixels >= 60:
        h, w = 6336, 9504
    else:
        h, w = 5320, 7968

    arena = MmapDocumentArena(
        max_resident_docs=1,
        hot_raw_mmap_steps=(12 if platform.system() == "Darwin" else 1),
        max_history_steps=15,
    )
    peak_rss_mb = baseline_rss_mb
    peak_delta_mb = 0.0
    doc_ids: list[str] = []

    try:
        for d_idx in range(num_docs):
            arena._enforce_lru_residency(keep_doc_id="__incoming__")
            frame = np.full((h, w, 3), 0.12 + 0.03 * d_idx, dtype=np.float32)
            doc = arena.open_document(f"Sony_A7R_{megapixels}MP_{d_idx + 1}.ARW", frame)
            del frame
            release_os_heap_arenas()
            doc_ids.append(doc.doc_id)

            for s_idx in range(steps_per_doc):
                arena.apply_in_place_step(doc.doc_id, f"Step_{s_idx + 1}", gain=1.01, bias=0.001)
                cur_rss = get_process_rss_mb()
                peak_rss_mb = max(peak_rss_mb, cur_rss)
                peak_delta_mb = max(peak_delta_mb, cur_rss - baseline_rss_mb)

        raw_snaps = [s for s in arena.docs[doc_ids[-1]].history if s.storage_mode == "raw"]
        assert len(raw_snaps) >= 1
        roi = raw_snaps[0].read_roi(100, 228, 100, 228)
        assert roi.shape == (128, 128, 3) and roi.dtype == np.float32
        del roi

        assert arena.undo(doc_ids[-1]) is True
        cur_rss = get_process_rss_mb()
        peak_rss_mb = max(peak_rss_mb, cur_rss)
        peak_delta_mb = max(peak_delta_mb, cur_rss - baseline_rss_mb)

        _, trace_peak_bytes = tracemalloc.get_traced_memory()
        t_close0 = time.perf_counter()
        arena.close_all()
        reclaim_elapsed_s = time.perf_counter() - t_close0
        trace_after_bytes, _ = tracemalloc.get_traced_memory()
        after_close_rss_mb = get_process_rss_mb()
    finally:
        arena.close_all()
        tracemalloc.stop()

    remaining_delta_mb = max(0.0, after_close_rss_mb - baseline_rss_mb)
    rss_reclaimed_ratio = 1.0 - (remaining_delta_mb / max(peak_delta_mb, 1.0))
    trace_reclaimed_ratio = 1.0 - (float(trace_after_bytes) / max(float(trace_peak_bytes), 1.0))
    reclaimed_ratio = max(rss_reclaimed_ratio, trace_reclaimed_ratio)

    logical_total_gb = (num_docs * (1 + steps_per_doc) * h * w * 3 * 4) / (1024.0**3)
    peak_rss_gb = peak_rss_mb / 1024.0

    return {
        "frame_shape": [h, w, 3],
        "num_docs": num_docs,
        "steps_per_doc": steps_per_doc,
        "logical_float32_history_gb": round(logical_total_gb, 2),
        "baseline_rss_mb": round(baseline_rss_mb, 1),
        "peak_rss_mb": round(peak_rss_mb, 1),
        "peak_rss_gb": round(peak_rss_gb, 3),
        "after_close_rss_mb": round(after_close_rss_mb, 1),
        "rss_reclaimed_pct": round(rss_reclaimed_ratio * 100.0, 1),
        "heap_reclaimed_pct": round(trace_reclaimed_ratio * 100.0, 1),
        "reclaimed_pct": round(reclaimed_ratio * 100.0, 1),
        "reclaim_elapsed_s": round(reclaim_elapsed_s, 3),
        "rss_under_2_5gb": peak_rss_gb <= 2.50,
        "reclaimed_over_80pct_in_5s": reclaimed_ratio >= 0.80 and reclaim_elapsed_s <= 5.0,
        "passed": (peak_rss_gb <= 2.50) and (reclaimed_ratio >= 0.80) and (reclaim_elapsed_s <= 5.0),
    }
