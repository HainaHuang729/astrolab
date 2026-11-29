"""Non-linear stretching and contrast algorithms: Histogram, Curves, Arcsinh, GHS, HDRMT, LHE."""

from __future__ import annotations

import cv2
import numpy as np
from scipy.interpolate import PchipInterpolator

from backend.engine.denoise_sharpen import atrous_b3_decompose
from backend.engine.stf import mtf


def histogram_transform(
    data: np.ndarray,
    shadows: float = 0.0,
    midtones: float = 0.5,
    highlights: float = 1.0,
    channel: str = "RGB",
) -> np.ndarray:
    """Apply permanent Shadows/Midtones/Highlights transformation via MTF."""
    c0 = float(np.clip(shadows, 0.0, 0.999))
    c1 = float(np.clip(highlights, c0 + 1e-4, 1.0))
    m = float(np.clip(midtones, 0.0005, 0.9995))

    def _xform(arr: np.ndarray) -> np.ndarray:
        norm = np.clip((arr - c0) / (c1 - c0), 0.0, 1.0)
        return mtf(m, norm)

    if data.ndim == 2 or channel.upper() == "RGB":
        return _xform(data)

    ch_idx = {"R": 0, "G": 1, "B": 2}.get(channel.upper())
    if ch_idx is None:
        return _xform(data)
    out = data.copy()
    out[..., ch_idx] = _xform(data[..., ch_idx])
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def curves_transform(
    data: np.ndarray,
    points: list[list[float]] | list[tuple[float, float]],
    channel: str = "RGB",
) -> np.ndarray:
    """Apply smooth PCHIP spline curve transformation on RGB, R, G, B, L, or S."""
    if len(points) < 2:
        raise ValueError("曲线至少需要 2 个控制点")
    pts = sorted([(float(x), float(y)) for x, y in points], key=lambda p: p[0])
    # Deduplicate monotonic x values cleanly
    dedup_x: list[float] = []
    dedup_y: list[float] = []
    for x, y in pts:
        xc = float(np.clip(x, 0.0, 1.0))
        yc = float(np.clip(y, 0.0, 1.0))
        if dedup_x and xc <= dedup_x[-1] + 1e-5:
            dedup_y[-1] = yc
        else:
            dedup_x.append(xc)
            dedup_y.append(yc)
    if len(dedup_x) < 2:
        return data.copy()

    interp = PchipInterpolator(np.asarray(dedup_x), np.asarray(dedup_y), extrapolate=True)
    lut = np.clip(interp(np.linspace(0.0, 1.0, 4096)), 0.0, 1.0).astype(np.float32)

    def _eval_lut(arr: np.ndarray) -> np.ndarray:
        idx = np.clip(arr * 4095.0, 0.0, 4095.0)
        lo = np.floor(idx).astype(np.int32)
        hi = np.minimum(lo + 1, 4095)
        frac = idx - lo
        return lut[lo] * (1.0 - frac) + lut[hi] * frac

    ch = channel.upper()
    if data.ndim == 2 or ch == "RGB":
        return np.clip(_eval_lut(data), 0.0, 1.0).astype(np.float32)

    if ch in ("R", "G", "B"):
        idx = {"R": 0, "G": 1, "B": 2}[ch]
        out = data.copy()
        out[..., idx] = _eval_lut(data[..., idx])
        return np.clip(out, 0.0, 1.0).astype(np.float32)

    if ch == "L":
        lum = 0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]
        lum_new = _eval_lut(lum)
        ratio = np.where(lum > 1e-6, lum_new / np.maximum(lum, 1e-6), 0.0)
        return np.clip(data * ratio[..., np.newaxis], 0.0, 1.0).astype(np.float32)

    if ch == "S":
        hsv = cv2.cvtColor(data, cv2.COLOR_RGB2HSV)
        hsv[..., 1] = np.clip(_eval_lut(hsv[..., 1]), 0.0, 1.0)
        rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
        return np.clip(rgb, 0.0, 1.0).astype(np.float32)

    return np.clip(_eval_lut(data), 0.0, 1.0).astype(np.float32)


