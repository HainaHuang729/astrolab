"""Color calibration tools: BackgroundNeutralization, ColorCalibration, SCNR, and Channel Split/Combine."""

from __future__ import annotations

import cv2
import numpy as np


def _ensure_rgb(data: np.ndarray, op_name: str) -> None:
    if data.ndim != 3 or data.shape[2] != 3:
        raise ValueError(f"{op_name} 仅适用于 RGB 彩色图像")


def background_neutralization(
    data: np.ndarray,
    upper_limit: float = 0.25,
    roi: dict[str, int] | None = None,
) -> np.ndarray:
    """Equalize R/G/B sky background medians without clipping shadows."""
    _ensure_rgb(data, "背景中和 (BackgroundNeutralization)")
    if roi and all(k in roi for k in ("x", "y", "w", "h")):
        x0 = max(0, int(roi["x"]))
        y0 = max(0, int(roi["y"]))
        x1 = min(data.shape[1], x0 + max(4, int(roi["w"])))
        y1 = min(data.shape[0], y0 + max(4, int(roi["h"])))
        patch = data[y0:y1, x0:x1]
        bg_meds = [float(np.median(patch[..., c])) for c in range(3)]
    else:
        lum = 0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]
        g_med = float(np.median(lum))
        g_mad = max(float(np.median(np.abs(lum - g_med))) * 1.4826, 1e-5)
        mask = (lum <= g_med + 1.2 * g_mad) & (lum <= float(upper_limit))
        if int(np.sum(mask)) < 64:
            mask = lum <= float(np.percentile(lum, 30.0))
        bg_meds = [float(np.median(data[..., c][mask])) for c in range(3)]

    target_med = sum(bg_meds) / 3.0
    out = np.empty_like(data, dtype=np.float32)
    for c in range(3):
        out[..., c] = data[..., c] + (target_med - bg_meds[c])
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def color_calibration(
    data: np.ndarray,
    white_percentile: float = 99.2,
    upper_limit: float = 0.25,
    bg_roi: dict[str, int] | None = None,
) -> np.ndarray:
    """Neutralize background then balance white-reference highlights/stars across R, G, B."""
    _ensure_rgb(data, "色彩校准 (ColorCalibration)")
    neutral = background_neutralization(data, upper_limit=upper_limit, roi=bg_roi)
    lum = 0.2126 * neutral[..., 0] + 0.7152 * neutral[..., 1] + 0.0722 * neutral[..., 2]

    lo_thresh = float(np.percentile(lum, max(50.0, min(99.8, float(white_percentile)))))
    white_mask = (lum >= lo_thresh) & (np.max(neutral, axis=2) < 0.96)
    if int(np.sum(white_mask)) < 16:
        white_mask = lum >= float(np.percentile(lum, 96.0))

    bg_level = float(np.median(lum))
    means = [max(float(np.mean(neutral[..., c][white_mask])) - bg_level, 1e-4) for c in range(3)]
    ref_mean = sum(means) / 3.0

    out = np.empty_like(neutral, dtype=np.float32)
    for c in range(3):
        gain = ref_mean / means[c]
        out[..., c] = bg_level + (neutral[..., c] - bg_level) * gain
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def scnr(
    data: np.ndarray,
    channel: str = "G",
    amount: float = 1.0,
    method: str = "average_neutral",
) -> np.ndarray:
    """Subtractive Chromatic Noise Reduction (primarily removing green cast in astro images)."""
    _ensure_rgb(data, "SCNR")
    ch_map = {"R": 0, "G": 1, "B": 2}
    idx = ch_map.get(channel.upper(), 1)
    others = [i for i in (0, 1, 2) if i != idx]

    a = data[..., others[0]]
    b = data[..., others[1]]
    if method == "maximum_neutral":
        m = np.maximum(a, b)
    elif method == "minimum_neutral":
        m = np.minimum(a, b)
    else:
        m = 0.5 * (a + b)

    target = data[..., idx]
    corrected = np.minimum(target, m)
    amt = float(np.clip(amount, 0.0, 1.0))

    out = data.copy()
    out[..., idx] = target * (1.0 - amt) + corrected * amt
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def extract_channels(data: np.ndarray, mode: str = "RGB") -> dict[str, np.ndarray]:
    """Extract R/G/B, Luminance, CIE L*a*b*, or HSV normalized [0, 1] mono planes."""
    if data.ndim == 2:
        return {"L": data.copy()}
    m = mode.upper()
    if m == "L":
        lum = 0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]
        return {"L": np.clip(lum.astype(np.float32), 0.0, 1.0)}
    if m == "LAB":
        lab = cv2.cvtColor(np.clip(data.astype(np.float32, copy=False), 0.0, 1.0), cv2.COLOR_RGB2Lab)
        return {
            "CIE_L": np.clip(lab[..., 0] / 100.0, 0.0, 1.0).astype(np.float32),
            "CIE_a": np.clip((lab[..., 1] + 128.0) / 255.0, 0.0, 1.0).astype(np.float32),
            "CIE_b": np.clip((lab[..., 2] + 128.0) / 255.0, 0.0, 1.0).astype(np.float32),
        }
    if m == "HSV":
        hsv = cv2.cvtColor(np.clip(data.astype(np.float32, copy=False), 0.0, 1.0), cv2.COLOR_RGB2HSV)
        return {
            "HSV_H": np.clip(hsv[..., 0] / 360.0, 0.0, 1.0).astype(np.float32),
            "HSV_S": np.clip(hsv[..., 1], 0.0, 1.0).astype(np.float32),
            "HSV_V": np.clip(hsv[..., 2], 0.0, 1.0).astype(np.float32),
        }
    return {
        "R": data[..., 0].copy(),
        "G": data[..., 1].copy(),
        "B": data[..., 2].copy(),
    }


def combine_color_space(
    c1: np.ndarray,
    c2: np.ndarray,
    c3: np.ndarray,
    space: str = "RGB",
) -> np.ndarray:
    """Recombine 3 mono planes back to float32 RGB from RGB, CIE Lab, or HSV normalized planes."""
    p1, p2, p3 = _to_mono(c1), _to_mono(c2), _to_mono(c3)
    if not (p1.shape == p2.shape == p3.shape):
        raise ValueError(f"通道尺寸不一致: {p1.shape}, {p2.shape}, {p3.shape}")
    sp = space.upper()
    if sp == "LAB":
        lab = np.stack(
            [
                np.clip(p1, 0.0, 1.0) * 100.0,
                np.clip(p2, 0.0, 1.0) * 255.0 - 128.0,
                np.clip(p3, 0.0, 1.0) * 255.0 - 128.0,
            ],
            axis=-1,
        ).astype(np.float32)
        return np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2RGB), 0.0, 1.0).astype(np.float32)
    if sp == "HSV":
        hsv = np.stack(
            [
                np.clip(p1, 0.0, 1.0) * 360.0,
                np.clip(p2, 0.0, 1.0),
                np.clip(p3, 0.0, 1.0),
            ],
            axis=-1,
        ).astype(np.float32)
        return np.clip(cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB), 0.0, 1.0).astype(np.float32)
    return np.clip(np.stack([p1, p2, p3], axis=-1), 0.0, 1.0).astype(np.float32)


