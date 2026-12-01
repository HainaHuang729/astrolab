"""Geometry transformations: DynamicCrop, arbitrary/right-angle rotation, flip, and integer binning."""

from __future__ import annotations

import math
from typing import Any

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
    *,
    meta: dict[str, Any] | None = None,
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

    # Map output pixel centers back to the input, in zero-based (x, y) coordinates.
    mapping = np.array([[1, 0, x0], [0, 1, y0], [0, 0, 1]], dtype=float)
    rh, rw = work.shape[:2]

    # 2. Rotation
    ang = float(rotate_deg) % 360.0
    if abs(ang) > 1e-4:
        if abs(ang - 90.0) < 1e-4:
            work = np.rot90(work, k=-1)
            mapping = mapping @ [[0, 1, 0], [-1, 0, rh - 1], [0, 0, 1]]
        elif abs(ang - 180.0) < 1e-4:
            work = np.rot90(work, k=2)
            mapping = mapping @ [[-1, 0, rw - 1], [0, -1, rh - 1], [0, 0, 1]]
        elif abs(ang - 270.0) < 1e-4:
            work = np.rot90(work, k=1)
            mapping = mapping @ [[0, -1, rw - 1], [1, 0, 0], [0, 0, 1]]
        else:
            mat = cv2.getRotationMatrix2D((rw * 0.5, rh * 0.5), -ang, 1.0)
            mapping = mapping @ np.vstack([cv2.invertAffineTransform(mat), [0, 0, 1]])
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
        mapping = mapping @ [[-1, 0, work.shape[1] - 1], [0, 1, 0], [0, 0, 1]]
    if flip_v:
        work = np.flipud(work)
        mapping = mapping @ [[1, 0, 0], [0, -1, work.shape[0] - 1], [0, 0, 1]]

    # 4. Integer binning (exact block average -> boosts SNR by factor b)
    b = max(1, min(4, int(bin_factor)))
    if b > 1:
        bh, bw = work.shape[0] // b, work.shape[1] // b
        if bh >= 4 and bw >= 4:
            center = (b - 1) / 2
            mapping = mapping @ [[b, 0, center], [0, b, center], [0, 0, 1]]
            trimmed = work[: bh * b, : bw * b]
            if trimmed.ndim == 2:
                work = trimmed.reshape(bh, b, bw, b).mean(axis=(1, 3))
            else:
                work = trimmed.reshape(bh, b, bw, b, trimmed.shape[2]).mean(axis=(1, 3))

    if meta is not None:
        meta["pixel_transform"] = mapping.tolist()
    return np.clip(np.ascontiguousarray(work), 0.0, 1.0).astype(np.float32)


def invert_image(data: np.ndarray) -> np.ndarray:
    """Invert 32-bit float image (1.0 - x), helpful for inspecting faint IFN & dust lanes."""
    return (1.0 - np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)).astype(np.float32)


def rescale_image(
    data: np.ndarray,
    low_pct: float = 0.0,
    high_pct: float = 100.0,
) -> np.ndarray:
    """Rescale image intensities from [low_pct, high_pct] linearly into [0.0, 1.0]."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    lp = float(np.clip(low_pct, 0.0, 49.0))
    hp = float(np.clip(high_pct, lp + 1.0, 100.0))
    lo = float(np.min(work)) if lp <= 0.0 else float(np.percentile(work, lp))
    hi = float(np.max(work)) if hp >= 100.0 else float(np.percentile(work, hp))
    span = max(hi - lo, 1e-6)
    return np.clip((work - lo) / span, 0.0, 1.0).astype(np.float32)


def convolution_blur(
    data: np.ndarray,
    sigma_x: float = 2.0,
    sigma_y: float = 2.0,
    angle_deg: float = 0.0,
    shape: float = 2.0,
) -> np.ndarray:
    """PixInsight Convolution: apply rotated generalized Gaussian kernel (ideal for mask smoothing)."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    sx = max(0.3, min(25.0, float(sigma_x)))
    sy = max(0.3, min(25.0, float(sigma_y)))
    p = max(0.5, min(6.0, float(shape)))
    r = max(2, min(40, int(math.ceil(3.0 * max(sx, sy)))))
    yy, xx = np.mgrid[-r : r + 1, -r : r + 1].astype(np.float64)
    th = math.radians(float(angle_deg))
    ct, st = math.cos(th), math.sin(th)
    xr = xx * ct + yy * st
    yr = -xx * st + yy * ct
    d2 = (xr / sx) ** 2 + (yr / sy) ** 2
    kern = np.exp(-0.5 * np.power(d2, p * 0.5)).astype(np.float32)
    kern /= max(float(np.sum(kern)), 1e-8)
    out = cv2.filter2D(work, -1, kern, borderType=cv2.BORDER_REFLECT)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def binarize_image(data: np.ndarray, threshold: float = 0.5) -> np.ndarray:
    """PixInsight Binarize: threshold float32 image into strict 0.0 / 1.0 mask."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    return (work >= float(np.clip(threshold, 0.0, 1.0))).astype(np.float32)


def auto_crop_valid_rect(
    data: np.ndarray,
    threshold: float = 1e-4,
    margin_px: int = 2,
) -> tuple[np.ndarray, dict[str, int | float | list[int]]]:
    """Find largest axis-aligned inscribed rectangle containing only valid non-black pixels (post-stack/mosaic AutoCrop)."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = work.shape[:2]
    thr = float(np.clip(threshold, 0.0, 0.2))
    valid = (work > thr) if work.ndim == 2 else (np.max(work, axis=2) > thr)

    heights = np.zeros(w, dtype=np.int32)
    best_area = 0
    best_rect = (0, 0, w, h)

    for y in range(h):
        row = valid[y]
        heights = np.where(row, heights + 1, 0)
        stack: list[tuple[int, int]] = []  # (start_col, height)
        for x in range(w + 1):
            cur_h = int(heights[x]) if x < w else 0
            start = x
            while stack and stack[-1][1] > cur_h:
                st_x, prev_h = stack.pop()
                area = prev_h * (x - st_x)
                if area > best_area:
                    best_area = area
                    best_rect = (st_x, y - prev_h + 1, x, y + 1)
                start = st_x
            if not stack or stack[-1][1] < cur_h:
                stack.append((start, cur_h))

    if best_area < 64:
        return work.copy(), {
            "x0": 0,
            "y0": 0,
            "x1": w,
            "y1": h,
            "orig_shape": [w, h],
            "crop_shape": [w, h],
            "retained_pct": 100.0,
        }

    m = max(0, min(16, int(margin_px)))
    x0, y0, x1, y1 = best_rect
    if (x1 - x0) > 2 * m + 16:
        x0 += m
        x1 -= m
    if (y1 - y0) > 2 * m + 16:
        y0 += m
        y1 -= m

    cropped = np.ascontiguousarray(work[y0:y1, x0:x1], dtype=np.float32)
    retained = round(100.0 * float((x1 - x0) * (y1 - y0)) / max(float(w * h), 1.0), 1)
    return cropped, {
        "x0": int(x0),
        "y0": int(y0),
        "x1": int(x1),
        "y1": int(y1),
        "orig_shape": [w, h],
        "crop_shape": [int(x1 - x0), int(y1 - y0)],
        "retained_pct": retained,
    }
