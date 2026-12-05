"""High-order multi-frame & specialized imaging engines for AstroLab v5.5:
HDRComposition, CometAlignment, DynamicAlignment, LinearDefectDetection, and DeBanding.
"""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import gaussian_filter1d, median_filter

from backend.engine.preprocess import align_frame, detect_stars, integrate_frames


def _lum2d(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return img.astype(np.float32, copy=False)
    return (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)


def _match_linear_scale(
    ref: np.ndarray,
    src: np.ndarray,
    ov_mask: np.ndarray,
) -> np.ndarray:
    """Scale src linearly (a * src + b per channel) to match ref on unsaturated overlap mask."""
    if np.sum(ov_mask) < 30:
        med_r = max(float(np.median(ref)), 1e-4)
        med_s = max(float(np.median(src)), 1e-4)
        gain = float(np.clip(med_r / med_s, 0.25, 32.0))
        return np.maximum(src.astype(np.float64) * gain, 0.0)

    def _fit_1c(r_vals: np.ndarray, s_vals: np.ndarray) -> tuple[float, float]:
        if len(r_vals) < 16 or float(np.std(s_vals)) < 1e-5:
            ratio = float(np.median(r_vals) / max(float(np.median(s_vals)), 1e-5))
            return float(np.clip(ratio, 0.25, 32.0)), 0.0
        # Robust IRLS/two-pass linear regression
        A = np.column_stack([s_vals, np.ones_like(s_vals)])
        coef, _, _, _ = np.linalg.lstsq(A, r_vals, rcond=None)
        res = np.abs(r_vals - (coef[0] * s_vals + coef[1]))
        mad = max(1.4826 * float(np.median(res)), 1e-5)
        keep = res <= 3.0 * mad
        if np.sum(keep) >= 16:
            coef, _, _, _ = np.linalg.lstsq(A[keep], r_vals[keep], rcond=None)
        a = float(np.clip(coef[0], 0.1, 64.0))
        b = float(np.clip(coef[1], -0.25, 0.25))
        return a, b

    if ref.ndim == 2:
        a, b = _fit_1c(ref[ov_mask].astype(np.float64), src[ov_mask].astype(np.float64))
        return np.maximum(a * src.astype(np.float64) + b, 0.0)

    out = np.empty_like(src, dtype=np.float64)
    for c in range(src.shape[2]):
        a, b = _fit_1c(ref[..., c][ov_mask].astype(np.float64), src[..., c][ov_mask].astype(np.float64))
        out[..., c] = np.maximum(a * src[..., c].astype(np.float64) + b, 0.0)
    return out


def hdr_composition(
    frames: list[np.ndarray],
    exposures: list[float] | None = None,
    binarizing_threshold: float = 0.80,
    mask_smoothness: float = 3.0,
) -> tuple[np.ndarray, dict[str, Any]]:
    """PixInsight HDRComposition: blend multiple exposures into a non-clipped 32-bit HDR master."""
    if len(frames) < 2:
        raise ValueError("HDRComposition 需要至少 2 帧不同曝光图像")
    base_shape = frames[0].shape
    for f in frames[1:]:
        if f.shape != base_shape:
            raise ValueError("HDRComposition 所有输入图像尺寸与通道数必须一致")

    thr = float(np.clip(binarizing_threshold, 0.45, 0.96))
    smooth = float(np.clip(mask_smoothness, 0.5, 16.0))

    if exposures is not None and len(exposures) == len(frames):
        order_idx = sorted(range(len(frames)), key=lambda i: -float(exposures[i]))
    else:
        order_idx = sorted(range(len(frames)), key=lambda i: -float(np.percentile(_lum2d(frames[i]), 75.0)))

    ordered = [np.clip(frames[i].astype(np.float32, copy=False), 0.0, 1.0) for i in order_idx]
    hdr = ordered[0].astype(np.float64)
    total_replaced = 0.0

    for short in ordered[1:]:
        lum_h = _lum2d(np.clip(hdr, 0.0, 1.0).astype(np.float32))
        lum_s = _lum2d(short)
        ov = (lum_h >= 0.025) & (lum_h <= thr * 0.92) & (lum_s >= 0.006) & (lum_s <= 0.88)
        short_scaled = _match_linear_scale(hdr, short, ov)

        hard_core = (lum_h >= thr).astype(np.float32)
        mask = cv2.GaussianBlur(hard_core, (0, 0), sigmaX=smooth, sigmaY=smooth)
        mask = np.maximum(mask, (lum_h >= 0.96).astype(np.float32))
        mask = cv2.GaussianBlur(mask, (0, 0), sigmaX=1.0, sigmaY=1.0)
        mask = np.clip(mask, 0.0, 1.0).astype(np.float64)

        w = mask[..., np.newaxis] if hdr.ndim == 3 else mask
        hdr = hdr * (1.0 - w) + short_scaled * w
        total_replaced = max(total_replaced, float(np.mean(mask > 0.1) * 100.0))

    max_val = float(np.max(hdr))
    if max_val > 1.0:
        out = np.clip(hdr / max_val, 0.0, 1.0).astype(np.float32)
    else:
        out = np.clip(hdr, 0.0, 1.0).astype(np.float32)

    return out, {
        "n_frames": len(frames),
        "dynamic_range_gain": round(max(1.0, max_val), 3),
        "replaced_pct": round(total_replaced, 2),
        "binarizing_threshold": thr,
    }


def generate_synthetic_hdr_pair(
    width: int = 320,
    height: int = 240,
    seed: int = 71,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate (long_clipped, short_core, ground_truth_normalized) M42-like HDR test pair."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    cx, cy = width * 0.5, height * 0.5
    r2 = ((xx - cx) / (width * 0.24)) ** 2 + ((yy - cy) / (height * 0.24)) ** 2

    # Background + outer nebula (visible on long exposure)
    bg = np.full((height, width, 3), 0.04, dtype=np.float32)
    neb_outer = 0.24 * np.exp(-r2 * 0.55)
    # Bright core reaching ~3.2 (> 1.0 -> saturates long exposure cleanly)
    core = 2.6 * np.exp(-r2 * 6.5)

    true_hdr = bg.copy()
    true_hdr[..., 0] += neb_outer * 1.15 + core * 1.02
    true_hdr[..., 1] += neb_outer * 0.85 + core * 0.96
    true_hdr[..., 2] += neb_outer * 0.95 + core * 0.92

    # Resolved Trapezium core stars inside clipped plateau + surrounding field stars
    trapezium = [
        (cx - 5.5, cy - 3.5, 0.85, 2.2),
        (cx + 5.5, cy - 2.0, 0.78, 2.2),
        (cx - 2.0, cy + 5.5, 0.90, 2.2),
        (cx + 4.5, cy + 5.0, 0.72, 2.1),
    ]
    for sx, sy, amp, sig in trapezium:
        g = amp * np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2.0 * sig * sig))
        true_hdr += g[..., np.newaxis]

    for _ in range(35):
        sx = float(rng.uniform(12.0, width - 12.0))
        sy = float(rng.uniform(12.0, height - 12.0))
        if abs(sx - cx) < 25 and abs(sy - cy) < 25:
            continue
        amp = float(rng.uniform(0.18, 0.65))
        g = amp * np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2.0 * 1.7 * 1.7))
        true_hdr += g[..., np.newaxis]

    max_true = float(np.max(true_hdr))
    long_exp = np.clip(true_hdr, 0.0, 1.0).astype(np.float32)
    short_exp = np.clip(true_hdr / 4.0, 0.0, 1.0).astype(np.float32)
    true_norm = np.clip(true_hdr / max(max_true, 1e-6), 0.0, 1.0).astype(np.float32)
    return long_exp, short_exp, true_norm


