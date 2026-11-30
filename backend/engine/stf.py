"""ScreenTransferFunction (STF), Midtones Transfer Function (MTF), histogram, and preview rendering."""

from __future__ import annotations

import io
from typing import Any

import cv2
import numpy as np
from PIL import Image


def mtf(m: float, x: np.ndarray | float) -> np.ndarray:
    """PixInsight Midtones Transfer Function MTF(m, x).

    Maps x in [0, 1] -> [0, 1] with MTF(m, m) == 0.5.
    """
    arr = np.asarray(x, dtype=np.float32)
    m_f = float(m)
    if m_f <= 0.0:
        return np.where(arr <= 0.0, 0.0, 1.0).astype(np.float32)
    if m_f >= 1.0:
        return np.where(arr >= 1.0, 1.0, 0.0).astype(np.float32)
    if abs(m_f - 0.5) < 1e-7:
        return np.clip(arr, 0.0, 1.0).astype(np.float32)

    denom = (2.0 * m_f - 1.0) * arr - m_f
    safe_denom = np.where(np.abs(denom) < 1e-12, 1.0, denom)
    res = ((m_f - 1.0) * arr) / safe_denom
    res = np.where(arr <= 0.0, 0.0, res)
    res = np.where(arr >= 1.0, 1.0, res)
    res = np.where(np.abs(arr - m_f) < 1e-7, 0.5, res)
    return np.clip(res, 0.0, 1.0).astype(np.float32)


