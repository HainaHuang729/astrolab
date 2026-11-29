"""32-bit floating-point soft CloneStamp retouching engine."""

from __future__ import annotations

from typing import Any

import numpy as np


def apply_clone_stamp(
    data: np.ndarray,
    strokes: list[dict[str, Any]],
) -> np.ndarray:
    """Apply soft circular 32-bit CloneStamp strokes from (src_x, src_y) to (dst_x, dst_y)."""
    if not strokes:
        raise ValueError("请先在画布上绘制至少一笔仿制图章路径")

    work = np.clip(data.astype(np.float32, copy=True), 0.0, 1.0)
    h, w = work.shape[:2]

    for st in strokes:
        sx = int(round(float(st["src_x"])))
        sy = int(round(float(st["src_y"])))
        dx = int(round(float(st["dst_x"])))
        dy = int(round(float(st["dst_y"])))
        radius = max(2, min(150, int(round(float(st.get("radius", 16))))))
        opacity = float(np.clip(st.get("opacity", 1.0), 0.01, 1.0))
        softness = float(np.clip(st.get("softness", 0.65), 0.0, 1.0))

        # Compute mutually valid bounding box offsets around src and dst centers
        x_lo = max(-radius, -sx, -dx)
        x_hi = min(radius, w - 1 - sx, w - 1 - dx)
        y_lo = max(-radius, -sy, -dy)
        y_hi = min(radius, h - 1 - sy, h - 1 - dy)
        if x_hi < x_lo or y_hi < y_lo:
            continue

        ox = np.arange(x_lo, x_hi + 1, dtype=np.float32)
        oy = np.arange(y_lo, y_hi + 1, dtype=np.float32)
        oxx, oyy = np.meshgrid(ox, oy)
        dist_norm = np.sqrt(oxx * oxx + oyy * oyy) / float(radius)

        inner = max(0.0, 1.0 - softness)
        if softness <= 1e-4:
            alpha = (dist_norm <= 1.0).astype(np.float32)
        else:
            t = np.clip((dist_norm - inner) / max(1.0 - inner, 1e-4), 0.0, 1.0)
            # Smooth raised-cosine edge falloff
            alpha = np.where(dist_norm <= inner, 1.0, 0.5 * (1.0 + np.cos(np.pi * t))).astype(
                np.float32
            )
            alpha = np.where(dist_norm <= 1.0, alpha, 0.0)
        alpha *= opacity

        src_patch = work[sy + y_lo : sy + y_hi + 1, sx + x_lo : sx + x_hi + 1]
        dst_patch = work[dy + y_lo : dy + y_hi + 1, dx + x_lo : dx + x_hi + 1]
        if work.ndim == 3:
            a = alpha[..., np.newaxis]
        else:
            a = alpha
        work[dy + y_lo : dy + y_hi + 1, dx + x_lo : dx + x_hi + 1] = (
            dst_patch * (1.0 - a) + src_patch * a
        )

    return np.clip(work, 0.0, 1.0).astype(np.float32)