def arcsinh_stretch(
    data: np.ndarray,
    stretch_factor: float = 20.0,
    black_point: float = 0.0,
    human_luminance: bool = True,
) -> np.ndarray:
    """Color-preserving Lupton/PixInsight Arcsinh stretch."""
    beta = max(0.01, float(stretch_factor))
    bp = float(np.clip(black_point, 0.0, 0.99))
    work = np.clip((data - bp) / max(1.0 - bp, 1e-6), 0.0, 1.0)

    denom_norm = float(np.arcsinh(beta))
    if work.ndim == 2:
        return np.clip(np.arcsinh(beta * work) / denom_norm, 0.0, 1.0).astype(np.float32)

    if human_luminance:
        lum = 0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2]
    else:
        lum = np.mean(work, axis=2)

    scale = np.where(
        lum > 1e-7,
        np.arcsinh(beta * lum) / (np.maximum(lum, 1e-7) * denom_norm),
        beta / denom_norm,
    )
    out = work * scale[..., np.newaxis]
    # Soft-preserve highlights where max channel exceeds 1.0 without distorting hue
    max_c = np.max(out, axis=2)
    overflow = max_c > 1.0
    if np.any(overflow):
        out[overflow] = out[overflow] / max_c[overflow][..., np.newaxis]
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def ghs_stretch(
    data: np.ndarray,
    D: float = 2.0,
    b: float = 1.0,
    SP: float = 0.1,
    LP: float = 0.0,
    HP: float = 1.0,
) -> np.ndarray:
    """Generalized Hyperbolic Stretch (GHS) with shadow/highlight protection points."""
    d_val = float(D)
    b_val = float(b)
    if abs(d_val) < 1e-6:
        return np.clip(data, 0.0, 1.0).astype(np.float32)

    sp = float(np.clip(SP, 0.0, 1.0))
    lp = float(np.clip(LP, 0.0, sp))
    hp = float(np.clip(HP, sp, 1.0))

    # Build piecewise continuous hyperbolic curve and evaluate via fast 4096-entry LUT
    x = np.linspace(0.0, 1.0, 4096, dtype=np.float64)

    def _eval_ghs_raw(t: np.ndarray) -> np.ndarray:
        if abs(b_val) < 1e-4:
            # Exponential limit when b -> 0
            a1 = 1.0
            q_lp = np.exp(-d_val * (sp - lp))
            q_sp = 1.0
            q_hp = np.exp(-d_val * (hp - sp))
            slope_lp = d_val * q_lp
            slope_hp = d_val * q_hp
            y = np.empty_like(t)
            m_lo = t < lp
            m_mid1 = (t >= lp) & (t < sp)
            m_mid2 = (t >= sp) & (t <= hp)
            m_hi = t > hp
            y[m_mid1] = (1.0 - np.exp(-d_val * (sp - t[m_mid1]))) * -1.0
            y[m_mid2] = 1.0 - np.exp(-d_val * (t[m_mid2] - sp))
            y_lp = -(1.0 - q_lp)
            y_hp = 1.0 - q_hp
            y[m_lo] = y_lp + slope_lp * (t[m_lo] - lp)
            y[m_hi] = y_hp + slope_hp * (t[m_hi] - hp)
            _ = a1, q_sp
            return y

        # General hyperbolic case: f(u) = (1 + b*D*u)^(-1/b)
        if b_val < 0:
            b_eff = max(-0.95, b_val)
            # Symmetric bounded form for negative b
            k = -b_eff * d_val
            def phi_pos(u: np.ndarray) -> np.ndarray:
                base = np.maximum(1.0 + k * u, 1e-6)
                return (1.0 - np.power(base, 1.0 / b_eff)) / max(d_val, 1e-6)
            y_lp = -phi_pos(np.array([sp - lp]))[0]
            y_hp = phi_pos(np.array([hp - sp]))[0]
            slope_lp = np.power(max(1.0 + k * (sp - lp), 1e-6), 1.0 / b_eff - 1.0)
            slope_hp = np.power(max(1.0 + k * (hp - sp), 1e-6), 1.0 / b_eff - 1.0)
        else:
            def phi_pos(u: np.ndarray) -> np.ndarray:
                base = np.maximum(1.0 + b_val * d_val * u, 1e-6)
                return (1.0 - np.power(base, -1.0 / b_val)) / max(b_val * d_val, 1e-6) * b_val
            y_lp = -phi_pos(np.array([sp - lp]))[0]
            y_hp = phi_pos(np.array([hp - sp]))[0]
            slope_lp = np.power(max(1.0 + b_val * d_val * (sp - lp), 1e-6), -1.0 / b_val - 1.0)
            slope_hp = np.power(max(1.0 + b_val * d_val * (hp - sp), 1e-6), -1.0 / b_val - 1.0)

        y = np.empty_like(t)
        m_lo = t < lp
        m_mid1 = (t >= lp) & (t < sp)
        m_mid2 = (t >= sp) & (t <= hp)
        m_hi = t > hp
        y[m_mid1] = -phi_pos(sp - t[m_mid1])
        y[m_mid2] = phi_pos(t[m_mid2] - sp)
        y[m_lo] = y_lp + slope_lp * (t[m_lo] - lp)
        y[m_hi] = y_hp + slope_hp * (t[m_hi] - hp)
        return y

    raw_curve = _eval_ghs_raw(x)
    lo_y, hi_y = float(raw_curve[0]), float(raw_curve[-1])
    lut = ((raw_curve - lo_y) / max(hi_y - lo_y, 1e-9)).astype(np.float32)

    idx = np.clip(data * 4095.0, 0.0, 4095.0)
    lo = np.floor(idx).astype(np.int32)
    hi = np.minimum(lo + 1, 4095)
    frac = idx - lo
    return np.clip(lut[lo] * (1.0 - frac) + lut[hi] * frac, 0.0, 1.0).astype(np.float32)