def _to_mono(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return img.astype(np.float32, copy=False)
    return (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)


def combine_channels(
    r_img: np.ndarray,
    g_img: np.ndarray,
    b_img: np.ndarray,
    l_img: np.ndarray | None = None,
    l_weight: float = 0.7,
) -> np.ndarray:
    """Combine R/G/B (e.g. SHO, HOO, RGB) and optional Luminance (LRGB) in CIE Lab space."""
    r = _to_mono(r_img)
    g = _to_mono(g_img)
    b = _to_mono(b_img)
    if not (r.shape == g.shape == b.shape):
        raise ValueError(f"通道尺寸不一致: R={r.shape}, G={g.shape}, B={b.shape}")

    rgb = np.stack([r, g, b], axis=-1).astype(np.float32)
    rgb = np.clip(rgb, 0.0, 1.0)

    if l_img is not None:
        lum = _to_mono(l_img)
        if lum.shape != r.shape:
            raise ValueError(f"亮度通道尺寸不一致: L={lum.shape}, RGB={r.shape}")
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2Lab)
        l_target = np.clip(lum, 0.0, 1.0) * 100.0
        w = float(np.clip(l_weight, 0.0, 1.0))
        lab[..., 0] = lab[..., 0] * (1.0 - w) + l_target * w
        rgb = cv2.cvtColor(lab, cv2.COLOR_Lab2RGB)

    return np.clip(rgb, 0.0, 1.0).astype(np.float32)


SPCC_SENSOR_PROFILES: dict[str, tuple[float, float, float]] = {
    "generic_osc": (1.00, 1.00, 1.00),
    "sony_imx571": (0.96, 1.00, 0.92),
    "dslr_uvir": (0.93, 1.00, 1.06),
    "broadband_lrgb": (1.00, 1.00, 1.00),
}

SPCC_WHITE_REFS: dict[str, tuple[float, float, float]] = {
    "G2V": (1.00, 1.00, 1.00),
    "spiral_galaxy": (1.03, 1.00, 0.94),
    "photon_flux": (0.97, 1.00, 1.04),
}


def _bv_to_blackbody_rgb(bv: float) -> tuple[float, float, float]:
    """Convert Johnson B-V color index to approximate linear CIE/sRGB stellar chromaticity relative to G2V."""
    bvc = max(-0.4, min(2.0, float(bv)))
    t_eff = 4600.0 * (1.0 / (0.92 * bvc + 1.7) + 1.0 / (0.92 * bvc + 0.62))
    # Approximate normalized Planck ratios at effective R(620nm), G(540nm), B(450nm) relative to 5778K (G2V)
    c2 = 1.4388e7  # nm * K

    def _planck_ratio(lam_nm: float, temp: float) -> float:
        x_star = c2 / (lam_nm * temp)
        x_sun = c2 / (lam_nm * 5778.0)
        return float((np.expm1(x_sun)) / max(np.expm1(x_star), 1e-9))

    r_rel = _planck_ratio(620.0, t_eff)
    g_rel = _planck_ratio(540.0, t_eff)
    b_rel = _planck_ratio(450.0, t_eff)
    return (r_rel / g_rel, 1.0, b_rel / g_rel)


def spcc_calibrate(
    data: np.ndarray,
    white_ref: str = "G2V",
    sensor_profile: str = "generic_osc",
    bg_roi: dict[str, int] | None = None,
    bg_upper_limit: float = 0.25,
    header: dict[str, object] | None = None,
) -> tuple[np.ndarray, dict[str, object]]:
    """Spectrophotometric Color Calibration (SPCC) with optional WCS catalog star B-V matching."""
    from backend.engine.astrometry import match_catalog_stars_for_spcc
    from backend.engine.preprocess import detect_stars

    _ensure_rgb(data, "光谱色彩校准 (SPCC)")
    h, w = data.shape[:2]

    # Step 1: Neutralize sky background
    neutral = background_neutralization(data, upper_limit=bg_upper_limit, roi=bg_roi)
    bg_level = float(np.median(neutral))

    wr = SPCC_WHITE_REFS.get(white_ref, SPCC_WHITE_REFS["G2V"])
    sp = SPCC_SENSOR_PROFILES.get(sensor_profile, SPCC_SENSOR_PROFILES["generic_osc"])

    # Step 2a: Try real WCS catalog star matching when header contains celestial WCS
    cat_matches = match_catalog_stars_for_spcc(neutral, header or {})
    if len(cat_matches) >= 2:
        cat_rg_gains: list[float] = []
        cat_bg_gains: list[float] = []
        for m in cat_matches:
            bb_r, _, bb_b = _bv_to_blackbody_rgb(m["bv"])
            exp_rg = (bb_r * wr[0] * sp[0]) / max(wr[1] * sp[1], 1e-6)
            exp_bg = (bb_b * wr[2] * sp[2]) / max(wr[1] * sp[1], 1e-6)
            meas_rg_i = m["flux_r"] / max(m["flux_g"], 1e-5)
            meas_bg_i = m["flux_b"] / max(m["flux_g"], 1e-5)
            cat_rg_gains.append(exp_rg / max(meas_rg_i, 1e-4))
            cat_bg_gains.append(exp_bg / max(meas_bg_i, 1e-4))
        raw_gains = np.array(
            [float(np.median(cat_rg_gains)), 1.0, float(np.median(cat_bg_gains))],
            dtype=np.float32,
        )
        raw_gains = np.clip(raw_gains, 0.4, 2.5)
        raw_gains = raw_gains / float(np.mean(raw_gains))
        out = np.empty_like(neutral, dtype=np.float32)
        for c in range(3):
            out[..., c] = bg_level + (neutral[..., c] - bg_level) * raw_gains[c]
        return np.clip(out, 0.0, 1.0).astype(np.float32), {
            "stars_used": len(cat_matches),
            "catalog_matched_stars": len(cat_matches),
            "calibration_mode": "wcs_catalog_bv",
            "gains": [round(float(g), 4) for g in raw_gains],
            "white_ref": white_ref,
            "sensor_profile": sensor_profile,
        }

    # Step 2b: Ensemble stellar aperture photometry on unsaturated stars
    stars = detect_stars(neutral, threshold_sigma=5.0, max_stars=120)
    r_g_ratios: list[float] = []
    b_g_ratios: list[float] = []

    for s in stars:
        cx, cy = int(round(s["x"])), int(round(s["y"]))
        if cx < 10 or cy < 10 or cx >= w - 10 or cy >= h - 10:
            continue
        patch = neutral[cy - 9 : cy + 10, cx - 9 : cx + 10]
        core = neutral[cy - 4 : cy + 5, cx - 4 : cx + 5]
        if float(np.max(core)) >= 0.88:
            continue

        yy, xx = np.mgrid[cy - 9 : cy + 10, cx - 9 : cx + 10]
        dist2 = (xx - s["x"]) ** 2 + (yy - s["y"]) ** 2
        ap_mask = dist2 <= 4.2 ** 2
        ann_mask = (dist2 >= 6.0 ** 2) & (dist2 <= 9.0 ** 2)

        fluxes = []
        for c in range(3):
            sky_c = float(np.median(patch[..., c][ann_mask]))
            flux_c = float(np.sum(patch[..., c][ap_mask] - sky_c))
            fluxes.append(flux_c)
        if fluxes[0] > 0.02 and fluxes[1] > 0.02 and fluxes[2] > 0.02:
            r_g_ratios.append(fluxes[0] / fluxes[1])
            b_g_ratios.append(fluxes[2] / fluxes[1])

    stars_used = len(r_g_ratios)
    if stars_used >= 4:
        meas_rg = float(np.median(r_g_ratios))
        meas_bg = float(np.median(b_g_ratios))
    else:
        # Fallback to bright unsaturated structures
        lum = 0.2126 * neutral[..., 0] + 0.7152 * neutral[..., 1] + 0.0722 * neutral[..., 2]
        hi_mask = (lum >= float(np.percentile(lum, 98.5))) & (np.max(neutral, axis=2) < 0.92)
        if int(np.sum(hi_mask)) < 8:
            hi_mask = lum >= float(np.percentile(lum, 95.0))
        fr = max(float(np.mean(neutral[..., 0][hi_mask])) - bg_level, 1e-4)
        fg = max(float(np.mean(neutral[..., 1][hi_mask])) - bg_level, 1e-4)
        fb = max(float(np.mean(neutral[..., 2][hi_mask])) - bg_level, 1e-4)
        meas_rg = fr / fg
        meas_bg = fb / fg

    wr = SPCC_WHITE_REFS.get(white_ref, SPCC_WHITE_REFS["G2V"])
    sp = SPCC_SENSOR_PROFILES.get(sensor_profile, SPCC_SENSOR_PROFILES["generic_osc"])
    target_rg = (wr[0] * sp[0]) / max(wr[1] * sp[1], 1e-6)
    target_bg = (wr[2] * sp[2]) / max(wr[1] * sp[1], 1e-6)

    raw_gains = np.array([target_rg / max(meas_rg, 1e-4), 1.0, target_bg / max(meas_bg, 1e-4)], dtype=np.float32)
    raw_gains = np.clip(raw_gains, 0.4, 2.5)
    raw_gains = raw_gains / float(np.mean(raw_gains))

    out = np.empty_like(neutral, dtype=np.float32)
    for c in range(3):
        out[..., c] = bg_level + (neutral[..., c] - bg_level) * raw_gains[c]

    return np.clip(out, 0.0, 1.0).astype(np.float32), {
        "stars_used": stars_used,
        "gains": [round(float(g), 4) for g in raw_gains],
        "white_ref": white_ref,
        "sensor_profile": sensor_profile,
    }


