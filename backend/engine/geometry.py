"""Geometry transformations: DynamicCrop, arbitrary/right-angle rotation, flip, and integer binning."""

from __future__ import annotations

import cv2
import numpy as np


def geometry_transform(
    data: np.ndarray,
    crop_x: float = 0.0,
    crop_y: float = 0.0,
    crop_w: float = 1.0,
    crop_h: float = 1.0,
    rotate_deg: float = 0.0,
    flip_h: bool = False,
    flip_v: bool = False,
    bin_factor: int = 1,
) -> np.ndarray:
    """Apply normalized crop, rotation, horizontal/vertical flip, and integer SNR binning."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = work.shape[:2]

    # 1. Normalized crop [0, 1] with safety floor (>= 16 px)
    cx = float(np.clip(crop_x, 0.0, 0.95))
    cy = float(np.clip(crop_y, 0.0, 0.95))
    cw = float(np.clip(crop_w, 0.05, 1.0 - cx))
    ch = float(np.clip(crop_h, 0.05, 1.0 - cy))

    x0 = int(round(cx * w))
    y0 = int(round(cy * h))
    x1 = min(w, max(x0 + 16, int(round((cx + cw) * w))))
    y1 = min(h, max(y0 + 16, int(round((cy + ch) * h))))
    if x0 > 0 or y0 > 0 or x1 < w or y1 < h:
        work = work[y0:y1, x0:x1]

    # 2. Rotation
    ang = float(rotate_deg) % 360.0
    if abs(ang) > 1e-4:
        if abs(ang - 90.0) < 1e-4:
            work = np.rot90(work, k=-1)
        elif abs(ang - 180.0) < 1e-4:
            work = np.rot90(work, k=2)
        elif abs(ang - 270.0) < 1e-4:
            work = np.rot90(work, k=1)
        else:
            rh, rw = work.shape[:2]
            mat = cv2.getRotationMatrix2D((rw * 0.5, rh * 0.5), -ang, 1.0)
            work = cv2.warpAffine(
                work,
                mat,
                (rw, rh),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=0.0,
            )

    # 3. Flips
    if flip_h:
        work = np.fliplr(work)
    if flip_v:
        work = np.flipud(work)

    # 4. Integer binning (exact block average -> boosts SNR by factor b)
    b = max(1, min(4, int(bin_factor)))
    if b > 1:
        bh, bw = work.shape[0] // b, work.shape[1] // b
        if bh >= 4 and bw >= 4:
            trimmed = work[: bh * b, : bw * b]
            if trimmed.ndim == 2:
                work = trimmed.reshape(bh, b, bw, b).mean(axis=(1, 3))
            else:
                work = trimmed.reshape(bh, b, bw, b, trimmed.shape[2]).mean(axis=(1, 3))

    return np.clip(np.ascontiguousarray(work), 0.0, 1.0).astype(np.float32)
