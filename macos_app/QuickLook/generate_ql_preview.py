#!/usr/bin/env python3
"""Finder QuickLook Thumbnail & Preview Generator for `.fits`, `.xisf`, `.arw`, `.ser`, `.astrolab`."""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.engine.lucky_imaging import SERSequenceReader
from macos_app.astro_app_entry import auto_stf_stretch, read_minimal_fits_f32


def generate_quicklook_png(input_path: str | Path, output_png: str | Path, max_edge: int = 1024) -> Path:
    src = Path(input_path)
    dst = Path(output_png)
    ext = src.suffix.lower()

    if ext in (".fits", ".fit", ".fts"):
        try:
            from backend.engine.io_handler import load_image_bytes  # type: ignore

            img, _ = load_image_bytes(src.name, src.read_bytes())
        except Exception:
            img = read_minimal_fits_f32(src)
        vis = auto_stf_stretch(img)
    elif ext == ".ser":
        reader = SERSequenceReader(src)
        vis = auto_stf_stretch(reader.get_frame(0))
    elif ext == ".astrolab":
        with zipfile.ZipFile(src, "r") as zf:
            if "preview.png" in zf.namelist():
                dst.write_bytes(zf.read("preview.png"))
                return dst
            meta = json.loads(zf.read("project.json").decode("utf-8")) if "project.json" in zf.namelist() else {}
        vis = np.full((360, 480, 3), 0.12, dtype=np.float32)
        cv2.putText(
            vis,
            f"AstroLab Project: {meta.get('name', src.stem)}",
            (24, 180),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0.85, 0.88, 0.95),
            2,
        )
    else:
        raw_cv = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)
        if raw_cv is None:
            raise ValueError(f"Unsupported preview input: {src}")
        scale = 65535.0 if raw_cv.dtype == np.uint16 else 255.0
        f32 = (raw_cv.astype(np.float32) / scale).clip(0.0, 1.0)
        if f32.ndim == 3 and f32.shape[2] >= 3:
            f32 = f32[..., :3][..., ::-1]
        vis = auto_stf_stretch(f32)

    h, w = vis.shape[:2]
    if max(h, w) > max_edge:
        ratio = max_edge / float(max(h, w))
        vis = cv2.resize(vis, (max(1, int(round(w * ratio))), max(1, int(round(h * ratio)))), interpolation=cv2.INTER_AREA)

    u8 = np.round(np.clip(vis, 0.0, 1.0) * 255.0).astype(np.uint8)
    out_bgr = u8[..., ::-1] if (u8.ndim == 3 and u8.shape[2] == 3) else u8
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(dst), out_bgr):
        raise RuntimeError(f"Failed to write QuickLook PNG: {dst}")
    return dst


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("Usage: generate_ql_preview.py <input_astro_file> <output_preview.png>")
    generate_quicklook_png(sys.argv[1], sys.argv[2])