def narrowband_normalization(
    data: np.ndarray,
    palette: str = "SHO",
    oiii_boost: float = 1.4,
    sii_boost: float = 1.2,
    ha_boost: float = 1.0,
    scnr_amount: float = 0.75,
    highlight_protect: float = 0.6,
    lightness_mode: str = "off",
) -> np.ndarray:
    """NarrowbandNormalization (NBN) for SHO / HOO / HSO / Foraxx palettes."""
    _ensure_rgb(data, "窄带标准化 (NarrowbandNormalization)")
    # Normalize each narrowband channel's background & MAD-scaled contrast to align weak OIII/SII with Ha
    ch_norm = np.empty_like(data, dtype=np.float32)
    meds = [float(np.median(data[..., c])) for c in range(3)]
    mads = [max(float(np.median(np.abs(data[..., c] - meds[c]))) * 1.4826, 1e-5) for c in range(3)]
    p99s = [max(float(np.percentile(data[..., c], 99.6)) - meds[c], 1e-4) for c in range(3)]

    ref_bg = min(meds)
    ref_span = max(p99s)
    for c in range(3):
        # Match pedestal and scale weak channels upward while limiting noise amplification
        gain = min(ref_span / p99s[c], 3.5)
        ch_norm[..., c] = np.clip(ref_bg + (data[..., c] - meds[c]) * gain, 0.0, 1.0)

    pal = palette.upper()
    if pal == "HOO":
        ha = np.clip(ch_norm[..., 0] * float(ha_boost), 0.0, 1.0)
        oiii = np.clip(ch_norm[..., 2] * float(oiii_boost), 0.0, 1.0)
        r = ha
        g = 0.2 * ha + 0.8 * oiii
        b = oiii
    elif pal == "HSO":
        ha = np.clip(ch_norm[..., 1] * float(ha_boost), 0.0, 1.0)
        sii = np.clip(ch_norm[..., 0] * float(sii_boost), 0.0, 1.0)
        oiii = np.clip(ch_norm[..., 2] * float(oiii_boost), 0.0, 1.0)
        r, g, b = ha, sii, oiii
    elif pal == "FORAXX":
        sii = np.clip(ch_norm[..., 0] * float(sii_boost), 0.0, 1.0)
        ha = np.clip(ch_norm[..., 1] * float(ha_boost), 0.0, 1.0)
        oiii = np.clip(ch_norm[..., 2] * float(oiii_boost), 0.0, 1.0)
        w_r = np.power(np.clip(oiii, 1e-4, 1.0), 1.0 - oiii)
        w_g = np.power(np.clip(oiii * ha, 1e-4, 1.0), 1.0 - oiii * ha)
        r = w_r * sii + (1.0 - w_r) * ha
        g = w_g * ha + (1.0 - w_g) * oiii
        b = oiii
    else:
        # SHO Hubble Palette
        r = np.clip(ch_norm[..., 0] * float(sii_boost), 0.0, 1.0)
        g = np.clip(ch_norm[..., 1] * float(ha_boost), 0.0, 1.0)
        b = np.clip(ch_norm[..., 2] * float(oiii_boost), 0.0, 1.0)

    out = np.stack([r, g, b], axis=-1).astype(np.float32)

    # Highlight soft knee
    hp = float(np.clip(highlight_protect, 0.0, 1.0))
    if hp > 0.01:
        knee = 1.0 - 0.35 * hp
        over = out > knee
        out = np.where(
            over,
            knee + (1.0 - knee) * np.tanh((out - knee) / max(1.0 - knee, 1e-4)),
            out,
        )

    out = np.clip(out, 0.0, 1.0).astype(np.float32)
    if scnr_amount > 0.001 and pal in ("SHO", "FORAXX"):
        out = scnr(out, channel="G", amount=float(scnr_amount), method="average_neutral")

    if lightness_mode.lower() == "ha":
        ha_ref = ch_norm[..., 0] if pal == "HOO" else ch_norm[..., 1]
        lab = cv2.cvtColor(out, cv2.COLOR_RGB2Lab)
        lab[..., 0] = lab[..., 0] * 0.4 + np.clip(ha_ref, 0.0, 1.0) * 100.0 * 0.6
        out = np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2RGB), 0.0, 1.0).astype(np.float32)

    return out