def _estimate_comet_centers(arrays: list[np.ndarray]) -> list[tuple[float, float]]:
    """Auto-detect moving diffuse comet center across frames by subtracting static median stack."""
    stack_lum = np.stack([_lum2d(a) for a in arrays], axis=0)
    static_bg = np.median(stack_lum, axis=0)
    positions: list[tuple[float, float]] = []
    for lum in stack_lum:
        diff = np.maximum(lum - static_bg, 0.0)
        smooth = cv2.GaussianBlur(diff, (0, 0), sigmaX=5.0, sigmaY=5.0)
        py, px = np.unravel_index(int(np.argmax(smooth)), smooth.shape)
        y0, y1 = max(0, py - 8), min(lum.shape[0], py + 9)
        x0, x1 = max(0, px - 8), min(lum.shape[1], px + 9)
        patch = np.maximum(smooth[y0:y1, x0:x1] - float(np.min(smooth[y0:y1, x0:x1])), 0.0)
        s = float(np.sum(patch))
        if s > 1e-6:
            yy, xx = np.mgrid[y0:y1, x0:x1]
            cx = float(np.sum(xx * patch) / s)
            cy = float(np.sum(yy * patch) / s)
        else:
            cx, cy = float(px), float(py)
        positions.append((cx, cy))
    return positions


