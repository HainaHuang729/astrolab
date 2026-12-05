"""Mask generation utilities: Luminance, StarMask, Range, Color, GAME, LinearGradient, Radial, and Sky-Ground masks."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from backend.engine.denoise_sharpen import atrous_b3_decompose


def create_luminance_mask(data: np.ndarray) -> np.ndarray:
    """Extract normalized Rec.709 luminance mask (H, W) in [0, 1]."""
    if data.ndim == 2:
        return np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    lum = 0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]
    return np.clip(lum.astype(np.float32), 0.0, 1.0)


def create_star_mask(
    data: np.ndarray,
    threshold_sigma: float = 4.0,
    layers: int = 4,
    dilate_radius: int = 2,
    blur_sigma: float = 2.0,
) -> np.ndarray:
    """Build a feathered star mask via multiscale a trous wavelets."""
    lum = create_luminance_mask(data)
    details, _ = atrous_b3_decompose(lum, n_layers=max(2, min(6, int(layers))))
    star_energy = np.zeros_like(lum, dtype=np.float32)
    for plane in details[: min(4, len(details))]:
        star_energy += np.maximum(plane, 0.0)

    med = float(np.median(star_energy))
    mad = float(np.median(np.abs(star_energy - med))) * 1.4826
    thresh = med + float(threshold_sigma) * max(mad, 1e-6)

    mask = np.clip((star_energy - thresh) / max(np.percentile(star_energy, 99.5) - thresh, 1e-4), 0.0, 1.0)
    mask = np.power(mask, 0.65).astype(np.float32)

    if dilate_radius > 0:
        k = 2 * int(dilate_radius) + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        mask = cv2.dilate(mask, kernel)

    if blur_sigma > 0:
        mask = cv2.GaussianBlur(mask, (0, 0), sigmaX=float(blur_sigma), sigmaY=float(blur_sigma))

    max_val = float(np.max(mask))
    if max_val > 1e-6:
        mask = mask / max_val
    return np.clip(mask, 0.0, 1.0).astype(np.float32)


def create_range_mask(
    data: np.ndarray,
    low: float = 0.2,
    high: float = 1.0,
    fuzziness: float = 0.1,
    smoothness: float = 2.0,
    invert: bool = False,
) -> np.ndarray:
    """Create a smooth tonal range selection mask on luminance."""
    lum = create_luminance_mask(data)
    lo = float(low)
    hi = max(lo + 1e-4, float(high))
    fuzz = max(1e-4, float(fuzziness))

    low_ramp = np.clip((lum - (lo - fuzz)) / fuzz, 0.0, 1.0)
    if hi >= 0.9999:
        high_ramp = np.ones_like(lum, dtype=np.float32)
    else:
        high_ramp = np.clip(((hi + fuzz) - lum) / fuzz, 0.0, 1.0)

    mask = (low_ramp * high_ramp).astype(np.float32)
    if smoothness > 0:
        mask = cv2.GaussianBlur(mask, (0, 0), sigmaX=float(smoothness), sigmaY=float(smoothness))
    if invert:
        mask = 1.0 - mask
    return np.clip(mask, 0.0, 1.0).astype(np.float32)


def create_ha_emission_mask(
    data: np.ndarray,
    dust_reject: float = 0.90,
    threshold: float = 0.015,
    pre_sigma: float = 4.0,
    diffuse_sigma: float = 10.0,
    lum_floor: float = 0.10,
) -> np.ndarray:
    """Create a diffuse H-alpha emission mask that rejects warm golden Milky Way dust."""
    if data.ndim == 2:
        return create_luminance_mask(data)

    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    if pre_sigma > 0:
        work = cv2.GaussianBlur(work, (0, 0), sigmaX=float(pre_sigma), sigmaY=float(pre_sigma))

    r, g, b = work[..., 0], work[..., 1], work[..., 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    rg_diff = r - g
    gb_diff = np.maximum(0.0, g - b)
    ha_exc = np.maximum(0.0, rg_diff - float(dust_reject) * gb_diff - float(threshold))
    rb_ok = np.clip((r - b - 0.005) / 0.035, 0.0, 1.0)
    lum_ok = np.clip((lum - float(lum_floor)) / 0.14, 0.0, 1.0)
    ha_raw = (np.clip(ha_exc / 0.050, 0.0, 1.0) * rb_ok * lum_ok).astype(np.float32)

    if diffuse_sigma > 0:
        ha_raw = cv2.GaussianBlur(ha_raw, (0, 0), sigmaX=float(diffuse_sigma), sigmaY=float(diffuse_sigma))
    return np.clip(ha_raw * 1.15, 0.0, 1.0).astype(np.float32)


def create_color_mask(
    data: np.ndarray,
    hue_preset: str = "red_ha",
    hue_center: float = 0.0,
    hue_width: float = 35.0,
    min_sat: float = 0.12,
    blur_sigma: float = 2.0,
) -> np.ndarray:
    """Create a selective ColorMask by hue band & saturation threshold."""
    if data.ndim == 2:
        return create_luminance_mask(data)
    if hue_preset == "red_ha_diffuse":
        return create_ha_emission_mask(
            data,
            pre_sigma=max(1.5, float(blur_sigma) * 1.5),
            diffuse_sigma=max(2.0, float(blur_sigma) * 4.0),
        )

    presets = {
        "red_ha": (0.0, 35.0),
        "yellow_gold": (45.0, 30.0),
        "gold_sii": (35.0, 30.0),
        "green": (120.0, 35.0),
        "cyan_oiii": (185.0, 35.0),
        "blue": (230.0, 35.0),
        "magenta": (305.0, 35.0),
    }
    if hue_preset in presets:
        center, width = presets[hue_preset]
    else:
        center, width = float(hue_center) % 360.0, max(5.0, float(hue_width))

    hsv = cv2.cvtColor(np.clip(data.astype(np.float32, copy=False), 0.0, 1.0), cv2.COLOR_RGB2HSV)
    hue = hsv[..., 0]
    sat = hsv[..., 1]

    d = np.abs(hue - center)
    d = np.minimum(d, 360.0 - d)
    w_hue = np.exp(-0.5 * (d / width) ** 2).astype(np.float32)

    s_min = float(np.clip(min_sat, 0.0, 0.9))
    w_sat = np.clip((sat - s_min) / max(1.0 - s_min, 1e-4) * 2.5, 0.0, 1.0).astype(np.float32)
    mask = (w_hue * w_sat).astype(np.float32)

    if blur_sigma > 0:
        mask = cv2.GaussianBlur(mask, (0, 0), sigmaX=float(blur_sigma), sigmaY=float(blur_sigma))
    max_v = float(np.max(mask))
    if max_v > 1e-6:
        mask = mask / max_v
    return np.clip(mask, 0.0, 1.0).astype(np.float32)


def create_game_mask(
    shape: tuple[int, int],
    ellipses: list[dict[str, float]],
    mode: str = "gradient",
    invert: bool = False,
    data: np.ndarray | None = None,
) -> np.ndarray:
    """GAME-style multi-ellipse geometric gradient/binary/brightness mask generator."""
    h, w = int(shape[0]), int(shape[1])
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    mask = np.zeros((h, w), dtype=np.float32)
    m_mode = mode.lower()

    for ell in ellipses:
        cx_v = float(ell.get("cx", 0.5))
        cy_v = float(ell.get("cy", 0.5))
        rx_v = float(ell.get("rx", 0.25))
        ry_v = float(ell.get("ry", 0.25))
        if 0.0 <= cx_v <= 1.0 and 0.0 <= cy_v <= 1.0 and rx_v <= 1.0 and ry_v <= 1.0:
            cx, cy = cx_v * w, cy_v * h
            rx, ry = max(1.0, rx_v * w), max(1.0, ry_v * h)
        else:
            cx, cy = cx_v, cy_v
            rx, ry = max(1.0, rx_v), max(1.0, ry_v)

        th = np.radians(float(ell.get("angle_deg", 0.0)))
        ct, st = float(np.cos(th)), float(np.sin(th))
        dx = xx - cx
        dy = yy - cy
        xr = dx * ct + dy * st
        yr = -dx * st + dy * ct
        r = np.sqrt((xr / rx) ** 2 + (yr / ry) ** 2)

        if m_mode == "binary":
            fw = max(0.05, float(ell.get("feather", 0.35)))
            t = np.clip((1.0 + fw - r) / (2.0 * fw), 0.0, 1.0)
            m = t * t * (3.0 - 2.0 * t)
        else:
            m = np.where(r <= 1.5, np.exp(-2.0 * r * r), 0.0).astype(np.float32)
            edge = np.clip((1.5 - r) / 0.25, 0.0, 1.0)
            m = m * edge

        mask = np.maximum(mask, m.astype(np.float32))

    if m_mode == "brightness" and data is not None and data.shape[:2] == (h, w):
        lum = create_luminance_mask(data)
        hi = max(float(np.percentile(lum, 99.0)), 1e-4)
        mask = mask * np.clip(lum / hi, 0.0, 1.0)

    if invert:
        mask = 1.0 - mask
    return np.clip(mask, 0.0, 1.0).astype(np.float32)


def create_linear_gradient_mask(
    shape: tuple[int, int],
    x1: float = 0.5,
    y1: float = 0.15,
    x2: float = 0.5,
    y2: float = 0.65,
    feather: float = 1.0,
    invert: bool = False,
) -> np.ndarray:
    """Create a parametric 2D linear gradient local mask with exact 1.0 / 0.0 clamped zones.

    Pixels before the transition start have exact value 1.0, pixels past the transition end
    have exact value 0.0 (guaranteeing strictly zero pixel delta outside the active mask),
    and C1 smoothstep interpolation in between.
    """
    h, w = int(shape[0]), int(shape[1])
    # Accept normalized [0,1] or pixel coordinates
    if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 2.0:
        px1, py1 = float(x1) * max(w - 1, 1), float(y1) * max(h - 1, 1)
        px2, py2 = float(x2) * max(w - 1, 1), float(y2) * max(h - 1, 1)
    else:
        px1, py1, px2, py2 = float(x1), float(y1), float(x2), float(y2)

    vx = px2 - px1
    vy = py2 - py1
    denom = vx * vx + vy * vy
    if denom < 1e-6:
        vy = max(1.0, h * 0.25)
        denom = vy * vy

    yy = np.arange(h, dtype=np.float32)[:, None]
    xx = np.arange(w, dtype=np.float32)[None, :]
    t = ((xx - px1) * vx + (yy - py1) * vy) / float(denom)

    # feather in (0, 1]: controls width of smooth transition centered at t = 0.5
    fw = float(np.clip(feather, 0.02, 1.0))
    t_lo = 0.5 * (1.0 - fw)
    t_hi = 0.5 * (1.0 + fw)
    u = np.clip((t - t_lo) / max(t_hi - t_lo, 1e-5), 0.0, 1.0)
    smooth = u * u * (3.0 - 2.0 * u)
    mask = np.where(t <= t_lo, 1.0, np.where(t >= t_hi, 0.0, 1.0 - smooth)).astype(np.float32)

    if invert:
        mask = np.where(mask >= 1.0, 0.0, np.where(mask <= 0.0, 1.0, 1.0 - mask)).astype(np.float32)
    return mask


def create_radial_mask(
    shape: tuple[int, int],
    cx: float = 0.5,
    cy: float = 0.5,
    rx: float = 0.30,
    ry: float = 0.25,
    angle_deg: float = 0.0,
    feather: float = 0.35,
    invert: bool = False,
) -> np.ndarray:
    """Create a parametric elliptical/radial local mask with exact 0.0 outside the outer feather ring."""
    h, w = int(shape[0]), int(shape[1])
    if max(abs(cx), abs(cy), abs(rx), abs(ry)) <= 2.0:
        pcx, pcy = float(cx) * max(w - 1, 1), float(cy) * max(h - 1, 1)
        prx, pry = max(2.0, float(rx) * w), max(2.0, float(ry) * h)
    else:
        pcx, pcy = float(cx), float(cy)
        prx, pry = max(2.0, float(rx)), max(2.0, float(ry))

    th = np.radians(float(angle_deg))
    ct, st = float(np.cos(th)), float(np.sin(th))
    yy = (np.arange(h, dtype=np.float32) - pcy)[:, None]
    xx = (np.arange(w, dtype=np.float32) - pcx)[None, :]
    xr = xx * ct + yy * st
    yr = -xx * st + yy * ct
    r = np.sqrt((xr / prx) ** 2 + (yr / pry) ** 2)

    fw = float(np.clip(feather, 0.02, 0.98))
    r_in = max(0.0, 1.0 - fw)
    r_out = 1.0 + 0.35 * fw
    u = np.clip((r - r_in) / max(r_out - r_in, 1e-5), 0.0, 1.0)
    smooth = u * u * (3.0 - 2.0 * u)
    mask = np.where(r <= r_in, 1.0, np.where(r >= r_out, 0.0, 1.0 - smooth)).astype(np.float32)

    if invert:
        mask = np.where(mask >= 1.0, 0.0, np.where(mask <= 0.0, 1.0, 1.0 - mask)).astype(np.float32)
    return mask


def _linear_to_srgb(arr: np.ndarray) -> np.ndarray:
    """Convert normalized linear data in [0, 1] to perceptual sRGB luminance."""
    x = np.clip(arr.astype(np.float32, copy=False), 0.0, 1.0)
    return np.where(
        x <= 0.0031308,
        12.92 * x,
        1.055 * np.power(np.maximum(x, 1e-8), 1.0 / 2.4) - 0.055,
    ).astype(np.float32)


def _estimate_coarse_horizon(data: np.ndarray, horizon_bias: float = 0.0) -> np.ndarray:
    """Estimate a smooth 1D horizon curve y_h(x) (W,) across columns."""
    h, w = data.shape[:2]
    scale = min(1.0, 512.0 / float(max(h, w, 1)))
    sw = max(32, int(round(w * scale)))
    sh = max(32, int(round(h * scale)))

    lum_full = create_luminance_mask(data)
    lum = cv2.resize(lum_full, (sw, sh), interpolation=cv2.INTER_AREA) if scale < 0.999 else lum_full.copy()

    # Suppress point-like bright stars with a small median filter so stars don't masquerade as ground edges
    k_med = 5 if min(sh, sw) >= 64 else 3
    lum_nostar = cv2.medianBlur(lum, k_med)
    lum_smooth = cv2.GaussianBlur(lum_nostar, (0, 0), sigmaX=1.8)

    # Sample top 12% as sky reference distribution and bottom 15% as ground reference distribution
    top_h = max(4, int(round(sh * 0.12)))
    bot_h = max(4, int(round(sh * 0.15)))
    sky_med = float(np.median(lum_smooth[:top_h, :]))
    sky_mad = max(float(np.median(np.abs(lum_smooth[:top_h, :] - sky_med))) * 1.4826, 0.008)
    gnd_med = float(np.median(lum_smooth[sh - bot_h :, :]))

    # Vertical transition score per (y, x): strongest horizon edge + sky/ground regime shift
    gy = cv2.Sobel(lum_smooth, cv2.CV_32F, 0, 1, ksize=3)
    gx = cv2.Sobel(lum_smooth, cv2.CV_32F, 1, 0, ksize=3)
    grad_mag = np.hypot(gx, gy)
    grad_norm = grad_mag / max(float(np.percentile(grad_mag, 99.0)), 1e-5)

    # Cumulative sky-vs-ground contrast score at candidate horizon row y
    sky_likeness = np.exp(-0.5 * ((lum_smooth - sky_med) / max(sky_mad * 2.8, abs(sky_med - gnd_med) * 0.45, 0.02)) ** 2)
    csum = np.cumsum(sky_likeness, axis=0)
    rows = np.arange(1, sh + 1, dtype=np.float32)[:, None]
    above_mean = csum / rows
    below_sum = csum[-1:, :] - csum
    below_rows = np.maximum(sh - rows, 1.0)
    below_mean = below_sum / below_rows
    regime_jump = np.maximum(above_mean - below_mean, 0.0)

    # Spatial prior keeps horizon within plausible [8% .. 92%] vertical band (shifted by horizon_bias)
    y_norm = np.linspace(0.0, 1.0, sh, dtype=np.float32)[:, None]
    center_prior = float(np.clip(0.55 + float(horizon_bias) * 0.35, 0.10, 0.90))
    spatial_w = np.exp(-0.5 * ((y_norm - center_prior) / 0.32) ** 2)

    score = 0.55 * regime_jump + 0.45 * np.clip(grad_norm, 0.0, 1.5) * spatial_w
    # Mask out extreme top/bottom 4% border artifacts
    margin_r = max(2, int(round(sh * 0.04)))
    score[:margin_r, :] = -1.0
    score[sh - margin_r :, :] = -1.0

    raw_hy = np.argmax(score, axis=0).astype(np.float32)
    if abs(horizon_bias) > 1e-4:
        raw_hy = np.clip(raw_hy + float(horizon_bias) * sh * 0.25, margin_r, sh - margin_r - 1)

    # Smooth horizon profile across columns (median reject spikes + Gaussian low-pass)
    from scipy.ndimage import median_filter

    k_h = max(3, (sw // 16) | 1)
    hy_med = median_filter(raw_hy, size=min(k_h, 31), mode="nearest").astype(np.float32)
    hy_smooth = cv2.GaussianBlur(hy_med.reshape(1, -1), (0, 0), sigmaX=max(2.0, sw * 0.03)).ravel()

    # Upsample 1D horizon curve to full image width W
    x_full = np.linspace(0.0, sw - 1.0, w, dtype=np.float32)
    x_sub = np.arange(sw, dtype=np.float32)
    horizon_full = np.interp(x_full, x_sub, hy_smooth) * (float(h) / float(sh))
    return np.clip(horizon_full.astype(np.float32), 0.0, float(max(h - 1, 0)))


def create_treeline_alpha_mask(
    data: np.ndarray,
    ridge_y: np.ndarray | None = None,
    horizon_bias: float = 0.0,
    low_frac: float = 0.025,
    high_frac: float = 0.50,
    feather_sigma: float = 0.8,
    assume_linear: bool | None = None,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Perceptual sRGB treeline alpha matting for serrated silhouettes and backlit canopy gaps.

    Computes local per-column sky/tree references in perceptual sRGB luminance so linear
    backlit canopy bleed cannot leak into the foreground mask as opaque grey.
    """
    h, w = data.shape[:2]
    lum_in = create_luminance_mask(data)
    if assume_linear is None:
        is_linear = bool(float(np.percentile(lum_in, 90)) < 0.16)
    else:
        is_linear = bool(assume_linear)

    lum = _linear_to_srgb(lum_in) if is_linear else np.clip(lum_in, 0.0, 1.0).astype(np.float32)

    if ridge_y is None:
        ridge = _estimate_coarse_horizon(data, horizon_bias=horizon_bias)
    else:
        r_arr = np.asarray(ridge_y, dtype=np.float32).ravel()
        if r_arr.size != w:
            r_arr = np.interp(
                np.linspace(0.0, max(r_arr.size - 1, 0), w, dtype=np.float32),
                np.arange(r_arr.size, dtype=np.float32),
                r_arr,
            ).astype(np.float32)
        ridge = np.clip(r_arr, 0.0, float(max(h - 1, 0)))

    sw = min(w, 256)
    lum_sub = cv2.resize(lum, (sw, h), interpolation=cv2.INTER_AREA) if sw < w else lum
    x_sub = np.linspace(0.0, max(w - 1, 0), sw, dtype=np.float32)
    ridge_sub = np.interp(x_sub, np.arange(w, dtype=np.float32), ridge)

    sky_lo = max(4, int(round(0.03 * h)))
    sky_hi = max(sky_lo + 6, int(round(0.14 * h)))
    tree_lo = max(3, int(round(0.015 * h)))
    tree_hi = max(tree_lo + 6, int(round(0.12 * h)))

    fallback_sky = float(np.percentile(lum[: max(4, h // 4), :], 45))
    fallback_tree = float(np.percentile(lum[max(0, (3 * h) // 4) :, :], 35))
    sky_ref_sub = np.empty(sw, dtype=np.float32)
    tree_ref_sub = np.empty(sw, dtype=np.float32)

    for c in range(sw):
        rc = float(ridge_sub[c])
        sy0 = max(0, int(round(rc - sky_hi)))
        sy1 = max(sy0 + 1, int(round(rc - sky_lo)))
        sky_band = lum_sub[sy0:sy1, c]
        sky_ref_sub[c] = float(np.percentile(sky_band, 45)) if sky_band.size >= 3 else fallback_sky

        ty0 = min(h - 1, int(round(rc + tree_lo)))
        ty1 = min(h, max(ty0 + 1, int(round(rc + tree_hi))))
        tree_band = lum_sub[ty0:ty1, c]
        tree_ref_sub[c] = float(np.percentile(tree_band, 35)) if tree_band.size >= 3 else fallback_tree

    sig_col = max(2.0, sw * 0.04)
    sky_ref_sub = cv2.GaussianBlur(sky_ref_sub.reshape(1, -1), (0, 0), sigmaX=sig_col).ravel()
    tree_ref_sub = cv2.GaussianBlur(tree_ref_sub.reshape(1, -1), (0, 0), sigmaX=sig_col).ravel()

    x_full = np.arange(w, dtype=np.float32)
    sky_ref = np.interp(x_full, x_sub, sky_ref_sub).astype(np.float32)
    tree_ref = np.interp(x_full, x_sub, tree_ref_sub).astype(np.float32)

    contrast = np.maximum(sky_ref - tree_ref, 0.04)
    lo = tree_ref + float(low_frac) * contrast
    hi = np.maximum(tree_ref + float(high_frac) * contrast, lo + 1e-3)

    u = np.clip((lum - lo[None, :]) / np.maximum(hi[None, :] - lo[None, :], 1e-4), 0.0, 1.0)
    alpha = (u * u * (3.0 - 2.0 * u)).astype(np.float32)

    yy_full = np.arange(h, dtype=np.float32)[:, None]
    dy = yy_full - ridge[None, :]
    m_up = max(12.0, 0.10 * h)
    m_dn = max(16.0, 0.14 * h)
    force_sky = np.clip((-dy - 0.55 * m_up) / max(0.45 * m_up, 1.0), 0.0, 1.0)
    force_gnd = np.clip((dy - 0.55 * m_dn) / max(0.45 * m_dn, 1.0), 0.0, 1.0)
    alpha = np.maximum(alpha, force_sky) * (1.0 - force_gnd)

    if float(feather_sigma) > 0.05:
        alpha = cv2.GaussianBlur(alpha.astype(np.float32), (0, 0), sigmaX=float(feather_sigma))
    alpha = np.clip(alpha, 0.0, 1.0).astype(np.float32)

    info = {
        "horizon_y_median_px": round(float(np.median(ridge)), 1),
        "horizon_y_norm": round(float(np.median(ridge)) / max(float(h), 1.0), 4),
        "sky_fraction": round(float(np.mean(alpha > 0.5)), 4),
        "used_srgb_transfer": is_linear,
        "low_frac": round(float(low_frac), 4),
        "high_frac": round(float(high_frac), 4),
        "feather_sigma": round(float(feather_sigma), 2),
    }
    return alpha, ridge, info


def create_sky_ground_mask(
    data: np.ndarray,
    target: str = "sky",
    feather_px: float = 14.0,
    horizon_bias: float = 0.0,
    invert: bool = False,
    refine_treeline: bool = False,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Semantic Sky-Ground segmentation via multi-cue horizon profile detection & feathered signed distance.

    Combines vertical luminance jump, local high-frequency ground/star-suppressed texture gradient,
    and upper-sky reference similarity on a downsampled working grid, fits a smooth continuous
    horizon curve y_h(x), and generates an exact-clamped feathered mask where pixels beyond
    +/- feather_px are strictly 1.0 or 0.0.
    """
    h, _ = data.shape[:2]
    horizon_full = _estimate_coarse_horizon(data, horizon_bias=horizon_bias)
    fw = max(0.5, float(feather_px))

    if refine_treeline:
        f_sig = max(0.5, min(fw * 0.15, 2.5))
        sky_mask, _, t_info = create_treeline_alpha_mask(
            data,
            ridge_y=horizon_full,
            horizon_bias=horizon_bias,
            feather_sigma=f_sig,
        )
    else:
        yy_full = np.arange(h, dtype=np.float32)[:, None]
        signed_d = yy_full - horizon_full[None, :]  # negative = sky (above horizon), positive = ground
        u = np.clip((signed_d + fw) / (2.0 * fw), 0.0, 1.0)
        smooth = u * u * (3.0 - 2.0 * u)
        # sky_mask is exact 1.0 when signed_d <= -fw, exact 0.0 when signed_d >= +fw
        sky_mask = np.where(signed_d <= -fw, 1.0, np.where(signed_d >= fw, 0.0, 1.0 - smooth)).astype(np.float32)
        t_info = None

    want_ground = str(target).lower().strip() == "ground"
    eff_invert = want_ground ^ bool(invert)
    if eff_invert:
        out_mask = np.where(sky_mask >= 1.0, 0.0, np.where(sky_mask <= 0.0, 1.0, 1.0 - sky_mask)).astype(np.float32)
    else:
        out_mask = sky_mask

    info: dict[str, Any] = {
        "target": "ground" if want_ground else "sky",
        "horizon_y_median_px": round(float(np.median(horizon_full)), 1),
        "horizon_y_norm": round(float(np.median(horizon_full)) / max(float(h), 1.0), 4),
        "sky_fraction": round(float(np.mean(sky_mask > 0.5)), 4),
        "feather_px": round(fw, 2),
    }
    if t_info is not None:
        info["refine_treeline"] = True
        info["used_srgb_transfer"] = t_info["used_srgb_transfer"]
    return out_mask, info


def rasterize_mask_spec(
    spec: dict[str, Any],
    shape: tuple[int, int],
    data: np.ndarray | None = None,
) -> np.ndarray:
    """Deterministically rasterize a lightweight parametric/semantic mask descriptor to (H, W) float32."""
    kind = str(spec.get("type") or spec.get("mode") or "linear_gradient").lower().strip()
    invert = bool(spec.get("invert", False))

    if kind in ("linear", "linear_gradient", "gradient"):
        return create_linear_gradient_mask(
            shape,
            x1=float(spec.get("x1", 0.5)),
            y1=float(spec.get("y1", 0.15)),
            x2=float(spec.get("x2", 0.5)),
            y2=float(spec.get("y2", 0.65)),
            feather=float(spec.get("feather", 1.0)),
            invert=invert,
        )
    if kind in ("radial", "ellipse"):
        return create_radial_mask(
            shape,
            cx=float(spec.get("cx", 0.5)),
            cy=float(spec.get("cy", 0.5)),
            rx=float(spec.get("rx", 0.30)),
            ry=float(spec.get("ry", 0.25)),
            angle_deg=float(spec.get("angle_deg", 0.0)),
            feather=float(spec.get("feather", 0.35)),
            invert=invert,
        )
    if kind in ("sky_ground", "sky", "ground"):
        if data is None:
            # Fallback geometric split if base image array is unavailable
            h_norm = float(spec.get("horizon_y_norm", 0.55))
            fw_norm = max(0.01, float(spec.get("feather_px", 14.0)) / max(float(shape[0]), 1.0))
            return create_linear_gradient_mask(
                shape,
                x1=0.5,
                y1=max(0.0, h_norm - fw_norm),
                x2=0.5,
                y2=min(1.0, h_norm + fw_norm),
                feather=1.0,
                invert=(kind == "ground") ^ invert,
            )
        target = "ground" if kind == "ground" else str(spec.get("target", "sky"))
        m, _ = create_sky_ground_mask(
            data,
            target=target,
            feather_px=float(spec.get("feather_px", 14.0)),
            horizon_bias=float(spec.get("horizon_bias", 0.0)),
            invert=invert,
            refine_treeline=bool(spec.get("refine_treeline", False)),
        )
        return m
    raise ValueError(f"不支持的参数化遮罩类型: {kind}")
