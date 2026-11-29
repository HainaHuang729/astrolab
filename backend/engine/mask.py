"""Mask generation utilities: Luminance mask, wavelet StarMask, and RangeSelection mask."""

from __future__ import annotations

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
    # Small-to-medium scales isolate point-like stars while ignoring diffuse nebula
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

    presets = {
        "red_ha": (0.0, 35.0),
        "yellow_gold": (45.0, 30.0),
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
        # Normalized [0, 1] coordinates vs pixel coordinates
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
            # Radial Gaussian taper inside ellipse up to r = 1.5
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
