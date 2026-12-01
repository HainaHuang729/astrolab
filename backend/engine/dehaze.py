"""Linear-space physical atmospheric dehazing, exposure/vignette recovery, and halo-free micro-contrast."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np


def _fast_guided_filter(
    guide: np.ndarray,
    src: np.ndarray,
    radius: int = 48,
    eps: float = 4e-4,
    max_work_dim: int = 1200,
) -> np.ndarray:
    """He & Sun (2015) Fast Guided Filter for edge-accurate, halo-free transmission refinement."""
    h, w = guide.shape
    scale = min(1.0, float(max_work_dim) / max(h, w, 1))
    sw = max(32, int(round(w * scale)))
    sh = max(32, int(round(h * scale)))

    if scale < 0.99:
        g_sub = cv2.resize(guide, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32)
        s_sub = cv2.resize(src, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32)
    else:
        g_sub = guide.astype(np.float32)
        s_sub = src.astype(np.float32)

    r_sub = max(3, int(round(radius * (sw / max(w, 1)))))
    k = 2 * r_sub + 1
    ksize = (k, k)

    mean_g = cv2.boxFilter(g_sub, cv2.CV_32F, ksize)
    mean_s = cv2.boxFilter(s_sub, cv2.CV_32F, ksize)
    corr_gs = cv2.boxFilter(g_sub * s_sub, cv2.CV_32F, ksize)
    corr_gg = cv2.boxFilter(g_sub * g_sub, cv2.CV_32F, ksize)

    var_g = np.maximum(corr_gg - mean_g * mean_g, 0.0)
    cov_gs = corr_gs - mean_g * mean_s

    a = cov_gs / (var_g + float(eps))
    b = mean_s - a * mean_g

    mean_a = cv2.boxFilter(a, cv2.CV_32F, ksize)
    mean_b = cv2.boxFilter(b, cv2.CV_32F, ksize)

    if scale < 0.99:
        mean_a = cv2.resize(mean_a, (w, h), interpolation=cv2.INTER_LINEAR)
        mean_b = cv2.resize(mean_b, (w, h), interpolation=cv2.INTER_LINEAR)

    return mean_a * guide.astype(np.float32) + mean_b


def linear_to_srgb_float(img: np.ndarray) -> np.ndarray:
    """Apply exact IEC 61966-2-1 linear-to-sRGB OETF."""
    x = np.clip(img.astype(np.float32), 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 0.0031308), 1.0 / 2.4) - 0.055)


def srgb_to_linear_float(img: np.ndarray) -> np.ndarray:
    """Invert IEC 61966-2-1 sRGB OETF back to linear light space."""
    x = np.clip(img.astype(np.float32), 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, np.power(np.maximum((x + 0.055) / 1.055, 0.0), 2.4))


def linear_to_srgb_u16(img: np.ndarray) -> np.ndarray:
    """Convert linear float32 [0,1] image to 16-bit sRGB uint16."""
    return np.round(np.clip(linear_to_srgb_float(img), 0.0, 1.0) * 65535.0).astype(np.uint16)


def linear_to_srgb_u8(img: np.ndarray) -> np.ndarray:
    """Convert linear float32 [0,1] image to 8-bit sRGB uint8."""
    return np.round(np.clip(linear_to_srgb_float(img), 0.0, 1.0) * 255.0).astype(np.uint8)


def linear_physical_dehaze(
    data: np.ndarray,
    strength: float = 0.82,
    min_transmission: float = 0.15,
    auto_exposure: bool = True,
    exposure_ev: float = 0.0,
    vignette_strength: float = 0.35,
    shadow_lift: float = 0.28,
    detail_boost: float = 0.30,
    halo_suppress: float = 0.80,
    preserve_sky_tone: bool = True,
    auto_wb: bool = False,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Physical Mie-scattering inversion & detail recovery in linear float32 space.

    Performs optional WB & exposure normalization, radial vignette compensation,
    halo-suppressed Dark Channel Prior + Fast Guided Filter scattering inversion
    I(x) = J(x)*t(x) + A*(1 - t(x)), linear arcsinh shadow lift, and luminance-only
    micro-contrast enhancement.
    """
    was_2d = data.ndim == 2
    img = np.clip(data.astype(np.float32), 0.0, 1.0)
    if was_2d:
        img = np.repeat(img[..., None], 3, axis=2)
    h, w, _ = img.shape

    strength = float(np.clip(strength, 0.0, 0.98))
    t_min = float(np.clip(min_transmission, 0.05, 0.60))
    vig_k = float(np.clip(vignette_strength, 0.0, 1.5))
    sh_lift = float(np.clip(shadow_lift, 0.0, 1.0))
    det_boost = float(np.clip(detail_boost, 0.0, 1.0))
    halo_s = float(np.clip(halo_suppress, 0.0, 1.0))

    from backend.engine.jobs import check_cancel, report_job_progress

    report_job_progress(0.15, "曝光与暗角归一化", f"{w}x{h}")
    stride = max(1, max(h, w) // 800)

    # 1. Optional Auto White Balance (useful for un-balanced linear RAW frames)
    wb_gains = [1.0, 1.0, 1.0]
    if auto_wb:
        sub = img[::stride, ::stride]
        q_rgb = np.quantile(sub.reshape(-1, 3), 0.90, axis=0)
        g_ref = float(q_rgb[1])
        if g_ref > 1e-5:
            gains = np.clip(g_ref / np.maximum(q_rgb, 1e-5), 0.4, 3.0).astype(np.float32)
            img = np.clip(img * gains[None, None, :], 0.0, 1.0)
            wb_gains = [round(float(x), 3) for x in gains]

    # 2. Exposure normalization + manual EV compensation (with smooth highlight shoulder)
    total_gain = float(2.0 ** float(exposure_ev))
    if auto_exposure:
        p995 = float(np.quantile(img[::stride, ::stride], 0.995))
        if 1e-5 < p995 < 0.65:
            total_gain *= min(8.0, 0.72 / p995)

    gain_ev = float(np.log2(max(total_gain, 1e-4)))
    if abs(total_gain - 1.0) > 1e-3:
        img = img * total_gain
        # Soft shoulder roll-off above 0.90 to avoid brittle highlight clipping
        over = np.maximum(img - 0.90, 0.0)
        img = np.where(img > 0.90, 0.90 + 0.10 * (over / (over + 0.10)), img)
        img = np.clip(img, 0.0, 1.0)

    # 3. Radial Vignette Compensation (top-center vs top-corners sky comparison)
    vignette_ratio = 1.0
    if vig_k > 0.0 and h >= 32 and w >= 32:
        band_y0, band_y1 = int(h * 0.03), max(int(h * 0.14), int(h * 0.03) + 8)
        c_x0, c_x1 = int(w * 0.42), int(w * 0.58)
        top_center = float(np.median(img[band_y0:band_y1, c_x0:c_x1]))
        left_corner = float(np.median(img[band_y0:band_y1, int(w * 0.02):max(int(w * 0.12), int(w * 0.02) + 8)]))
        right_corner = float(np.median(img[band_y0:band_y1, min(int(w * 0.88), w - 8):int(w * 0.98)]))
        corner_med = 0.5 * (left_corner + right_corner)
        if corner_med > 1e-4:
            vignette_ratio = float(np.clip(top_center / corner_med, 1.0, 1.65))
        if vignette_ratio > 1.02:
            ny = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
            nx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
            r2 = (nx * nx + ny * ny) * 0.5
            vig_gain = 1.0 + (vignette_ratio - 1.0) * vig_k * np.clip(r2, 0.0, 1.5)
            img = np.clip(img * vig_gain[..., None], 0.0, 1.0)

    lum_pre = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]
    std_pre = float(np.std(lum_pre[::stride, ::stride]))

    report_job_progress(0.45, "暗通道大气散射与导向滤波反演", "DCP + GuidedFilter")
    # 4. Zero-Halo Depth-Scale Atmospheric Scattering Inversion (DCP + Morph Cleanup + Fast Guided Filter)
    airlight = np.median(img[::stride, ::stride].reshape(-1, 3), axis=0)
    t_map: np.ndarray | None = None
    t_min_obs = 1.0
    t_med_obs = 1.0
    if strength > 1e-4:
        s_small = min(1.0, 900.0 / max(h, w, 1))
        sw = max(32, int(round(w * s_small)))
        sh = max(32, int(round(h * s_small)))
        small = cv2.resize(img, (sw, sh), interpolation=cv2.INTER_AREA) if s_small < 0.99 else img

        dark_small_px = np.min(small, axis=2)
        p_air = max(5, int(round(min(sh, sw) * 0.012)) | 1)
        k_air = cv2.getStructuringElement(cv2.MORPH_RECT, (p_air, p_air))
        dark_air = cv2.erode(dark_small_px, k_air)

        n_top = min(dark_air.size, max(32, int(dark_air.size * 0.0015)))
        flat_idx = np.argpartition(dark_air.ravel(), -n_top)[-n_top:]
        air_est = np.median(small.reshape(-1, 3)[flat_idx], axis=0).astype(np.float32)
        if preserve_sky_tone:
            air_l = float(np.mean(air_est))
            air_est = 0.85 * air_est + 0.15 * np.array([air_l, air_l, air_l], dtype=np.float32)
        airlight = np.clip(air_est, 0.05, 0.99)

        # Depth-scale dark channel: open+close removes isolated small bright/dark targets (aircraft, boats)
        # so small objects inherit the surrounding ocean/sky transmission with zero silhouette halo.
        normed_s = small / np.maximum(airlight[None, None, :], 1e-4)
        dark_s = np.min(normed_s, axis=2).astype(np.float32)
        k_px = max(7, int(round(min(sh, sw) * 0.022)) | 1)
        k_morph = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_px, k_px))
        dark_clean = cv2.morphologyEx(dark_s, cv2.MORPH_OPEN, k_morph)
        dark_clean = cv2.morphologyEx(dark_clean, cv2.MORPH_CLOSE, k_morph)
        dark_blur = cv2.GaussianBlur(dark_clean, (0, 0), sigmaX=max(2.0, k_px * 0.45))
        w_smooth = 0.35 + 0.50 * halo_s
        dark_depth = (1.0 - w_smooth) * dark_s + w_smooth * dark_blur

        t_small = np.clip(1.0 - strength * dark_depth, t_min, 1.0).astype(np.float32)
        t_up = cv2.resize(t_small, (w, h), interpolation=cv2.INTER_LINEAR) if s_small < 0.99 else t_small

        r_guide = int(round(max(24, min(h, w) * 0.014)))
        eps_guide = float(1.5e-3 + halo_s * 3.5e-3)
        t_refined = _fast_guided_filter(lum_pre, t_up, radius=r_guide, eps=eps_guide, max_work_dim=1000)

        t = np.clip(t_refined, t_min, 1.0).astype(np.float32)
        t_min_obs = float(np.min(t))
        t_med_obs = float(np.median(t[::stride, ::stride]))

        if preserve_sky_tone:
            sky_w = np.clip((lum_pre - 0.72) / 0.25, 0.0, 1.0)
            t = t * (1.0 - 0.25 * sky_w) + np.maximum(t, 0.45) * (0.25 * sky_w)

        t_map = t
        img = (img - airlight[None, None, :]) / t[..., None] + airlight[None, None, :]
        img = np.clip(img, 0.0, 1.0)

    # 5. Linear Arcsinh Shadow Lift (opens foreground darks while locking highlights)
    if sh_lift > 1e-4:
        alpha = 1.0 + 4.5 * sh_lift
        lifted = np.arcsinh(img * alpha) / np.arcsinh(alpha)
        img = np.clip((1.0 - sh_lift * 0.65) * img + (sh_lift * 0.65) * lifted, 0.0, 1.0)

    check_cancel()
    report_job_progress(0.80, "局部抗噪微反差与线性合成", "YCrCb + Arcsinh")
    # 6. Noise-Aware Luminance Micro-Contrast & Deep-Haze Chroma Smoothing (float32 YCrCb)
    if det_boost > 1e-4 or (t_map is not None and t_min_obs < 0.45):
        srgb_f = linear_to_srgb_float(img)
        ycrcb = cv2.cvtColor(srgb_f, cv2.COLOR_RGB2YCrCb)
        y_ch = ycrcb[:, :, 0]
        cr_ch = ycrcb[:, :, 1]
        cb_ch = ycrcb[:, :, 2]

        if t_map is not None:
            amp = np.clip((1.0 / np.maximum(t_map, 0.08) - 1.5) / 4.0, 0.0, 1.0)
        else:
            amp = np.zeros_like(y_ch)

        sig_l = max(1.2, min(h, w) * 0.0007)
        y_smooth = cv2.GaussianBlur(y_ch, (0, 0), sigmaX=sig_l)
        edge_mag = np.abs(y_ch - y_smooth)
        edge_mask = np.clip((edge_mag - 0.006) / 0.025, 0.0, 1.0)

        # Suppress amplified shot noise in flat deep-haze sky/horizon while keeping true edges sharp
        if float(np.max(amp)) > 0.02:
            sig_c = max(2.0, min(h, w) * 0.0014)
            cr_blur = cv2.GaussianBlur(cr_ch, (0, 0), sigmaX=sig_c)
            cb_blur = cv2.GaussianBlur(cb_ch, (0, 0), sigmaX=sig_c)
            chroma_w = np.clip(amp * (0.85 - 0.55 * edge_mask), 0.0, 0.85)
            cr_ch = cr_ch * (1.0 - chroma_w) + cr_blur * chroma_w
            cb_ch = cb_ch * (1.0 - chroma_w) + cb_blur * chroma_w

            luma_nr = np.clip(amp * (1.0 - edge_mask) * 0.65, 0.0, 0.65)
            y_ch = y_ch * (1.0 - luma_nr) + y_smooth * luma_nr

        # Gated CLAHE + edge-masked micro-detail crispness
        if det_boost > 1e-4:
            y_u8 = np.round(np.clip(y_ch, 0.0, 1.0) * 255.0).astype(np.uint8)
            tiles = (max(8, int(round(12 * w / max(h, 1)))), 12)
            clahe = cv2.createCLAHE(clipLimit=1.05 + 1.55 * det_boost, tileGridSize=tiles)
            y_clahe = clahe.apply(y_u8).astype(np.float32) / 255.0
            detail_gate = 1.0 - 0.72 * amp * (1.0 - edge_mask)
            w_clahe = 0.48 * det_boost * detail_gate
            y_ch = np.clip(y_ch + w_clahe * (y_clahe - y_ch) + 0.18 * det_boost * edge_mask * (y_ch - y_smooth), 0.0, 1.0)

        ycrcb_out = np.stack([y_ch, cr_ch, cb_ch], axis=2).astype(np.float32)
        srgb_enh = np.clip(cv2.cvtColor(ycrcb_out, cv2.COLOR_YCrCb2RGB), 0.0, 1.0)
        img = srgb_to_linear_float(srgb_enh)

    lum_post = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]
    std_post = float(np.std(lum_post[::stride, ::stride]))

    out = np.clip(img, 0.0, 1.0).astype(np.float32)
    if was_2d:
        out = out[:, :, 0]

    info = {
        "airlight_rgb": [round(float(x), 4) for x in airlight],
        "wb_gains": wb_gains,
        "gain_ev": round(gain_ev, 2),
        "vignette_ratio": round(vignette_ratio, 3),
        "t_min_obs": round(t_min_obs, 3),
        "t_median": round(t_med_obs, 3),
        "contrast_gain": round(std_post / max(std_pre, 1e-5), 2),
    }
    return out, info
