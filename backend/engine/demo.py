"""Prepare the M51 teaching sample and run AstroLab's basic workflow on it."""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from backend.registry import run_registered_process
from backend.state import Document, workspace


def create_m51_demo() -> Document:
    source = Path(__file__).with_name("assets") / "m51-heic0506a.jpg"
    with Image.open(source) as image:
        rgb = image.convert("RGB")
        rgb.thumbnail((1040, 1040), Image.Resampling.LANCZOS)
        display = np.asarray(rgb, dtype=np.float32) / 255.0

    # The public image is display-referred. Decode its display curve and add
    # a synthetic sky gradient and rotated edges to make a practice frame.
    linear = np.where(display <= 0.04045, display / 12.92, ((display + 0.055) / 1.055) ** 2.4)
    height, width = linear.shape[:2]
    x = np.linspace(-0.5, 0.5, width, dtype=np.float32)[None, :]
    y = np.linspace(-0.5, 0.5, height, dtype=np.float32)[:, None]
    gradient = 0.84 * x + 0.16 * y
    sky = 0.065 + gradient[..., None] * np.array([0.123, 0.076, 0.010], dtype=np.float32)
    rotation = cv2.getRotationMatrix2D((width / 2, height / 2), -6, 1.0)
    original = cv2.warpAffine(linear * 0.53 + sky, rotation, (width, height))

    steps = [
        ("auto_crop", "自动裁边", {"margin_px": 3}),
        ("gradient_correction", "GC 多尺度去光害", {"smoothness": 0.25, "structure_protection": 1.25}),
        ("mas", "MAS 自适应拉伸", {"target_bg": 0.11, "highlight_protect": 0.65, "color_preserve": 0.9}),
    ]
    frame = original
    results = []
    for op, label, params in steps:
        frame, meta = run_registered_process(op, frame, params)
        results.append((op, label, params, frame, meta))

    doc = workspace.create_document(
        name="M51_Whirlpool_Demo.fits",
        data=original,
        header={
            "OBJECT": "M51",
            "ORIGIN": "ESA/Hubble heic0506a",
            "COMMENT": "Practice image with simulated stacking edges and sky gradient",
        },
        stf_enabled=False,
    )
    for op, label, params, frame, meta in results:
        doc.push_history(label, params, frame, op=op, meta=meta)
    return doc