def comet_alignment(
    frames: list[tuple[str, np.ndarray]],
    comet_positions: list[tuple[float, float]] | None = None,
    start_xy: tuple[float, float] | None = None,
    end_xy: tuple[float, float] | None = None,
    star_subtract: bool = True,
) -> dict[str, Any]:
    """PixInsight CometAlignment: separate stationary starfield from moving comet and merge cleanly."""
    if len(frames) < 3:
        raise ValueError("CometAlignment 需要至少 3 帧序列以分离移动彗星与静止星场")

    names = [n for n, _ in frames]
    arrays = [np.clip(a.astype(np.float32, copy=False), 0.0, 1.0) for _, a in frames]
    h, w = arrays[0].shape[:2]

    # Step 0: Star-align all frames to frame 0 when stars are present
    ref_stars = detect_stars(arrays[0], threshold_sigma=5.0, max_stars=60)
    star_aligned: list[np.ndarray] = [arrays[0]]
    for arr in arrays[1:]:
        tgt_stars = detect_stars(arr, threshold_sigma=5.0, max_stars=60)
        if len(ref_stars) >= 4 and len(tgt_stars) >= 4:
            al, ainfo = align_frame(arr, ref_stars, tgt_stars, (h, w))
            if abs(ainfo.get("dx", 0.0)) < w * 0.25 and abs(ainfo.get("dy", 0.0)) < h * 0.25:
                star_aligned.append(al)
                continue
        star_aligned.append(arr)

    # Resolve comet positions per frame
    n = len(star_aligned)
    if comet_positions is not None and len(comet_positions) == n:
        positions = [(float(x), float(y)) for x, y in comet_positions]
    elif start_xy is not None and end_xy is not None:
        x0, y0 = float(start_xy[0]), float(start_xy[1])
        x1, y1 = float(end_xy[0]), float(end_xy[1])
        positions = [
            (x0 + (x1 - x0) * (i / max(n - 1, 1)), y0 + (y1 - y0) * (i / max(n - 1, 1)))
            for i in range(n)
        ]
    else:
        positions = _estimate_comet_centers(star_aligned)

    # Step A: Stars-only integration clips moving comet via Winsorized Sigma Clipping
    stars_only = integrate_frames(
        star_aligned, method="winsorized_sigma", sigma_low=2.0, sigma_high=2.0
    )

    # Step B: Shift each frame to align comet to frame 0's position (optionally subtracting stars)
    c0x, c0y = positions[0]
    if star_aligned[0].ndim == 3:
        bg_level = np.median(stars_only, axis=(0, 1), keepdims=True).astype(np.float32)
    else:
        bg_level = float(np.median(stars_only))

    comet_frames: list[np.ndarray] = []
    for arr, (cx, cy) in zip(star_aligned, positions):
        dx = c0x - cx
        dy = c0y - cy
        mat = np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]], dtype=np.float32)
        shifted_frame = cv2.warpAffine(
            arr, mat, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT
        )
        if star_subtract:
            shifted_stars = cv2.warpAffine(
                stars_only, mat, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT
            )
            cleaned = np.clip(shifted_frame - shifted_stars + bg_level, 0.0, 1.0).astype(np.float32)
            comet_frames.append(cleaned)
        else:
            comet_frames.append(shifted_frame)

    comet_only = integrate_frames(
        comet_frames, method="winsorized_sigma", sigma_low=1.9, sigma_high=1.9
    )

    # Step C: Recombine crisp stationary stars + crisp aligned comet
    if comet_only.ndim == 3:
        bg_c = np.median(comet_only, axis=(0, 1), keepdims=True)
    else:
        bg_c = float(np.median(comet_only))
    comet_sig = np.maximum(comet_only - bg_c, 0.0)
    combined = np.clip(stars_only + comet_sig, 0.0, 1.0).astype(np.float32)

    return {
        "stars_only": stars_only,
        "comet_only": comet_only,
        "combined": combined,
        "positions": [[round(x, 2), round(y, 2)] for x, y in positions],
        "n_frames": n,
        "frame_names": names,
    }