def hdrmt(
    data: np.ndarray,
    n_layers: int = 6,
    iterations: int = 1,
    lightness_only: bool = True,
    amount: float = 0.65,
) -> np.ndarray:
    """HDR Multiscale Transform: compress coarse dynamic range to reveal core nebula structures."""
    layers = max(3, min(8, int(n_layers)))
    iters = max(1, min(4, int(iterations)))
    amt = float(np.clip(amount, 0.0, 1.0))

    def _compress_plane(plane: np.ndarray) -> np.ndarray:
        cur = plane.copy()
        for _ in range(iters):
            details, residual = atrous_b3_decompose(cur, n_layers=layers)
            # Attenuate large-scale bright core smoothly while keeping fine detail intact
            compressed = np.sqrt(np.clip(residual, 0.0, 1.0)) * 0.85 + residual * 0.15
            for j, w in enumerate(details):
                scale_att = 1.0 - 0.35 * (j / max(1, layers - 1))
                compressed += w * scale_att
            cur = np.clip(cur * (1.0 - amt) + compressed * amt, 0.0, 1.0).astype(np.float32)
        return cur

    if data.ndim == 2:
        return _compress_plane(data)

    if lightness_only:
        lum = 0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]
        lum_c = _compress_plane(lum.astype(np.float32))
        ratio = np.where(lum > 1e-5, lum_c / np.maximum(lum, 1e-5), 1.0)
        ratio = np.clip(ratio, 0.2, 3.5)
        return np.clip(data * ratio[..., np.newaxis], 0.0, 1.0).astype(np.float32)

    out = np.empty_like(data, dtype=np.float32)
    for c in range(3):
        out[..., c] = _compress_plane(data[..., c])
    return out


