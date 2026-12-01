"""Interactive & Automated 2D FFT Frequency-Domain Periodic Noise / Banding Notch Filter."""

from __future__ import annotations

import io
from typing import Any

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import median_filter


def _detect_periodic_peaks(
    mag_log: np.ndarray,
    dc_protect_radius: int = 12,
    threshold_sigma: float = 5.5,
    max_peaks: int = 32,
) -> list[tuple[int, int]]:
    """Detect narrowband periodic spikes in shifted 2D log-magnitude FFT spectrum."""
    h, w = mag_log.shape
    cy, cx = h // 2, w // 2
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.hypot(xx - cx, yy - cy)

    # Local median background in frequency domain suppresses smooth natural image spectrum
    bg = median_filter(mag_log.astype(np.float32), size=9)
    resid = mag_log - bg
    # Robust sigma outside DC core
    mask_valid = dist > max(dc_protect_radius, 4)
    if not np.any(mask_valid):
        return []
    vals = resid[mask_valid]
    med = float(np.median(vals))
    mad = max(1.4826 * float(np.median(np.abs(vals - med))), 1e-4)
    thresh = med + float(threshold_sigma) * mad

    # Local maxima in 5x5 neighborhood
    dil = cv2.dilate(resid, np.ones((5, 5), dtype=np.float32))
    is_peak = (resid >= dil - 1e-6) & (resid > thresh) & mask_valid
    ys, xs = np.where(is_peak)
    if len(ys) == 0:
        return []

    scores = resid[ys, xs]
    order = np.argsort(-scores)
    peaks: list[tuple[int, int]] = []
    # Deduplicate conjugate pairs by keeping upper/left half or tracking proximity
    for idx in order:
        py, px = int(ys[idx]), int(xs[idx])
        # Check if conjugate or close duplicate already recorded
        dup = False
        my, mx = (2 * cy - py) % h, (2 * cx - px) % w
        for oy, ox in peaks:
            if (abs(py - oy) <= 3 and abs(px - ox) <= 3) or (abs(my - oy) <= 3 and abs(mx - ox) <= 3):
                dup = True
                break
        if not dup:
            peaks.append((py, px))
        if len(peaks) >= max_peaks:
            break
    return peaks


def _build_notch_mask(
    shape: tuple[int, int],
    notches: dict[tuple[int, int], float],
    dc_protect_radius: int = 12,
    strength: float = 1.0,
) -> np.ndarray:
    """Build smooth symmetric Gaussian notch attenuation mask in shifted spectrum coordinates."""
    h, w = shape
    cy, cx = h // 2, w // 2
    mask = np.ones((h, w), dtype=np.float32)
    s = float(np.clip(strength, 0.0, 1.0))
    if not notches or s <= 0.0:
        return mask

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dc_dist = np.hypot(xx - cx, yy - cy)
    dc_guard = np.clip((dc_dist - max(dc_protect_radius - 2, 1)) / 4.0, 0.0, 1.0).astype(np.float32)

    for (py, px), radius in notches.items():
        r = max(1.5, radius)
        conjugate = ((2 * cy - py) % h, (2 * cx - px) % w)
        for ty, tx in sorted({(py, px), conjugate}):
            dy, dx = np.abs(yy - ty), np.abs(xx - tx)
            d2 = np.minimum(dy, h - dy) ** 2 + np.minimum(dx, w - dx) ** 2
            atten = 1.0 - s * np.exp(-d2 / (2.0 * r * r)) * dc_guard
            mask *= atten.astype(np.float32)
    return np.clip(mask, 0.0, 1.0).astype(np.float32)