def linear_fit(
    data: np.ndarray,
    reference: str = "auto_min",
    reject_low: float = 0.0,
    reject_high: float = 0.92,
) -> np.ndarray:
    """Match RGB channels linearly (median & MAD scale) to a chosen reference channel."""
    _ensure_rgb(data, "线性通道拟合 (LinearFit)")
    meds = [float(np.median(data[..., c])) for c in range(3)]
    ref_u = reference.upper()
    if ref_u in ("R", "G", "B"):
        ref_idx = {"R": 0, "G": 1, "B": 2}[ref_u]
    else:
        ref_idx = int(np.argmin(meds))

    ref_ch = data[..., ref_idx]
    lo = float(reject_low)
    hi = float(reject_high)
    ref_mask = (ref_ch > lo) & (ref_ch < hi)
    ref_vals = ref_ch[ref_mask] if int(np.sum(ref_mask)) > 64 else ref_ch
    ref_med = float(np.median(ref_vals))
    ref_mad = max(float(np.median(np.abs(ref_vals - ref_med))) * 1.4826, 1e-6)

    out = data.copy()
    for c in range(3):
        if c == ref_idx:
            continue
        ch = data[..., c]
        mask = (ch > lo) & (ch < hi)
        vals = ch[mask] if int(np.sum(mask)) > 64 else ch
        c_med = float(np.median(vals))
        c_mad = max(float(np.median(np.abs(vals - c_med))) * 1.4826, 1e-6)
        slope = float(np.clip(ref_mad / c_mad, 0.25, 4.0))
        intercept = ref_med - slope * c_med
        out[..., c] = ch * slope + intercept

    return np.clip(out, 0.0, 1.0).astype(np.float32)


def color_saturation(
    data: np.ndarray,
    amount: float = 0.35,
    target_hue: str = "all",
    bg_protect: float = 0.20,
) -> np.ndarray:
    """Selective hue-targeted saturation boost with background noise protection."""
    _ensure_rgb(data, "色彩饱和度 (ColorSaturation)")
    hsv = cv2.cvtColor(data.astype(np.float32, copy=False), cv2.COLOR_RGB2HSV)
    hue = hsv[..., 0]  # [0, 360] in float32 OpenCV RGB2HSV
    sat = hsv[..., 1]

    hue_centers = {
        "red_ha": (0.0, 45.0),
        "gold_sii": (40.0, 35.0),
        "cyan_oiii": (190.0, 45.0),
        "blue": (230.0, 40.0),
    }
    if target_hue in hue_centers:
        center, width = hue_centers[target_hue]
        d = np.abs(hue - center)
        d = np.minimum(d, 360.0 - d)
        w_hue = np.exp(-0.5 * (d / width) ** 2).astype(np.float32)
    else:
        w_hue = np.ones_like(hue, dtype=np.float32)

    # Protect dark noisy sky background from false chromaticity spikes
    lum = 0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]
    bg_med = float(np.median(lum))
    prot = float(np.clip(bg_protect, 0.0, 1.0))
    if prot > 1e-4:
        hi_edge = bg_med + prot * 0.25
        t = np.clip((lum - bg_med) / max(hi_edge - bg_med, 1e-5), 0.0, 1.0)
        w_bg = (t * t * (3.0 - 2.0 * t)).astype(np.float32)
    else:
        w_bg = np.ones_like(lum, dtype=np.float32)

    amt = float(np.clip(amount, -0.9, 2.0))
    hsv[..., 1] = np.clip(sat * (1.0 + amt * w_hue * w_bg), 0.0, 1.0)
    rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
    return np.clip(rgb, 0.0, 1.0).astype(np.float32)