def local_histogram_equalization(
    data: np.ndarray,
    kernel_radius: int = 64,
    contrast_limit: float = 2.0,
    amount: float = 0.45,
) -> np.ndarray:
    """Local Histogram Equalization (CLAHE) on luminance preserving chromaticity."""
    h, w = data.shape[:2]
    tile_w = max(2, min(32, w // max(16, int(kernel_radius))))
    tile_h = max(2, min(32, h // max(16, int(kernel_radius))))
    clahe = cv2.createCLAHE(
        clipLimit=max(1.0, float(contrast_limit)),
        tileGridSize=(tile_w, tile_h),
    )
    amt = float(np.clip(amount, 0.0, 1.0))

    if data.ndim == 2:
        u16 = np.clip(data * 65535.0 + 0.5, 0, 65535).astype(np.uint16)
        eq = clahe.apply(u16).astype(np.float32) / 65535.0
        return np.clip(data * (1.0 - amt) + eq * amt, 0.0, 1.0).astype(np.float32)

    lum = 0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]
    u16 = np.clip(lum * 65535.0 + 0.5, 0, 65535).astype(np.uint16)
    eq = clahe.apply(u16).astype(np.float32) / 65535.0
    lum_new = lum * (1.0 - amt) + eq * amt
    ratio = np.where(lum > 1e-5, lum_new / np.maximum(lum, 1e-5), 1.0)
    ratio = np.clip(ratio, 0.2, 3.0)
    return np.clip(data * ratio[..., np.newaxis], 0.0, 1.0).astype(np.float32)


def mas_stretch(
    data: np.ndarray,
    target_bg: float = 0.20,
    aggressiveness: float = 0.65,
    highlight_protect: float = 0.75,
    color_preserve: float = 0.80,
) -> np.ndarray:
    """MultiscaleAdaptiveStretch (MAS): adaptive hyperbolic stretch + multiscale highlight protection."""
    t_bg = float(np.clip(target_bg, 0.05, 0.45))
    agg = float(np.clip(aggressiveness, 0.1, 1.0))
    hp = float(np.clip(highlight_protect, 0.0, 1.0))
    cp = float(np.clip(color_preserve, 0.0, 1.0))

    lum = (
        data.astype(np.float32, copy=False)
        if data.ndim == 2
        else (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]).astype(np.float32)
    )
    med = float(np.median(lum))
    mad = max(float(np.median(np.abs(lum - med))) * 1.4826, 1e-5)
    c0 = max(0.0, min(0.8, med - 2.6 * mad))
    norm_lum = np.clip((lum - c0) / max(1.0 - c0, 1e-5), 0.0, 1.0)

    # Solve adaptive stretch strength to lift median toward target_bg
    med_n = max(float(np.median(norm_lum)), 1e-4)
    d_val = float(np.clip((t_bg / med_n) * (0.6 + 0.9 * agg), 0.5, 10.0))
    b_val = 1.0 + 2.5 * agg
    sp = min(0.5, med_n * 1.2)
    stretched_lum = ghs_stretch(norm_lum, D=d_val, b=b_val, SP=sp, LP=0.0, HP=1.0)

    # Multiscale highlight protection using 5-layer a trous compression on coarse scales
    if hp > 0.02:
        details, residual = atrous_b3_decompose(stretched_lum, n_layers=5)
        comp_res = residual / (1.0 + 0.6 * hp * np.maximum(residual - 0.5, 0.0))
        rebuilt = comp_res
        for j, w_plane in enumerate(details):
            # Preserve fine/medium details (layers 0..2), gently tame broad halos (3..4)
            att = 1.0 - (0.25 * hp if j >= 3 else 0.0)
            rebuilt += w_plane * att
        stretched_lum = np.clip(rebuilt, 0.0, 1.0).astype(np.float32)

    if data.ndim == 2:
        return stretched_lum

    # Blend luminance-ratio color-preserving stretch with per-channel GHS stretch
    norm_rgb = np.clip((data - c0) / max(1.0 - c0, 1e-5), 0.0, 1.0)
    ratio = stretched_lum / np.maximum(norm_lum, 1e-5)
    ratio = np.where(norm_lum > 1e-5, np.clip(ratio, 0.0, 35.0), 0.0)
    lum_rgb = np.clip(norm_rgb * ratio[..., np.newaxis], 0.0, 1.0)

    # Soft chroma clamp when channels saturate
    max_c = np.max(lum_rgb, axis=2)
    over = max_c > 1.0
    if np.any(over):
        lum_rgb[over] = lum_rgb[over] / max_c[over][..., np.newaxis]

    if cp >= 0.999:
        return lum_rgb.astype(np.float32)

    ch_rgb = ghs_stretch(norm_rgb, D=d_val, b=b_val, SP=sp, LP=0.0, HP=1.0)
    return np.clip(lum_rgb * cp + ch_rgb * (1.0 - cp), 0.0, 1.0).astype(np.float32)


def masked_stretch(
    data: np.ndarray,
    target_bg: float = 0.125,
    iterations: int = 12,
    clip_fraction: float = 0.0005,
) -> np.ndarray:
    """PixInsight MaskedStretch: iterative gentle MTF stretch using inverse-luminance star protection."""
    t_bg = float(np.clip(target_bg, 0.05, 0.40))
    n_iter = max(2, min(40, int(iterations)))
    clip_f = float(np.clip(clip_fraction, 0.0, 0.05))

    work = np.clip(data.astype(np.float32, copy=True), 0.0, 1.0)
    lum0 = (
        work
        if work.ndim == 2
        else (0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2])
    )
    if clip_f > 0.0:
        c0 = float(np.percentile(lum0, clip_f * 100.0))
        work = np.clip((work - c0) / max(1.0 - c0, 1e-5), 0.0, 1.0)

    for _ in range(n_iter):
        lum = (
            work
            if work.ndim == 2
            else (0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2])
        )
        med = max(float(np.median(lum)), 1e-5)
        if med >= t_bg * 0.99:
            break
        # Incremental per-iteration target fraction
        step_target = min(t_bg, med + (t_bg - med) * (1.8 / n_iter))
        denom = med + step_target - 2.0 * med * step_target
        m = (med * (1.0 - step_target)) / max(abs(denom), 1e-6)
        m = float(np.clip(m, 0.01, 0.499))

        stretched = mtf(m, work)
        prot_mask = np.power(np.clip(1.0 - lum, 0.0, 1.0), 1.4).astype(np.float32)
        if work.ndim == 3:
            prot_mask = prot_mask[..., np.newaxis]
        work = np.clip(work * (1.0 - prot_mask) + stretched * prot_mask, 0.0, 1.0).astype(
            np.float32
        )

    return work


def exponential_transformation(
    data: np.ndarray,
    mode: str = "pip",
    order: float = 1.5,
    lightness_mask: bool = True,
) -> np.ndarray:
    """PixInsight ExponentialTransformation (PIP / SMI) for enhancing faint outer nebulae/halos."""
    x = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    ord_f = float(np.clip(order, 0.5, 6.0))
    m_norm = mode.lower()

    pip_x = 1.0 - np.power(np.clip(1.0 - x, 0.0, 1.0), ord_f)
    if m_norm == "smi":
        # Screen/Mask Interpolation: lifts faint dusty halos softly while keeping highlights unclipped
        y = 1.0 - (1.0 - x) * (1.0 - pip_x * (1.0 - x))
    else:
        y = pip_x

    if lightness_mask:
        lum = (
            x
            if x.ndim == 2
            else (0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]).astype(np.float32)
        )
        w = lum[..., np.newaxis] if x.ndim == 3 else lum
        out = x * w + y * (1.0 - w)
    else:
        out = y

    return np.clip(out, 0.0, 1.0).astype(np.float32)