def fft_notch_filter(
    data: np.ndarray,
    auto_detect: bool = True,
    threshold_sigma: float = 5.5,
    notch_radius: float = 4.0,
    dc_protect_radius: int = 12,
    strength: float = 1.0,
    custom_notches: list[list[float]] | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Suppress periodic AC/CMOS/grid interference in 2D FFT frequency domain.

    Supports automatic radial-residual spike detection and/or manual frequency-domain
    notch coordinates [[u_norm, v_norm, radius], ...] where u_norm, v_norm in [-0.5, 0.5].
    """
    arr = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = arr.shape[:2]
    cy, cx = h // 2, w // 2

    lum = (
        arr
        if arr.ndim == 2
        else (0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]).astype(np.float32)
    )
    med_bg = float(np.median(lum))
    f_shift = np.fft.fftshift(np.fft.fft2((lum - med_bg).astype(np.float64)))
    mag_log = np.log1p(np.abs(f_shift)).astype(np.float32)

    notches: dict[tuple[int, int], float] = {}

    def add_notch(py: int, px: int, radius: float) -> None:
        coordinate = (py % h, px % w)
        conjugate = ((2 * cy - py) % h, (2 * cx - px) % w)
        notches[min(coordinate, conjugate)] = radius

    if auto_detect:
        for py, px in _detect_periodic_peaks(
            mag_log,
            dc_protect_radius=int(dc_protect_radius),
            threshold_sigma=float(threshold_sigma),
        ):
            add_notch(py, px, float(notch_radius))
    if custom_notches:
        for item in custom_notches:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                # Accept normalized [-0.5, 0.5] offsets or direct shifted pixel coords
                ux, vy = float(item[0]), float(item[1])
                px = int(round(cx + ux * w)) if abs(ux) <= 0.5 else int(round(ux))
                py = int(round(cy + vy * h)) if abs(vy) <= 0.5 else int(round(vy))
                radius = float(item[2]) if len(item) >= 3 else float(notch_radius)
                if (abs(ux) <= 0.5 or 0 <= px < w) and (abs(vy) <= 0.5 or 0 <= py < h):
                    add_notch(py, px, radius)

    mask = _build_notch_mask(
        (h, w),
        notches=notches,
        dc_protect_radius=int(dc_protect_radius),
        strength=float(strength),
    )

    # Measure periodic energy removed at detected peaks
    energy_before = float(np.sum((np.abs(f_shift) ** 2) * (1.0 - mask)))
    f_clean = f_shift * mask
    energy_after = float(np.sum((np.abs(f_clean) ** 2) * (1.0 - mask)))
    red_pct = 100.0 * (1.0 - energy_after / energy_before) if energy_before > 0.0 else 0.0

    if arr.ndim == 2:
        rec = np.fft.ifft2(np.fft.ifftshift(f_clean)).real.astype(np.float32) + med_bg
        out = np.clip(rec, 0.0, 1.0).astype(np.float32)
    else:
        out = np.empty_like(arr, dtype=np.float32)
        for ch in range(arr.shape[2]):
            c_med = float(np.median(arr[..., ch]))
            fc = np.fft.fftshift(np.fft.fft2((arr[..., ch] - c_med).astype(np.float64)))
            rc = np.fft.ifft2(np.fft.ifftshift(fc * mask)).real.astype(np.float32) + c_med
            out[..., ch] = np.clip(rc, 0.0, 1.0)

    return out, {
        "peaks_suppressed": len(notches),
        "periodic_energy_reduction_pct": round(float(red_pct), 2),
        "dc_protect_radius": int(dc_protect_radius),
        "notch_radius": float(notch_radius),
    }


def render_fft_spectrum_png(data: np.ndarray, max_dim: int = 512) -> bytes:
    """Render shifted 2D log power spectrum as grayscale PNG for inspection."""
    arr = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    lum = arr if arr.ndim == 2 else (0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2])
    f_shift = np.fft.fftshift(np.fft.fft2((lum - float(np.median(lum))).astype(np.float64)))
    spec = np.log1p(np.abs(f_shift)).astype(np.float32)
    lo, hi = float(np.percentile(spec, 1.0)), float(np.percentile(spec, 99.8))
    norm = np.clip((spec - lo) / max(hi - lo, 1e-5), 0.0, 1.0)
    u8 = np.round(norm * 255.0).astype(np.uint8)
    im = Image.fromarray(u8, mode="L")
    if max(im.size) > max_dim:
        im.thumbnail((max_dim, max_dim), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()
