"""Disk-backed input staging for WBPP entry points."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable

import numpy as np

from backend.engine.io_handler import load_calibration_frame
from backend.engine.jobs import check_cancel
from backend.engine.memory_guard import _enable_darwin_nocache

FrameSource = np.ndarray | Path
StagedEntry = tuple[str, Path, dict[str, Any]]


def save_wbpp_frame(path: Path, data: np.ndarray) -> Path:
    with path.open("wb") as stream:
        _enable_darwin_nocache(stream.fileno())
        np.save(stream, data, allow_pickle=False)
    return path


def read_wbpp_frame(source: FrameSource) -> np.ndarray:
    return np.load(source, mmap_mode="r", allow_pickle=False) if isinstance(source, Path) else source


class WBPPStaging(TemporaryDirectory):
    """Own a job's temporary files and keep FITS frames on one linear intensity scale."""

    def __init__(self) -> None:
        super().__init__(prefix="astrolab_wbpp_")
        self.root = Path(self.name)
        self.fits_scale = 1.0
        self._fits_paths: list[Path] = []
        self._num_frames = 0

    def stage(self, paths: Iterable[tuple[str, Path]], *, raw_cfa: bool = False) -> list[StagedEntry]:
        entries = []
        for filename, path in paths:
            check_cancel()
            data, header, scale = load_calibration_frame(path, filename, raw_cfa=raw_cfa)
            self._num_frames += 1
            staged_path = self.root / f"input_{self._num_frames}.npy"
            if scale is not None:
                data = np.nan_to_num(data.astype(np.float32), copy=False, nan=0.0, posinf=0.0, neginf=0.0)
                self.fits_scale = max(self.fits_scale, scale, float(data.max()), -float(data.min()))
                self._fits_paths.append(staged_path)
            save_wbpp_frame(staged_path, data)
            entries.append((filename, staged_path, header))
        return entries

    def prepare(self) -> None:
        """Anchor normalized FITS values at zero ADU using a single divisor for the sequence."""
        if self.fits_scale != 1.0:
            for path in self._fits_paths:
                check_cancel()
                frame = np.load(path, mmap_mode="r+", allow_pickle=False)
                frame /= self.fits_scale
                frame.flush()
                del frame
        self._fits_paths.clear()

    def master_header(self) -> dict[str, float]:
        return {"WBPPFSCL": self.fits_scale} if self.fits_scale != 1.0 else {}