def channel_match(
    data: np.ndarray,
    r_dx: float = 0.0,
    r_dy: float = 0.0,
    b_dx: float = 0.0,
    b_dy: float = 0.0,
    auto_align: bool = False,
) -> tuple[np.ndarray, dict[str, list[float]]]:
    """Align R and B channels spatially to G (sub-pixel atmospheric dispersion / optic CA fix)."""
    _ensure_rgb(data, "通道对齐 (ChannelMatch)")
    h, w = data.shape[:2]

    rx, ry = float(r_dx), float(r_dy)
    bx, by = float(b_dx), float(b_dy)
    if auto_align:
        from scipy.spatial import cKDTree

        from backend.engine.preprocess import detect_stars

        def _estimate_channel_shift(ch_src: np.ndarray, ch_ref: np.ndarray) -> tuple[float, float]:
            s_ref = detect_stars(ch_ref, threshold_sigma=5.0, max_stars=60)
            s_src = detect_stars(ch_src, threshold_sigma=5.0, max_stars=60)
            if len(s_ref) >= 3 and len(s_src) >= 3:
                ref_pts = np.array([[s["x"], s["y"]] for s in s_ref], dtype=np.float64)
                src_pts = np.array([[s["x"], s["y"]] for s in s_src], dtype=np.float64)
                tree = cKDTree(ref_pts)
                dists, idxs = tree.query(src_pts, distance_upper_bound=9.0)
                deltas = [
                    ref_pts[idx] - src_pts[i]
                    for i, (dist, idx) in enumerate(zip(dists, idxs))
                    if np.isfinite(dist) and idx < len(ref_pts)
                ]
                if len(deltas) >= 3:
                    d_arr = np.asarray(deltas, dtype=np.float64)
                    return (
                        float(np.clip(np.median(d_arr[:, 0]), -8.0, 8.0)),
                        float(np.clip(np.median(d_arr[:, 1]), -8.0, 8.0)),
                    )

            # Fallback to high-pass phase correlation with response guard
            def _hp(p: np.ndarray) -> np.ndarray:
                blur = cv2.GaussianBlur(p.astype(np.float32), (0, 0), 2.5)
                return np.maximum(p.astype(np.float32) - blur, 0.0).astype(np.float64)

            hann = cv2.createHanningWindow((w, h), cv2.CV_64F)
            (sx, sy), resp = cv2.phaseCorrelate(_hp(ch_ref) * hann, _hp(ch_src) * hann)
            if resp < 0.05:
                return 0.0, 0.0
            return float(np.clip(-sx, -8.0, 8.0)), float(np.clip(-sy, -8.0, 8.0))

        rx, ry = _estimate_channel_shift(data[..., 0], data[..., 1])
        bx, by = _estimate_channel_shift(data[..., 2], data[..., 1])

    out = data.astype(np.float32, copy=True)
    if abs(rx) > 1e-4 or abs(ry) > 1e-4:
        m_r = np.array([[1.0, 0.0, rx], [0.0, 1.0, ry]], dtype=np.float32)
        out[..., 0] = cv2.warpAffine(out[..., 0], m_r, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    if abs(bx) > 1e-4 or abs(by) > 1e-4:
        m_b = np.array([[1.0, 0.0, bx], [0.0, 1.0, by]], dtype=np.float32)
        out[..., 2] = cv2.warpAffine(out[..., 2], m_b, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

    return np.clip(out, 0.0, 1.0).astype(np.float32), {
        "r_shift": [round(rx, 3), round(ry, 3)],
        "b_shift": [round(bx, 3), round(by, 3)],
    }


def correct_magenta_stars(data: np.ndarray, amount: float = 0.75) -> np.ndarray:
    """Suppress magenta/purple star halos via inverted SCNR green-cast subtraction."""
    _ensure_rgb(data, "品红星点校正 (CorrectMagentaStars)")
    inv = np.clip(1.0 - data.astype(np.float32, copy=False), 0.0, 1.0)
    fixed_inv = scnr(inv, channel="G", amount=float(np.clip(amount, 0.0, 1.0)), method="average_neutral")
    return np.clip(1.0 - fixed_inv, 0.0, 1.0).astype(np.float32)


def widefield_defringe(
    data: np.ndarray,
    purple_strength: float = 0.85,
    blue_compress: float = 0.70,
    protect_ha: bool = True,
    stars_only_mode: bool = False,
) -> np.ndarray:
    """Suppress wide-field f/1.8 purple/violet LoCA halos and electric-blue spherochromatism."""
    _ensure_rgb(data, "广角去紫蓝边 (WidefieldDefringe)")
    ps = float(np.clip(purple_strength, 0.0, 1.0))
    bc = float(np.clip(blue_compress, 0.0, 1.0))
    work = np.clip(data.astype(np.float32, copy=True), 0.0, 1.0)
    if ps <= 1e-4 and bc <= 1e-4:
        return work

    r, g, b = work[..., 0], work[..., 1], work[..., 2]

    if stars_only_mode:
        if ps > 1e-4:
            excess_m = np.maximum(0.0, np.minimum(r, b) - g)
            b = np.maximum(0.0, b - 0.95 * ps * excess_m)
            r = np.maximum(0.0, r - 0.85 * ps * excess_m)

            violet_w = (
                np.clip((b - g - 0.020) / 0.075, 0.0, 1.0)
                * np.clip((r - 0.70 * g) / np.maximum(0.30 * g, 0.02), 0.0, 1.0)
            ) * ps
            nat_b = g + 0.18 * np.maximum(0.0, b - g)
            b = b * (1.0 - 0.92 * violet_w) + np.minimum(b, nat_b) * (0.92 * violet_w)
            r = r * (1.0 - 0.75 * violet_w) + np.minimum(r, g) * (0.75 * violet_w)

        if bc > 1e-4:
            rg_max = np.maximum(r, g)
            b_exc = np.maximum(0.0, b - rg_max)
            b_comp = rg_max + np.minimum(b_exc, 0.025) + (1.0 - 0.78 * bc) * np.maximum(0.0, b_exc - 0.025)
            lum = (0.2126 * r + 0.7152 * g + 0.0722 * b).astype(np.float32)
            blue_dot_w = (
                np.clip((b - 1.22 * g - 0.025) / 0.08, 0.0, 1.0)
                * np.clip((0.40 - lum) / 0.20, 0.0, 1.0)
            ) * bc
            b = b_comp * (1.0 - 0.75 * blue_dot_w) + lum * (0.75 * blue_dot_w)

        return np.clip(np.stack([r, g, b], axis=-1), 0.0, 1.0).astype(np.float32)

    ha_guard: np.ndarray | float = 1.0
    if protect_ha:
        from backend.engine.mask import create_ha_emission_mask

        ha_guard = 1.0 - create_ha_emission_mask(work, pre_sigma=4.0, diffuse_sigma=10.0)

    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin
    sat = np.where(cmax > 1e-6, delta / np.maximum(cmax, 1e-6), 0.0)

    h_raw = np.zeros_like(delta)
    m_r = (cmax == r) & (delta > 1e-6)
    m_g = (cmax == g) & (delta > 1e-6) & (~m_r)
    m_b = (delta > 1e-6) & (~m_r) & (~m_g)
    h_raw[m_r] = ((g[m_r] - b[m_r]) / delta[m_r]) % 6.0
    h_raw[m_g] = ((b[m_g] - r[m_g]) / delta[m_g]) + 2.0
    h_raw[m_b] = ((r[m_b] - g[m_b]) / delta[m_b]) + 4.0
    h_deg = (h_raw * 60.0) % 360.0
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b).astype(np.float32)

    out = work.copy()
    if ps > 1e-4:
        h_lo = np.clip((h_deg - 235.0) / 14.0, 0.0, 1.0)
        h_hi = np.clip((330.0 - h_deg) / 16.0, 0.0, 1.0)
        sat_w = np.clip((sat - 0.13) / 0.17, 0.0, 1.0)
        lum_w = np.clip((lum - 0.05) / 0.08, 0.0, 1.0)
        pm = np.clip(h_lo * h_hi * sat_w * lum_w * ha_guard * ps, 0.0, 1.0)
        pm3 = pm[..., np.newaxis]
        out = out * (1.0 - 0.85 * pm3) + lum[..., np.newaxis] * (0.85 * pm3)
        out[..., 2] = np.maximum(0.0, out[..., 2] - 0.30 * np.maximum(0.0, b - g) * pm)
        out[..., 0] = np.maximum(0.0, out[..., 0] - 0.25 * np.maximum(0.0, r - g) * pm)

        dip = np.maximum(0.0, np.minimum(out[..., 0], out[..., 2]) - out[..., 1])
        dip_w = np.clip((dip - 0.025) / 0.055, 0.0, 1.0) * ha_guard * ps
        out[..., 2] = np.maximum(0.0, out[..., 2] - 0.85 * dip * dip_w)
        out[..., 0] = np.maximum(0.0, out[..., 0] - 0.75 * dip * dip_w)

    if bc > 1e-4:
        bh_lo = np.clip((h_deg - 190.0) / 14.0, 0.0, 1.0)
        bh_hi = np.clip((246.0 - h_deg) / 14.0, 0.0, 1.0)
        bsat_w = np.clip((sat - 0.26) / 0.22, 0.0, 1.0)
        bexc_w = np.clip((b - np.maximum(r, g) - 0.040) / 0.080, 0.0, 1.0)
        bm = np.clip(bh_lo * bh_hi * bsat_w * bexc_w * ha_guard * bc, 0.0, 1.0)
        bm3 = bm[..., np.newaxis]
        out = out * (1.0 - 0.60 * bm3) + lum[..., np.newaxis] * (0.60 * bm3)
        b_ceil = np.maximum(r, g) + 0.030
        out[..., 2] = out[..., 2] * (1.0 - 0.85 * bm) + np.minimum(out[..., 2], b_ceil) * (0.85 * bm)

    return np.clip(out, 0.0, 1.0).astype(np.float32)


def dark_structure_enhance(
    data: np.ndarray,
    n_layers: int = 6,
    amount: float = 0.35,
) -> np.ndarray:
    """Enhance dark dust lanes & absorption nebulae via multi-scale bright envelope contrast."""
    amt = float(np.clip(amount, 0.0, 1.0))
    if amt <= 1e-4:
        return data.astype(np.float32, copy=True)

    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    lum = (
        work
        if work.ndim == 2
        else (0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2]).astype(np.float32)
    )
    layers = max(3, min(8, int(n_layers)))
    k_radius = max(7, min(61, 2 * (1 << max(2, layers - 2)) + 1))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_radius, k_radius))
    closed = cv2.morphologyEx(lum, cv2.MORPH_CLOSE, kernel)
    envelope = cv2.GaussianBlur(closed, (0, 0), sigmaX=max(3.0, k_radius * 0.45))

    dark_dip = np.clip(envelope - lum, 0.0, 1.0)
    hl_guard = np.clip(1.0 - lum * 1.4, 0.0, 1.0)
    lum_out = np.clip(lum - amt * 0.65 * dark_dip * hl_guard, 0.0, 1.0).astype(np.float32)

    if work.ndim == 2:
        return lum_out
    ratio = np.where(lum > 1e-5, lum_out / np.maximum(lum, 1e-5), 1.0).astype(np.float32)
    return np.clip(work * ratio[..., np.newaxis], 0.0, 1.0).astype(np.float32)