def generate_synthetic_comet_sequence(
    n_frames: int = 5,
    width: int = 280,
    height: int = 220,
    seed: int = 88,
) -> tuple[list[tuple[str, np.ndarray]], list[tuple[float, float]], np.ndarray]:
    """Generate N frames with fixed stars + a crisp cyan/green comet moving (+16, -9) px/frame."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)

    static_sky = np.full((height, width, 3), 0.04, dtype=np.float32)
    # Fixed background starfield
    for _ in range(42):
        sx = float(rng.uniform(14.0, width - 14.0))
        sy = float(rng.uniform(14.0, height - 14.0))
        amp = float(rng.uniform(0.35, 0.82))
        tint = np.array([rng.uniform(0.85, 1.0), rng.uniform(0.88, 1.0), rng.uniform(0.85, 1.0)], dtype=np.float32)
        g = amp * np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2.0 * 1.6 * 1.6))
        static_sky += g[..., np.newaxis] * tint
    static_sky = np.clip(static_sky, 0.0, 1.0).astype(np.float32)

    frames: list[tuple[str, np.ndarray]] = []
    positions: list[tuple[float, float]] = []
    start_x, start_y = 92.0, 145.0
    vx, vy = 16.0, -9.0

    for i in range(n_frames):
        cx = start_x + vx * i
        cy = start_y + vy * i
        positions.append((cx, cy))
        # Coma + anti-solar tail extending (-dx, -dy)
        coma = 0.62 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 5.2 * 5.2))
        tail_x = xx - (cx - 14.0)
        tail_y = yy - (cy + 8.0)
        rot_par = tail_x * (-0.86) + tail_y * (0.50)
        rot_perp = -tail_x * (0.50) + tail_y * (-0.86)
        tail = 0.28 * np.exp(-(rot_perp ** 2) / (2.0 * 6.5 ** 2)) * np.exp(-np.maximum(rot_par, 0.0) / 28.0) * (rot_par >= -8.0)
        comet_rgb = np.zeros_like(static_sky)
        comet_rgb[..., 0] = (coma + tail) * 0.35
        comet_rgb[..., 1] = (coma + tail) * 0.95
        comet_rgb[..., 2] = (coma + tail) * 0.85
        noise = rng.normal(0.0, 0.004, static_sky.shape).astype(np.float32)
        frame = np.clip(static_sky + comet_rgb + noise, 0.0, 1.0).astype(np.float32)
        frames.append((f"Comet_Sub_{i + 1:02d}.fits", frame))

    return frames, positions, static_sky


def _fit_similarity_pts(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    s_mean = np.mean(src, axis=0)
    d_mean = np.mean(dst, axis=0)
    sc = src - s_mean
    dc = dst - d_mean
    denom = max(float(np.sum(sc * sc)), 1e-12)
    a = float(np.sum(sc[:, 0] * dc[:, 0] + sc[:, 1] * dc[:, 1])) / denom
    b = float(np.sum(sc[:, 0] * dc[:, 1] - sc[:, 1] * dc[:, 0])) / denom
    tx = float(d_mean[0] - (a * s_mean[0] - b * s_mean[1]))
    ty = float(d_mean[1] - (b * s_mean[0] + a * s_mean[1]))
    return np.array([[a, -b, tx], [b, a, ty]], dtype=np.float64)


def _fit_affine_pts(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    A = np.column_stack([src[:, 0], src[:, 1], np.ones(len(src), dtype=np.float64)])
    cx, _, _, _ = np.linalg.lstsq(A, dst[:, 0], rcond=None)
    cy, _, _, _ = np.linalg.lstsq(A, dst[:, 1], rcond=None)
    return np.vstack([cx, cy]).astype(np.float64)


def dynamic_alignment(
    target: np.ndarray,
    reference: np.ndarray,
    src_points: list[tuple[float, float]] | list[list[float]],
    dst_points: list[tuple[float, float]] | list[list[float]],
    mode: str = "similarity",
) -> tuple[np.ndarray, dict[str, Any]]:
    """PixInsight DynamicAlignment: interactive control-point image registration."""
    if len(src_points) != len(dst_points):
        raise ValueError("源控制点与目标控制点数量必须一致")
    n_pts = len(src_points)
    m_norm = mode.lower()
    if m_norm == "homography" and n_pts < 4:
        raise ValueError("Homography 投影变换至少需要 4 对控制点")
    if n_pts < 3:
        raise ValueError("DynamicAlignment 至少需要 3 对控制点")

    src = np.asarray(src_points, dtype=np.float64)
    dst = np.asarray(dst_points, dtype=np.float64)
    h, w = reference.shape[:2]
    work = np.clip(target.astype(np.float32, copy=False), 0.0, 1.0)

    if m_norm == "similarity":
        mat = _fit_similarity_pts(src, dst)
        aligned = cv2.warpAffine(
            work, mat.astype(np.float32), (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT
        )
        pred = src @ mat[:, :2].T + mat[:, 2]
        rms_px = float(np.sqrt(np.mean(np.sum((pred - dst) ** 2, axis=1))))
    elif m_norm == "homography":
        H, _ = cv2.findHomography(src, dst, method=0)
        if H is None:
            raise ValueError("控制点共线，无法求解 Homography")
        aligned = cv2.warpPerspective(
            work, H.astype(np.float32), (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT
        )
        hom = np.column_stack([src, np.ones(n_pts)]) @ H.T
        pred = hom[:, :2] / np.maximum(hom[:, 2:3], 1e-8)
        rms_px = float(np.sqrt(np.mean(np.sum((pred - dst) ** 2, axis=1))))
    elif m_norm == "tps":
        mat_aff = _fit_affine_pts(src, dst)
        inv_aff = _fit_affine_pts(dst, src)
        pred_inv = dst @ inv_aff[:, :2].T + inv_aff[:, 2]
        res_inv = src - pred_inv
        rbf = RBFInterpolator(dst, res_inv, kernel="thin_plate_spline", smoothing=0.2)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        grid = np.column_stack([xx.ravel(), yy.ravel()])
        base = grid @ inv_aff[:, :2].T + inv_aff[:, 2]
        corr = rbf(grid)
        map_x = (base[:, 0] + corr[:, 0]).reshape(h, w).astype(np.float32)
        map_y = (base[:, 1] + corr[:, 1]).reshape(h, w).astype(np.float32)
        aligned = cv2.remap(
            work, map_x, map_y, interpolation=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT
        )
        fwd_res = dst - (src @ mat_aff[:, :2].T + mat_aff[:, 2])
        rbf_fwd = RBFInterpolator(src, fwd_res, kernel="thin_plate_spline", smoothing=0.2)
        pred = (src @ mat_aff[:, :2].T + mat_aff[:, 2]) + rbf_fwd(src)
        rms_px = float(np.sqrt(np.mean(np.sum((pred - dst) ** 2, axis=1))))
    else:
        m_norm = "affine"
        mat = _fit_affine_pts(src, dst)
        aligned = cv2.warpAffine(
            work, mat.astype(np.float32), (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT
        )
        pred = src @ mat[:, :2].T + mat[:, 2]
        rms_px = float(np.sqrt(np.mean(np.sum((pred - dst) ** 2, axis=1))))

    return np.clip(aligned, 0.0, 1.0).astype(np.float32), {
        "mode": m_norm,
        "points": n_pts,
        "rms_px": round(rms_px, 4),
    }


def detect_linear_defects(
    frames: np.ndarray | list[np.ndarray],
    sigma_threshold: float = 4.0,
    orientation: str = "both",
) -> dict[str, Any]:
    """PixInsight LinearDefectDetection: locate hot/dead sensor columns and rows via median profile MAD."""
    if isinstance(frames, list):
        lums = [_lum2d(np.clip(f.astype(np.float32, copy=False), 0.0, 1.0)) for f in frames]
        med_img = np.median(np.stack(lums, axis=0), axis=0)
    else:
        med_img = _lum2d(np.clip(frames.astype(np.float32, copy=False), 0.0, 1.0))

    sig = float(np.clip(sigma_threshold, 1.5, 20.0))
    orient = orientation.lower()
    h, w = med_img.shape
    defect_cols: list[int] = []
    defect_rows: list[int] = []

    if orient in ("both", "columns", "cols") and w >= 8:
        col_prof = np.median(med_img, axis=0)
        smooth_c = median_filter(col_prof, size=min(11, max(3, w // 4)))
        rc = col_prof - smooth_c
        med_rc = float(np.median(rc))
        mad_c = max(1.4826 * float(np.median(np.abs(rc - med_rc))), 1e-6)
        defect_cols = [int(i) for i in np.where(np.abs(rc - med_rc) > sig * mad_c)[0]]

    if orient in ("both", "rows") and h >= 8:
        row_prof = np.median(med_img, axis=1)
        smooth_r = median_filter(row_prof, size=min(11, max(3, h // 4)))
        rr = row_prof - smooth_r
        med_rr = float(np.median(rr))
        mad_r = max(1.4826 * float(np.median(np.abs(rr - med_rr))), 1e-6)
        defect_rows = [int(i) for i in np.where(np.abs(rr - med_rr) > sig * mad_r)[0]]

    return {
        "defect_cols": defect_cols,
        "defect_rows": defect_rows,
        "n_cols": len(defect_cols),
        "n_rows": len(defect_rows),
        "orientation": orient,
    }


def apply_defect_map(
    data: np.ndarray,
    defect_cols: list[int],
    defect_rows: list[int],
) -> np.ndarray:
    """Repair detected bad sensor columns and rows via linear neighbor interpolation."""
    out = np.clip(data.astype(np.float32, copy=True), 0.0, 1.0)
    h, w = out.shape[:2]

    if defect_cols and len(defect_cols) < w - 1:
        bad_c = np.zeros(w, dtype=bool)
        for c in defect_cols:
            if 0 <= c < w:
                bad_c[c] = True
        good_c = np.where(~bad_c)[0]
        if len(good_c) >= 2:
            for c in np.where(bad_c)[0]:
                idx_r = int(np.searchsorted(good_c, c))
                if idx_r == 0:
                    out[:, c] = out[:, good_c[0]]
                elif idx_r >= len(good_c):
                    out[:, c] = out[:, good_c[-1]]
                else:
                    lc, rc = int(good_c[idx_r - 1]), int(good_c[idx_r])
                    t = float(c - lc) / float(rc - lc)
                    out[:, c] = (1.0 - t) * out[:, lc] + t * out[:, rc]

    if defect_rows and len(defect_rows) < h - 1:
        bad_r = np.zeros(h, dtype=bool)
        for r in defect_rows:
            if 0 <= r < h:
                bad_r[r] = True
        good_r = np.where(~bad_r)[0]
        if len(good_r) >= 2:
            for r in np.where(bad_r)[0]:
                idx_d = int(np.searchsorted(good_r, r))
                if idx_d == 0:
                    out[r, :] = out[good_r[0], :]
                elif idx_d >= len(good_r):
                    out[r, :] = out[good_r[-1], :]
                else:
                    ur, dr = int(good_r[idx_d - 1]), int(good_r[idx_d])
                    t = float(r - ur) / float(dr - ur)
                    out[r, :] = (1.0 - t) * out[ur, :] + t * out[dr, :]

    return np.clip(out, 0.0, 1.0).astype(np.float32)


def _deband_1d_horizontal(
    ch: np.ndarray,
    amount: float,
    sigma_protect: float,
    protect_highlights: bool,
) -> tuple[np.ndarray, float, float]:
    h, w = ch.shape
    g_med = float(np.median(ch))
    g_mad = max(1.4826 * float(np.median(np.abs(ch - g_med))), 1e-5)
    bg_thresh = g_med + sigma_protect * g_mad

    row_med = np.empty(h, dtype=np.float64)
    for y in range(h):
        row = ch[y]
        bg_px = row[row <= bg_thresh]
        row_med[y] = float(np.median(bg_px)) if len(bg_px) >= 8 else float(np.median(row))

    base = gaussian_filter1d(row_med, sigma=min(12.0, max(2.0, h * 0.08)))
    band = row_med - base
    rms_before = float(np.sqrt(np.mean(band * band)))

    if protect_highlights:
        w_hl = np.clip(1.0 - (ch - (g_med + 4.0 * g_mad)) / max(0.3, 1.0 - g_med), 0.15, 1.0)
    else:
        w_hl = 1.0

    cleaned = np.clip(ch - amount * band[:, np.newaxis] * w_hl, 0.0, 1.0).astype(np.float32)

    row_after = np.empty(h, dtype=np.float64)
    for y in range(h):
        row = cleaned[y]
        bg_px = row[row <= bg_thresh]
        row_after[y] = float(np.median(bg_px)) if len(bg_px) >= 8 else float(np.median(row))
    band_after = row_after - gaussian_filter1d(row_after, sigma=min(12.0, max(2.0, h * 0.08)))
    rms_after = float(np.sqrt(np.mean(band_after * band_after)))
    return cleaned, rms_before, rms_after


def debanding_reduction(
    data: np.ndarray,
    amount: float = 0.8,
    direction: str = "horizontal",
    sigma_protect: float = 1.5,
    protect_highlights: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """CanonBandingReduction / CMOS DeBanding: remove row/column fixed-pattern sensor banding."""
    amt = float(np.clip(amount, 0.0, 1.0))
    sig_p = float(np.clip(sigma_protect, 0.5, 6.0))
    dir_norm = direction.lower()
    work = np.clip(data.astype(np.float32, copy=True), 0.0, 1.0)

    def _run_2d(ch2: np.ndarray) -> tuple[np.ndarray, float, float]:
        r_b_all: list[float] = []
        r_a_all: list[float] = []
        cur = ch2
        if dir_norm in ("horizontal", "both"):
            cur, rb, ra = _deband_1d_horizontal(cur, amt, sig_p, protect_highlights)
            r_b_all.append(rb)
            r_a_all.append(ra)
        if dir_norm in ("vertical", "both"):
            cur_t, rb, ra = _deband_1d_horizontal(cur.T, amt, sig_p, protect_highlights)
            cur = cur_t.T
            r_b_all.append(rb)
            r_a_all.append(ra)
        return cur, float(np.mean(r_b_all or [0.0])), float(np.mean(r_a_all or [0.0]))

    if work.ndim == 2:
        out, rb, ra = _run_2d(work)
        return out, {
            "banding_rms_before": round(rb, 6),
            "banding_rms_after": round(ra, 6),
            "direction": dir_norm,
        }

    out = np.empty_like(work)
    rbs, ras = [], []
    for c in range(work.shape[2]):
        out[..., c], rb, ra = _run_2d(work[..., c])
        rbs.append(rb)
        ras.append(ra)
    return out, {
        "banding_rms_before": round(float(np.mean(rbs)), 6),
        "banding_rms_after": round(float(np.mean(ras)), 6),
        "direction": dir_norm,
    }


def orton_dream_glow(
    data: np.ndarray,
    amount: float = 0.25,
    radius_mid: float = 12.0,
    radius_wide: float = 32.0,
    lum_threshold: float = 0.08,
    star_bloom: float = 0.18,
    bloom_desaturate: float = 0.65,
) -> np.ndarray:
    """Apply dual-scale dreamy Orton mist glow and desaturated highlight Pro-Mist bloom."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    amt = float(np.clip(amount, 0.0, 1.0))
    sb = float(np.clip(star_bloom, 0.0, 1.0))
    if amt <= 1e-4 and sb <= 1e-4:
        return work.copy()

    rm = float(max(1.0, radius_mid))
    rw = float(max(rm + 1.0, radius_wide))
    lum = _lum2d(work)
    out = work.copy()

    if amt > 1e-4:
        glow_m = cv2.GaussianBlur(work, (0, 0), sigmaX=rm, sigmaY=rm)
        glow_w = cv2.GaussianBlur(work, (0, 0), sigmaX=rw, sigmaY=rw)
        dream_glow = (0.55 * glow_m + 0.45 * glow_w).astype(np.float32)
        lum_gate = np.maximum(lum, _lum2d(dream_glow))
        glow_alpha = (np.clip((lum_gate - float(lum_threshold)) / 0.34, 0.0, 1.0) * amt).astype(np.float32)
        if work.ndim == 3:
            glow_alpha = glow_alpha[..., np.newaxis]
        screen_glow = 1.0 - (1.0 - work) * (1.0 - dream_glow)
        out = np.clip(work * (1.0 - glow_alpha) + screen_glow * glow_alpha, 0.0, 1.0).astype(np.float32)

    if sb > 1e-4:
        hi = np.maximum(0.0, work - 0.55).astype(np.float32)
        b_sig = max(2.0, rm * 0.6)
        bloom = cv2.GaussianBlur(hi, (0, 0), sigmaX=b_sig, sigmaY=b_sig)
        if bloom.ndim == 3:
            bd = float(np.clip(bloom_desaturate, 0.0, 1.0))
            lum_b = _lum2d(bloom)[..., np.newaxis]
            bloom = ((1.0 - bd) * bloom + bd * lum_b).astype(np.float32)
        out = np.clip(out + sb * bloom, 0.0, 1.0).astype(np.float32)

    return out
