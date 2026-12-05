"""Automatic Background Extraction (ABE) and Dynamic Background Extraction (DBE)."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from scipy.interpolate import RBFInterpolator


def _poly_design_matrix(x_norm: np.ndarray, y_norm: np.ndarray, degree: int) -> np.ndarray:
    """Build 2D polynomial Vandermonde matrix up to total degree."""
    cols = []
    for total in range(degree + 1):
        for i in range(total + 1):
            j = total - i
            cols.append((x_norm ** i) * (y_norm ** j))
    return np.column_stack(cols).astype(np.float64)


def _fit_poly_surface(
    pts_xy: np.ndarray,
    values: np.ndarray,
    width: int,
    height: int,
    degree: int,
) -> np.ndarray:
    """Fit a smooth 2D polynomial surface of given degree over normalized coordinates."""
    xn = (pts_xy[:, 0] / max(width - 1, 1)) * 2.0 - 1.0
    yn = (pts_xy[:, 1] / max(height - 1, 1)) * 2.0 - 1.0
    a_mat = _poly_design_matrix(xn, yn, degree)
    coeffs, _, _, _ = np.linalg.lstsq(a_mat, values.astype(np.float64), rcond=None)

    step = max(2, min(height, width) // 160)
    gy = np.linspace(-1.0, 1.0, max(2, height // step), dtype=np.float64)
    gx = np.linspace(-1.0, 1.0, max(2, width // step), dtype=np.float64)
    gxx, gyy = np.meshgrid(gx, gy)
    grid_a = _poly_design_matrix(gxx.ravel(), gyy.ravel(), degree)
    coarse = (grid_a @ coeffs).reshape(gxx.shape).astype(np.float32)
    return cv2.resize(coarse, (width, height), interpolation=cv2.INTER_CUBIC)


def _sample_box_values(data: np.ndarray, samples: list[dict[str, Any]], default_radius: int) -> tuple[np.ndarray, np.ndarray]:
    """Compute robust background medians (rejecting top-20% bright star pixels) at sample boxes."""
    h, w = data.shape[:2]
    is_rgb = data.ndim == 3
    pts: list[list[float]] = []
    vals: list[list[float]] = []

    for s in samples:
        cx = int(round(float(s["x"])))
        cy = int(round(float(s["y"])))
        r = max(2, int(s.get("radius", default_radius)))
        x0, x1 = max(0, cx - r), min(w, cx + r + 1)
        y0, y1 = max(0, cy - r), min(h, cy + r + 1)
        if x1 <= x0 or y1 <= y0:
            continue
        patch = data[y0:y1, x0:x1]
        if is_rgb:
            lum = 0.2126 * patch[..., 0] + 0.7152 * patch[..., 1] + 0.0722 * patch[..., 2]
            cutoff = float(np.percentile(lum, 80.0))
            mask = lum <= cutoff
            if not np.any(mask):
                mask = np.ones_like(lum, dtype=bool)
            med = [float(np.median(patch[..., c][mask])) for c in range(3)]
        else:
            cutoff = float(np.percentile(patch, 80.0))
            mask = patch <= cutoff
            if not np.any(mask):
                mask = np.ones_like(patch, dtype=bool)
            med = [float(np.median(patch[mask]))]
        pts.append([float(cx), float(cy)])
        vals.append(med)

    if not pts:
        raise ValueError("没有有效的背景采样点")
    return np.asarray(pts, dtype=np.float64), np.asarray(vals, dtype=np.float64)


def _resolve_sky_mask(
    data: np.ndarray,
    sky_mask: np.ndarray | None,
    protect_ground: bool,
) -> np.ndarray | None:
    if sky_mask is not None:
        return np.clip(sky_mask.astype(np.float32, copy=False), 0.0, 1.0)
    if protect_ground:
        from backend.engine.mask import create_sky_ground_mask

        sm, _ = create_sky_ground_mask(data, target="sky", feather_px=12.0, refine_treeline=True)
        return np.clip(sm.astype(np.float32, copy=False), 0.0, 1.0)
    return None


def auto_background_samples(
    data: np.ndarray,
    grid_x: int = 8,
    grid_y: int = 6,
    box_radius: int = 12,
    tolerance: float = 1.5,
    *,
    sky_mask: np.ndarray | None = None,
    protect_ground: bool = False,
) -> list[dict[str, Any]]:
    """Place a grid of samples and discard boxes sitting on bright nebula/stars or foreground ground."""
    h, w = data.shape[:2]
    lum = (
        data
        if data.ndim == 2
        else (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2])
    )
    sm = _resolve_sky_mask(data, sky_mask, protect_ground)
    if sm is not None and int(np.sum(sm > 0.75)) >= 32:
        sky_vals = lum[sm > 0.75]
        g_med = float(np.median(sky_vals))
        g_mad = max(float(np.median(np.abs(sky_vals - g_med))) * 1.4826, 1e-5)
    else:
        g_med = float(np.median(lum))
        g_mad = max(float(np.median(np.abs(lum - g_med))) * 1.4826, 1e-5)
    limit = g_med + float(tolerance) * g_mad

    r = max(4, min(box_radius, min(h, w) // 16))
    xs = np.linspace(r + 8, max(r + 9, w - r - 8), max(2, grid_x), dtype=int)
    ys = np.linspace(r + 8, max(r + 9, h - r - 8), max(2, grid_y), dtype=int)

    candidates: list[tuple[float, int, int]] = []
    all_sky_boxes: list[tuple[float, int, int]] = []
    all_boxes: list[tuple[float, int, int]] = []
    for cy in ys:
        for cx in xs:
            y0, y1 = max(0, cy - r), min(h, cy + r + 1)
            x0, x1 = max(0, cx - r), min(w, cx + r + 1)
            patch = lum[y0:y1, x0:x1]
            p_med = float(np.median(patch))
            all_boxes.append((p_med, int(cx), int(cy)))
            if sm is not None and float(np.mean(sm[y0:y1, x0:x1])) < 0.85:
                continue
            all_sky_boxes.append((p_med, int(cx), int(cy)))
            if p_med <= limit:
                candidates.append((p_med, int(cx), int(cy)))

    if len(candidates) < 6:
        pool = all_sky_boxes if len(all_sky_boxes) >= 3 else all_boxes
        pool.sort(key=lambda item: item[0])
        candidates = pool[: max(6, len(pool) // 2)]

    return [{"x": cx, "y": cy, "radius": int(r)} for _, cx, cy in candidates]


def _apply_bg_correction(
    data: np.ndarray,
    model: np.ndarray,
    correction: str,
    valid_mask: np.ndarray | None = None,
) -> np.ndarray:
    use_vm = valid_mask is not None and int(np.sum(valid_mask)) >= 16
    if correction == "divide":
        out = np.empty_like(data, dtype=np.float32)
        if data.ndim == 2:
            med = float(np.median(model[valid_mask] if use_vm else model))
            out = (data / np.maximum(model, 1e-5)) * med
        else:
            for c in range(3):
                med = float(np.median(model[..., c][valid_mask] if use_vm else model[..., c]))
                out[..., c] = (data[..., c] / np.maximum(model[..., c], 1e-5)) * med
        return np.clip(out, 0.0, 1.0).astype(np.float32)

    # Subtract model while preserving original median pedestal per channel
    out = np.empty_like(data, dtype=np.float32)
    if data.ndim == 2:
        med = float(np.median(model[valid_mask] if use_vm else model))
        out = data - model + med
    else:
        for c in range(3):
            med = float(np.median(model[..., c][valid_mask] if use_vm else model[..., c]))
            out[..., c] = data[..., c] - model[..., c] + med
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def abe(
    data: np.ndarray,
    degree: int = 2,
    box_radius: int = 12,
    tolerance: float = 1.5,
    correction: str = "subtract",
    *,
    sky_mask: np.ndarray | None = None,
    protect_ground: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """Automatic Background Extraction via auto-sampling and 2D polynomial fit."""
    h, w = data.shape[:2]
    deg = max(1, min(4, int(degree)))
    sm = _resolve_sky_mask(data, sky_mask, protect_ground)
    samples = auto_background_samples(
        data, grid_x=9, grid_y=7, box_radius=box_radius, tolerance=tolerance, sky_mask=sm
    )
    pts, vals = _sample_box_values(data, samples, box_radius)

    if data.ndim == 2:
        model = _fit_poly_surface(pts, vals[:, 0], w, h, deg)
    else:
        model = np.empty_like(data, dtype=np.float32)
        for c in range(3):
            model[..., c] = _fit_poly_surface(pts, vals[:, c], w, h, deg)
    valid_sky = (sm > 0.75) if sm is not None else None
    corrected = _apply_bg_correction(data, model, correction, valid_mask=valid_sky)
    if sm is not None:
        w_blend = sm[..., None] if data.ndim == 3 else sm
        corrected = np.clip(data.astype(np.float32, copy=False) * (1.0 - w_blend) + corrected * w_blend, 0.0, 1.0).astype(np.float32)
    return corrected, np.clip(model, 0.0, 1.0)


def dbe(
    data: np.ndarray,
    samples: list[dict[str, Any]],
    sample_radius: int = 12,
    smoothing: float = 0.5,
    method: str = "tps",
    poly_degree: int = 2,
    correction: str = "subtract",
    *,
    valid_mask: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Dynamic Background Extraction using user/auto samples and Thin Plate Spline or polynomial fit."""
    h, w = data.shape[:2]
    if len(samples) < 3:
        raise ValueError("DBE 至少需要 3 个背景采样点")
    pts, vals = _sample_box_values(data, samples, sample_radius)

    def build_channel_surface(col: np.ndarray) -> np.ndarray:
        if method == "poly" or len(pts) < 4:
            return _fit_poly_surface(pts, col, w, h, max(1, min(4, int(poly_degree))))
        # Normalize coordinates to [0, 1] for numerically well-conditioned TPS RBF
        pts_norm = np.column_stack([pts[:, 0] / max(w - 1, 1), pts[:, 1] / max(h - 1, 1)])
        rbf = RBFInterpolator(
            pts_norm,
            col,
            kernel="thin_plate_spline",
            smoothing=max(0.0, float(smoothing)) * 0.02 * len(pts),
        )
        step = max(2, min(h, w) // 160)
        gh = max(4, h // step)
        gw = max(4, w // step)
        gy = np.linspace(0.0, 1.0, gh)
        gx = np.linspace(0.0, 1.0, gw)
        gxx, gyy = np.meshgrid(gx, gy)
        grid_pts = np.column_stack([gxx.ravel(), gyy.ravel()])
        coarse = rbf(grid_pts).reshape((gh, gw)).astype(np.float32)
        return cv2.resize(coarse, (w, h), interpolation=cv2.INTER_CUBIC)

    if data.ndim == 2:
        model = build_channel_surface(vals[:, 0])
    else:
        model = np.empty_like(data, dtype=np.float32)
        for c in range(3):
            model[..., c] = build_channel_surface(vals[:, c])

    return _apply_bg_correction(data, model, correction, valid_mask=valid_mask), np.clip(model, 0.0, 1.0)


def gradient_correction(
    data: np.ndarray,
    scale: float = 4.0,
    smoothness: float = 0.6,
    structure_protection: float = 0.8,
    correction: str = "subtract",
    *,
    sky_mask: np.ndarray | None = None,
    protect_ground: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """Modern structure-aware automatic GradientCorrection (PixInsight 1.8.9-2+/1.9.x style)."""
    from backend.engine.denoise_sharpen import atrous_b3_decompose

    h, w = data.shape[:2]
    lum = (
        data.astype(np.float32, copy=False)
        if data.ndim == 2
        else (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]).astype(np.float32)
    )
    sm = _resolve_sky_mask(data, sky_mask, protect_ground)
    sky_eval = (sm > 0.75) if sm is not None and int(np.sum(sm > 0.75)) >= 32 else None

    # Use multiscale wavelet structure map to avoid placing samples on stars or bright nebula cores
    details, residual = atrous_b3_decompose(lum, n_layers=5)
    struct_energy = np.maximum(details[0], 0.0) + np.maximum(details[1], 0.0) + np.maximum(details[2], 0.0)
    se_ref = struct_energy[sky_eval] if sky_eval is not None else struct_energy
    s_med = float(np.median(se_ref))
    s_mad = max(float(np.median(np.abs(se_ref - s_med))) * 1.4826, 1e-6)
    prot = float(np.clip(structure_protection, 0.1, 1.5))
    struct_mask = struct_energy > (s_med + (3.2 - 1.5 * min(prot, 1.2)) * s_mad)

    # Also mask high-residual diffuse cores above background
    res_ref = residual[sky_eval] if sky_eval is not None else residual
    res_med = float(np.median(res_ref))
    res_mad = max(float(np.median(np.abs(res_ref - res_med))) * 1.4826, 1e-5)
    struct_mask |= residual > (res_med + (2.5 - 1.0 * min(prot, 1.2)) * res_mad)

    dil_r = max(3, int(round(8 * prot)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * dil_r + 1, 2 * dil_r + 1))
    struct_mask = cv2.dilate(struct_mask.astype(np.uint8), kernel) > 0
    if sm is not None:
        struct_mask |= (sm < 0.85)

    box_r = max(6, min(20, min(h, w) // 24))
    xs = np.linspace(box_r + 6, max(box_r + 7, w - box_r - 6), 12, dtype=int)
    ys = np.linspace(box_r + 6, max(box_r + 7, h - box_r - 6), 9, dtype=int)

    samples: list[dict[str, Any]] = []
    fallback_sky: list[tuple[float, int, int]] = []
    fallback_all: list[tuple[float, int, int]] = []
    for cy in ys:
        for cx in xs:
            x0, x1 = max(0, cx - box_r), min(w, cx + box_r + 1)
            y0, y1 = max(0, cy - box_r), min(h, cy + box_r + 1)
            patch_mask = struct_mask[y0:y1, x0:x1]
            patch_lum = lum[y0:y1, x0:x1]
            frac_struct = float(np.mean(patch_mask))
            in_sky = (sm is None) or (float(np.mean(sm[y0:y1, x0:x1])) >= 0.85)
            item = (float(np.median(patch_lum)), int(cx), int(cy))
            fallback_all.append(item)
            if in_sky:
                fallback_sky.append(item)
                if frac_struct < 0.35:
                    samples.append({"x": int(cx), "y": int(cy), "radius": box_r})

    if len(samples) < 8:
        pool = fallback_sky if len(fallback_sky) >= 6 else fallback_all
        pool.sort(key=lambda item: item[0])
        samples = [{"x": cx, "y": cy, "radius": box_r} for _, cx, cy in pool[:18]]

    eff_smooth = max(0.05, float(smoothness)) * max(0.5, float(scale) / 3.0)
    corrected, model = dbe(
        data,
        samples=samples,
        sample_radius=box_r,
        smoothing=eff_smooth,
        method="tps",
        correction=correction,
        valid_mask=sky_eval,
    )
    if sm is not None:
        w_blend = sm[..., None] if data.ndim == 3 else sm
        corrected = np.clip(data.astype(np.float32, copy=False) * (1.0 - w_blend) + corrected * w_blend, 0.0, 1.0).astype(np.float32)
    return corrected, model