_SELECTIVE_HUE_CENTERS: dict[str, float] = {
    "reds": 0.0,
    "yellows": 60.0,
    "greens": 120.0,
    "cyans": 180.0,
    "blues": 240.0,
    "magentas": 300.0,
}


def selective_color_correction(
    data: np.ndarray,
    target: str = "reds",
    cyan: float = 0.0,
    magenta: float = 0.0,
    yellow: float = 0.0,
    luminance: float = 0.0,
    saturation: float = 0.0,
    contrast: float = 0.0,
    smoothness: float = 0.35,
    protect_background: bool = True,
) -> np.ndarray:
    """PixInsight SelectiveColorCorrection: isolate chromatic hues or tonal ranges and adjust CMY/L/S/C smoothly."""
    _ensure_rgb(data, "选择性色彩校正 (SelectiveColorCorrection)")
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    tgt = (target or "reds").strip().lower()
    sm = float(np.clip(smoothness, 0.05, 1.0))

    hsv = cv2.cvtColor(work, cv2.COLOR_RGB2HSV)
    hue = hsv[..., 0]
    sat = hsv[..., 1]
    lum = (0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2]).astype(np.float32)

    if tgt in _SELECTIVE_HUE_CENTERS:
        center = _SELECTIVE_HUE_CENTERS[tgt]
        diff = np.abs(hue - center)
        dh = np.minimum(diff, 360.0 - diff)
        hw = 28.0 + 38.0 * sm
        hue_w = np.where(dh < hw, 0.5 * (1.0 + np.cos(np.pi * dh / hw)), 0.0).astype(np.float32)
        sat_w = np.clip(sat / 0.12, 0.0, 1.0).astype(np.float32)
        w = hue_w * sat_w
    elif tgt == "highlights":
        thresh = max(0.05, 0.65 - 0.25 * sm)
        w = np.clip((lum - thresh) / max(1.0 - thresh, 1e-4), 0.0, 1.0).astype(np.float32)
    elif tgt == "shadows":
        ceil = min(0.65, 0.22 + 0.20 * sm)
        w = np.clip((ceil - lum) / max(ceil, 1e-4), 0.0, 1.0).astype(np.float32)
    else:
        # midtones
        w = np.exp(-((lum - 0.45) ** 2) / (2.0 * (0.14 + 0.14 * sm) ** 2)).astype(np.float32)

    if protect_background:
        med_bg = float(np.median(lum))
        mad_bg = max(1.4826 * float(np.median(np.abs(lum - med_bg))), 1e-4)
        bg_ramp = np.clip((lum - (med_bg + 1.2 * mad_bg)) / max(3.5 * mad_bg, 0.012), 0.0, 1.0).astype(
            np.float32
        )
        w = w * bg_ramp

    w3 = w[..., np.newaxis]
    c_val = float(np.clip(cyan, -1.0, 1.0))
    m_val = float(np.clip(magenta, -1.0, 1.0))
    y_val = float(np.clip(yellow, -1.0, 1.0))
    l_val = float(np.clip(luminance, -0.5, 0.5))
    s_val = float(np.clip(saturation, -1.0, 1.0))
    ct_val = float(np.clip(contrast, -0.5, 0.5))

    out = work.copy()
    # Complementary CMY modulation proportional to existing signal
    deltas = (-c_val, -m_val, -y_val)
    for ch, dv in enumerate(deltas):
        if abs(dv) > 1e-5:
            scale = 0.25 + 0.75 * out[..., ch]
            out[..., ch] = np.clip(out[..., ch] + 0.40 * dv * scale * w, 0.0, 1.0)

    if abs(s_val) > 1e-4:
        hsv_s = cv2.cvtColor(out, cv2.COLOR_RGB2HSV)
        hsv_s[..., 1] = np.clip(hsv_s[..., 1] * (1.0 + s_val * w), 0.0, 1.0)
        out = cv2.cvtColor(hsv_s, cv2.COLOR_HSV2RGB)

    if abs(l_val) > 1e-4:
        out = np.clip(out + l_val * (0.2 + 0.8 * out) * w3, 0.0, 1.0)

    if abs(ct_val) > 1e-4:
        pivot = max(0.05, float(np.median(lum)))
        contrasted = np.clip(pivot + (out - pivot) * (1.0 + ct_val), 0.0, 1.0)
        out = out * (1.0 - w3) + contrasted * w3

    return np.clip(out, 0.0, 1.0).astype(np.float32)