def _channel_median_mad(ch: np.ndarray) -> tuple[float, float]:
    """Compute median and normalized MAD (1.4826 * median(|x - med|)) efficiently."""
    h, w = ch.shape
    step = max(1, min(h, w) // 512)
    sample = ch[::step, ::step]
    med = float(np.median(sample))
    mad = float(np.median(np.abs(sample - med))) * 1.4826
    return med, max(mad, 1e-6)


def compute_auto_stf(
    data: np.ndarray,
    linked: bool = True,
    shadows_clipping: float = -2.8,
    target_bg: float = 0.25,
) -> dict[str, list[float]]:
    """Compute PixInsight-style Auto-STF shadows, midtones, and highlights per channel."""
    if data.ndim == 2:
        channels = [data]
    else:
        channels = [data[..., c] for c in range(data.shape[2])]

    meds_mads = [_channel_median_mad(c) for c in channels]

    if linked and len(channels) > 1:
        avg_med = sum(m for m, _ in meds_mads) / len(meds_mads)
        avg_mad = sum(s for _, s in meds_mads) / len(meds_mads)
        meds_mads = [(avg_med, avg_mad)] * len(channels)

    shadows: list[float] = []
    midtones: list[float] = []
    highlights: list[float] = []

    for med, mad in meds_mads:
        c0 = max(0.0, min(0.99, med + shadows_clipping * mad))
        # Solve MTF(m, (med - c0) / (1 - c0)) == target_bg
        # Formula: m = ((1 - t) * x) / (1 - 2*t*x + (t - 1)*x) -> simplified:
        # m = x * (1 - t) / (x + t - 2 * x * t)
        x = max(1e-6, min(0.999, (med - c0) / max(1.0 - c0, 1e-6)))
        t = target_bg
        denom = x + t - 2.0 * x * t
        m = (x * (1.0 - t)) / denom if abs(denom) > 1e-9 else 0.5
        m = float(max(0.0005, min(0.9995, m)))
        shadows.append(round(c0, 6))
        midtones.append(round(m, 6))
        highlights.append(1.0)

    if len(channels) == 1:
        shadows = shadows * 3
        midtones = midtones * 3
        highlights = highlights * 3

    return {"shadows": shadows, "midtones": midtones, "highlights": highlights}


def apply_stf_params(data: np.ndarray, params: dict[str, list[float]]) -> np.ndarray:
    """Apply STF parameters (shadows, midtones, highlights) to mono or RGB image."""
    sh = params.get("shadows", [0.0, 0.0, 0.0])
    mt = params.get("midtones", [0.5, 0.5, 0.5])
    hi = params.get("highlights", [1.0, 1.0, 1.0])

    if data.ndim == 2:
        c0, m, c1 = float(sh[0]), float(mt[0]), float(hi[0])
        span = max(c1 - c0, 1e-6)
        norm = np.clip((data - c0) / span, 0.0, 1.0)
        return mtf(m, norm)

    out = np.empty_like(data, dtype=np.float32)
    for c in range(data.shape[2]):
        c0 = float(sh[c]) if c < len(sh) else float(sh[0])
        m = float(mt[c]) if c < len(mt) else float(mt[0])
        c1 = float(hi[c]) if c < len(hi) else float(hi[0])
        span = max(c1 - c0, 1e-6)
        norm = np.clip((data[..., c] - c0) / span, 0.0, 1.0)
        out[..., c] = mtf(m, norm)
    return out


def inverse_mtf(m: float, y: np.ndarray | float) -> np.ndarray:
    """Exact analytic inverse of MTF(m, x): satisfies inverse_mtf(m, mtf(m, x)) == x for m in (0, 1)."""
    return mtf(1.0 - float(m), y)


def compute_invertible_prestretch_params(
    data: np.ndarray,
    target_bg: float = 0.22,
    linked: bool = True,
) -> dict[str, list[float]]:
    """Compute lossless zero-clipping MTF pre-stretch parameters (shadows=0, highlights=1)."""
    if data.ndim == 2:
        channels = [data]
    else:
        channels = [data[..., c] for c in range(data.shape[2])]

    meds = [float(np.clip(_channel_median_mad(c)[0], 1e-5, 0.95)) for c in channels]
    if linked and len(meds) > 1:
        avg_med = sum(meds) / len(meds)
        meds = [avg_med] * len(meds)

    t = float(np.clip(target_bg, 0.05, 0.45))
    midtones: list[float] = []
    for med in meds:
        denom = med + t - 2.0 * med * t
        m = (med * (1.0 - t)) / denom if abs(denom) > 1e-9 else 0.5
        midtones.append(round(float(max(0.001, min(0.999, m))), 6))

    if len(channels) == 1:
        midtones = midtones * 3

    return {
        "shadows": [0.0, 0.0, 0.0],
        "midtones": midtones,
        "highlights": [1.0, 1.0, 1.0],
    }


def inverse_stf_params(stretched: np.ndarray, params: dict[str, list[float]]) -> np.ndarray:
    """Invert apply_stf_params back to linear float32 space."""
    sh = params.get("shadows", [0.0, 0.0, 0.0])
    mt = params.get("midtones", [0.5, 0.5, 0.5])
    hi = params.get("highlights", [1.0, 1.0, 1.0])

    if stretched.ndim == 2:
        c0, m, c1 = float(sh[0]), float(mt[0]), float(hi[0])
        span = max(c1 - c0, 1e-6)
        lin = inverse_mtf(m, stretched)
        return np.clip(c0 + lin * span, 0.0, 1.0).astype(np.float32)

    out = np.empty_like(stretched, dtype=np.float32)
    for c in range(stretched.shape[2]):
        c0 = float(sh[c]) if c < len(sh) else float(sh[0])
        m = float(mt[c]) if c < len(mt) else float(mt[0])
        c1 = float(hi[c]) if c < len(hi) else float(hi[0])
        span = max(c1 - c0, 1e-6)
        lin = inverse_mtf(m, stretched[..., c])
        out[..., c] = np.clip(c0 + lin * span, 0.0, 1.0)
    return out


def compute_histogram(
    data: np.ndarray,
    bins: int = 256,
    x_min: float = 0.0,
    x_max: float = 1.0,
) -> dict[str, Any]:
    """Compute per-channel histogram counts and statistical summary (fast strided sampling on >2MP frames)."""
    lo = float(np.clip(x_min, 0.0, 0.999))
    hi = float(np.clip(x_max, lo + 1e-4, 1.0))
    result: dict[str, Any] = {"bins": bins, "x_min": lo, "x_max": hi, "channels": {}, "stats": {}}
    h, w = data.shape[:2]
    step = max(1, min(h, w) // 1024) if (h * w > 2_000_000) else 1
    work = data[::step, ::step] if step > 1 else data

    if work.ndim == 2:
        items = [("L", work)]
    else:
        lum = (0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2]).astype(
            np.float32
        )
        items = [("R", work[..., 0]), ("G", work[..., 1]), ("B", work[..., 2]), ("L", lum)]

    for name, ch in items:
        hist, _ = np.histogram(ch, bins=bins, range=(lo, hi))
        med, mad = _channel_median_mad(ch)
        result["channels"][name] = hist.tolist()
        result["stats"][name] = {
            "min": round(float(np.min(ch)), 6),
            "max": round(float(np.max(ch)), 6),
            "mean": round(float(np.mean(ch)), 6),
            "median": round(med, 6),
            "mad": round(mad, 6),
            "std": round(float(np.std(ch)), 6),
            "clipped_low_pct": round(float(np.mean(ch <= 1e-6) * 100.0), 3),
            "clipped_high_pct": round(float(np.mean(ch >= 1.0 - 1e-6) * 100.0), 3),
        }
    return result


def render_preview_png(
    data: np.ndarray,
    stf_enabled: bool = True,
    stf_params: dict[str, list[float]] | None = None,
    mask_data: np.ndarray | None = None,
    show_mask_overlay: bool = False,
    max_dim: int = 1600,
) -> bytes:
    """Render an 8-bit PNG preview with optional STF and mask overlay."""
    h, w = data.shape[:2]
    work = data
    mask_work = mask_data

    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))
        work = cv2.resize(work, (new_w, new_h), interpolation=cv2.INTER_AREA)
        if mask_work is not None:
            mask_work = cv2.resize(mask_work, (new_w, new_h), interpolation=cv2.INTER_AREA)

    if stf_enabled:
        params = stf_params or compute_auto_stf(work, linked=True)
        work = apply_stf_params(work, params)

    if work.ndim == 2:
        rgb = np.repeat(work[..., np.newaxis], 3, axis=2)
    else:
        rgb = work

    if show_mask_overlay and mask_work is not None:
        # Highlight protected areas (where 1 - mask is high) in translucent crimson
        prot = np.clip(1.0 - mask_work, 0.0, 1.0)[..., np.newaxis] * 0.55
        overlay_color = np.array([0.85, 0.16, 0.22], dtype=np.float32)
        rgb = rgb * (1.0 - prot) + overlay_color * prot

    u8 = np.clip(rgb * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(u8, mode="RGB").save(buf, format="PNG", compress_level=1)
    return buf.getvalue()