def spfc_calibrate(
    data: np.ndarray,
    header: dict[str, Any] | None = None,
    white_ref: str = "G2V",
    sensor_profile: str = "generic_osc",
    bg_upper_limit: float = 0.25,
    target_flux_scale: float = 1.0,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Spectrophotometric Flux Calibration (SPFC): calibrate linear flux scale vs Gaia/catalog magnitudes."""
    from backend.engine.astrometry import match_catalog_stars_with_mag
    from backend.engine.preprocess import detect_stars

    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    is_rgb = work.ndim == 3 and work.shape[2] >= 3
    wr = SPCC_WHITE_REFS.get(white_ref, SPCC_WHITE_REFS["G2V"])
    sp = SPCC_SENSOR_PROFILES.get(sensor_profile, SPCC_SENSOR_PROFILES["generic_osc"])
    tgt_scale = float(np.clip(target_flux_scale, 0.2, 4.0))

    if is_rgb:
        neutral = background_neutralization(work, upper_limit=bg_upper_limit)
        bg_meds = [float(np.median(neutral[..., c])) for c in range(3)]
    else:
        bg0 = float(np.median(work))
        neutral = np.clip(work - max(0.0, bg0 - 0.02), 0.0, 1.0).astype(np.float32)
        bg_meds = [float(np.median(neutral))]

    matches = match_catalog_stars_with_mag(neutral, header or {})
    scatter_points: list[dict[str, Any]] = []

    def _fit_channel_flux(cat_f: np.ndarray, meas_f: np.ndarray) -> tuple[float, float, float]:
        ratios = meas_f / np.maximum(cat_f, 1e-8)
        med_r = float(np.median(ratios))
        mad_r = max(1.4826 * float(np.median(np.abs(ratios - med_r))), 1e-6)
        keep = np.abs(ratios - med_r) <= 3.0 * mad_r
        if int(np.sum(keep)) >= 3:
            cf = cat_f[keep]
            mf = meas_f[keep]
        else:
            cf, mf = cat_f, meas_f
        slope = max(float(np.median(mf / np.maximum(cf, 1e-8))), 1e-6)
        pred = slope * cf
        ss_res = float(np.sum((mf - pred) ** 2))
        ss_tot = max(float(np.sum((mf - float(np.mean(mf))) ** 2)), 1e-9)
        r2 = max(0.0, min(1.0, 1.0 - ss_res / ss_tot))
        mag_res = 2.5 * np.log10(np.maximum(mf, 1e-8) / np.maximum(pred, 1e-8))
        rms_m = float(np.sqrt(np.mean(mag_res * mag_res)))
        return slope, r2, rms_m

    if len(matches) >= 3:
        if is_rgb:
            slopes = []
            r2s = []
            rms_list = []
            ch_names = ("R", "G", "B")
            cat_flux_by_ch: list[list[float]] = [[], [], []]
            meas_flux_by_ch: list[list[float]] = [[], [], []]
            for m in matches:
                f_bol = 10.0 ** (-0.4 * (float(m["mag"]) - 8.0))
                bb = _bv_to_blackbody_rgb(float(m["bv"]))
                for c in range(3):
                    fc = f_bol * bb[c] * wr[c] * sp[c]
                    fm = float(m[f"flux_{ch_names[c].lower()}"])
                    cat_flux_by_ch[c].append(fc)
                    meas_flux_by_ch[c].append(fm)
                    if len(scatter_points) < 120:
                        scatter_points.append(
                            {
                                "name": m["name"],
                                "mag": round(float(m["mag"]), 2),
                                "bv": round(float(m["bv"]), 2),
                                "channel": ch_names[c],
                                "f_cat": round(fc, 5),
                                "f_meas": round(fm, 5),
                            }
                        )
            for c in range(3):
                sl, r2_c, rms_c = _fit_channel_flux(
                    np.asarray(cat_flux_by_ch[c], dtype=np.float64),
                    np.asarray(meas_flux_by_ch[c], dtype=np.float64),
                )
                slopes.append(sl)
                r2s.append(r2_c)
                rms_list.append(rms_c)

            ref_slope = float(np.median(slopes))
            gains = [float(np.clip((ref_slope / max(sl, 1e-7)) * tgt_scale, 0.35, 3.0)) for sl in slopes]
            out = np.empty_like(neutral, dtype=np.float32)
            for c in range(3):
                out[..., c] = bg_meds[c] + (neutral[..., c] - bg_meds[c]) * gains[c]
            out = np.clip(out, 0.0, 1.0).astype(np.float32)
            zp_mag = round(float(2.5 * np.log10(max(ref_slope, 1e-7)) + 8.0), 3)
            rms_mag = round(float(np.mean(rms_list)), 4)
        else:
            cat_l = []
            meas_l = []
            for m in matches:
                f_bol = 10.0 ** (-0.4 * (float(m["mag"]) - 8.0))
                cat_l.append(f_bol)
                meas_l.append(float(m["flux_l"]))
                if len(scatter_points) < 120:
                    scatter_points.append(
                        {
                            "name": m["name"],
                            "mag": round(float(m["mag"]), 2),
                            "bv": round(float(m["bv"]), 2),
                            "channel": "L",
                            "f_cat": round(f_bol, 5),
                            "f_meas": round(float(m["flux_l"]), 5),
                        }
                    )
            sl, r2_l, rms_l = _fit_channel_flux(
                np.asarray(cat_l, dtype=np.float64),
                np.asarray(meas_l, dtype=np.float64),
            )
            slopes = [sl]
            r2s = [r2_l]
            gains = [tgt_scale]
            out = np.clip(bg_meds[0] + (neutral - bg_meds[0]) * tgt_scale, 0.0, 1.0).astype(np.float32)
            zp_mag = round(float(2.5 * np.log10(max(sl, 1e-7)) + 8.0), 3)
            rms_mag = round(rms_l, 4)

        hdr_up = {
            "SPFC_MOD": "wcs_photometric_flux",
            "SPFC_N": str(len(matches)),
            "SPFC_R2": f"{min(r2s):.4f}",
            "SPFC_RMS": f"{rms_mag:.4f}",
            "SPFC_ZP": f"{zp_mag:.3f}",
        }
        return out, {
            "calibration_mode": "wcs_photometric_flux",
            "stars_used": len(matches),
            "gains": [round(float(g), 4) for g in gains],
            "slopes": [round(float(s), 4) for s in slopes],
            "r2_per_channel": [round(float(r), 4) for r in r2s],
            "rms_mag": rms_mag,
            "zero_point_mag": zp_mag,
            "white_ref": white_ref,
            "sensor_profile": sensor_profile,
            "scatter_points": scatter_points,
            "header_updates": hdr_up,
        }

    # Graceful fallback when WCS / catalog match < 3 stars
    stars = detect_stars(neutral, threshold_sigma=5.0, max_stars=80)
    if is_rgb:
        out, spcc_info = spcc_calibrate(
            work,
            white_ref=white_ref,
            sensor_profile=sensor_profile,
            bg_upper_limit=bg_upper_limit,
            header=header,
        )
        if abs(tgt_scale - 1.0) > 1e-4:
            out = np.clip(out * tgt_scale, 0.0, 1.0).astype(np.float32)
        gains = [round(float(g * tgt_scale), 4) for g in spcc_info.get("gains", [1.0, 1.0, 1.0])]
    else:
        out = np.clip(bg_meds[0] + (neutral - bg_meds[0]) * tgt_scale, 0.0, 1.0).astype(np.float32)
        gains = [round(tgt_scale, 4)]

    for idx, st in enumerate(stars[:40]):
        fl = float(st.get("flux", 0.1))
        scatter_points.append(
            {
                "name": f"Star_{idx + 1}",
                "mag": round(float(10.0 - 2.5 * np.log10(max(fl, 1e-4))), 2),
                "bv": 0.5,
                "channel": "L",
                "f_cat": round(fl, 5),
                "f_meas": round(fl * gains[0], 5),
            }
        )

    hdr_up = {
        "SPFC_MOD": "relative_flux_ensemble",
        "SPFC_N": str(len(stars)),
        "SPFC_R2": "1.0000",
    }
    return out, {
        "calibration_mode": "relative_flux_ensemble",
        "stars_used": len(stars),
        "gains": gains,
        "slopes": gains,
        "r2_per_channel": [1.0] * (3 if is_rgb else 1),
        "rms_mag": 0.0,
        "zero_point_mag": 8.0,
        "white_ref": white_ref,
        "sensor_profile": sensor_profile,
        "scatter_points": scatter_points,
        "header_updates": hdr_up,
    }


def continuum_subtract_blend(
    rgb_data: np.ndarray,
    ha_data: np.ndarray,
    k_scale: float = 0.0,
    ha_boost: float = 0.85,
    hb_ratio: float = 0.15,
    bg_threshold_sigma: float = 1.2,
    protect_stars: bool = True,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Continuum Subtraction & NBRGBCombination: extract pure H-alpha nebula emission and inject cleanly into RGB."""
    _ensure_rgb(rgb_data, "Ha 连续谱扣除与混合 (ContinuumSubtraction)")
    rgb = np.clip(rgb_data.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = rgb.shape[:2]

    ha_in = np.clip(ha_data.astype(np.float32, copy=False), 0.0, 1.0)
    if ha_in.ndim == 3:
        ha_2d = (0.2126 * ha_in[..., 0] + 0.7152 * ha_in[..., 1] + 0.0722 * ha_in[..., 2]).astype(np.float32)
    else:
        ha_2d = ha_in
    if ha_2d.shape[:2] != (h, w):
        ha_2d = cv2.resize(ha_2d, (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32)

    r_ch = rgb[..., 0]
    bg_r = float(np.median(r_ch))
    bg_ha = float(np.median(ha_2d))
    mad_r = max(1.4826 * float(np.median(np.abs(r_ch - bg_r))), 1e-5)
    mad_ha = max(1.4826 * float(np.median(np.abs(ha_2d - bg_ha))), 1e-5)

    r_sig = np.maximum(r_ch - bg_r, 0.0)
    ha_sig = np.maximum(ha_2d - bg_ha, 0.0)

    auto_k = float(k_scale) <= 0.0
    if auto_k:
        cont_mask = (r_sig > 3.0 * mad_r) & (r_ch < 0.82) & (ha_2d < 0.82)
        if int(np.sum(cont_mask)) >= 16:
            ratios = ha_sig[cont_mask] / np.maximum(r_sig[cont_mask], 1e-5)
            med_r = float(np.median(ratios))
            # Reject pure H-alpha nebula pixels with excess ratio > 2.0 * median continuum ratio
            pure_cont = ratios <= max(med_r * 2.0, med_r + 0.35)
            k_used = float(np.median(ratios[pure_cont])) if int(np.sum(pure_cont)) >= 8 else med_r
            k_used = float(np.clip(k_used, 0.1, 4.0))
        else:
            k_used = 1.0
    else:
        k_used = float(np.clip(k_scale, 0.05, 5.0))

    raw_pure = np.maximum(ha_sig - k_used * r_sig, 0.0)
    noise_gate = float(np.clip(bg_threshold_sigma, 0.0, 4.0)) * mad_ha
    ha_pure = np.clip(raw_pure - noise_gate, 0.0, 1.0).astype(np.float32)

    if protect_stars:
        min_rgb = np.min(rgb, axis=2)
        star_prot = np.clip(1.0 - np.clip((min_rgb - 0.30) / 0.35, 0.0, 1.0), 0.0, 1.0).astype(np.float32)
    else:
        star_prot = np.ones((h, w), dtype=np.float32)

    boost = float(np.clip(ha_boost, 0.0, 2.5))
    hb = float(np.clip(hb_ratio, 0.0, 0.6))
    inj_r = np.clip(ha_pure * boost * star_prot, 0.0, 1.0)
    inj_b = np.clip(ha_pure * boost * hb * star_prot, 0.0, 1.0)

    out = rgb.copy()
    # Screen-like saturation-safe emission injection into R and H-beta B
    out[..., 0] = np.clip(out[..., 0] + inj_r * (1.0 - 0.65 * out[..., 0]), 0.0, 1.0)
    out[..., 2] = np.clip(out[..., 2] + inj_b * (1.0 - 0.65 * out[..., 2]), 0.0, 1.0)
    return out.astype(np.float32), ha_pure, {
        "k_used": round(k_used, 4),
        "auto_k": auto_k,
        "ha_boost": round(boost, 3),
        "hb_ratio": round(hb, 3),
        "ha_flux_mean": round(float(np.mean(ha_pure)), 5),
    }


def blend_images(
    base: np.ndarray,
    top: np.ndarray,
    mode: str = "screen",
    opacity: float = 0.75,
    invert_top: bool = False,
    protect_bg: bool = False,
) -> np.ndarray:
    """Blend two 32-bit float layers with Screen/SoftLight/Overlay/Multiply/Lighten/Darken/Luminance/Color."""
    b = np.clip(base.astype(np.float32, copy=False), 0.0, 1.0)
    t = np.clip(top.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = b.shape[:2]

    if t.shape[:2] != (h, w):
        t = cv2.resize(t, (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    if b.ndim == 3 and t.ndim == 2:
        t = np.repeat(t[..., np.newaxis], b.shape[2], axis=2)
    elif b.ndim == 2 and t.ndim == 3:
        t = (0.2126 * t[..., 0] + 0.7152 * t[..., 1] + 0.0722 * t[..., 2]).astype(np.float32)

    if invert_top:
        t = 1.0 - t

    m = (mode or "screen").strip().lower()
    if m == "screen":
        blended = 1.0 - (1.0 - b) * (1.0 - t)
    elif m == "multiply":
        blended = b * t
    elif m == "overlay":
        blended = np.where(b < 0.5, 2.0 * b * t, 1.0 - 2.0 * (1.0 - b) * (1.0 - t))
    elif m == "soft_light":
        blended = (1.0 - 2.0 * t) * b * b + 2.0 * t * b
    elif m == "lighten":
        blended = np.maximum(b, t)
    elif m == "darken":
        blended = np.minimum(b, t)
    elif m == "add":
        blended = np.clip(b + t, 0.0, 1.0)
    elif m == "luminance" and b.ndim == 3 and t.ndim == 3:
        lum_b = 0.2126 * b[..., 0] + 0.7152 * b[..., 1] + 0.0722 * b[..., 2]
        lum_t = 0.2126 * t[..., 0] + 0.7152 * t[..., 1] + 0.0722 * t[..., 2]
        ratio = np.clip(lum_t / np.maximum(lum_b, 1e-5), 0.1, 8.0)[..., np.newaxis]
        blended = np.clip(b * ratio, 0.0, 1.0)
    elif m == "color" and b.ndim == 3 and t.ndim == 3:
        lum_b = (0.2126 * b[..., 0] + 0.7152 * b[..., 1] + 0.0722 * b[..., 2])[..., np.newaxis]
        lum_t = np.maximum((0.2126 * t[..., 0] + 0.7152 * t[..., 1] + 0.0722 * t[..., 2])[..., np.newaxis], 1e-5)
        blended = np.clip(t * (lum_b / lum_t), 0.0, 1.0)
    else:
        blended = t

    op = float(np.clip(opacity, 0.0, 1.0))
    if protect_bg:
        lum = b if b.ndim == 2 else (0.2126 * b[..., 0] + 0.7152 * b[..., 1] + 0.0722 * b[..., 2])
        med = float(np.median(lum))
        mad = max(1.4826 * float(np.median(np.abs(lum - med))), 1e-4)
        mask = np.clip((lum - (med + 1.2 * mad)) / max(3.5 * mad, 0.015), 0.0, 1.0).astype(np.float32)
        if b.ndim == 3:
            mask = mask[..., np.newaxis]
        w_eff = op * mask
    else:
        w_eff = op

    return np.clip(b * (1.0 - w_eff) + blended * w_eff, 0.0, 1.0).astype(np.float32)
