"""Multiscale wavelet decomposition (a trous B3-spline), MLT denoise, RL deconvolution, and star reduction."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from scipy.ndimage import convolve1d, gaussian_filter, maximum_filter

B3_SPLINE_KERNEL = np.array([1.0 / 16.0, 1.0 / 4.0, 3.0 / 8.0, 1.0 / 4.0, 1.0 / 16.0], dtype=np.float32)


def _dilated_b3_kernel(scale_idx: int) -> np.ndarray:
    """Build 1D B3-spline kernel with 2^scale_idx - 1 zeros inserted between taps."""
    step = 1 << scale_idx
    if step == 1:
        return B3_SPLINE_KERNEL
    k = np.zeros(4 * step + 1, dtype=np.float32)
    k[::step] = B3_SPLINE_KERNEL
    return k


def atrous_b3_decompose(img_2d: np.ndarray, n_layers: int = 4) -> tuple[list[np.ndarray], np.ndarray]:
    """Decompose a 2D float32 image into n_layers detail planes plus residual plane."""
    from backend.engine.accel import atrous_b3_smooth_fast

    c_prev = img_2d.astype(np.float32, copy=False)
    layers: list[np.ndarray] = []
    for j in range(n_layers):
        smooth = atrous_b3_smooth_fast(c_prev, j)
        if smooth is None:
            k = _dilated_b3_kernel(j)
            smooth = convolve1d(c_prev, k, axis=1, mode="reflect")
            smooth = convolve1d(smooth, k, axis=0, mode="reflect")
        layers.append((c_prev - smooth).astype(np.float32))
        c_prev = smooth
    return layers, c_prev.astype(np.float32)


def _denoise_plane(plane: np.ndarray, layers_config: list[dict[str, Any]]) -> np.ndarray:
    n_layers = len(layers_config)
    if n_layers == 0:
        return plane
    details, residual = atrous_b3_decompose(plane, n_layers=n_layers)
    out = residual.copy()
    for j, cfg in enumerate(layers_config):
        w = details[j]
        if cfg.get("enabled", True):
            sigma = float(cfg.get("sigma", 2.0))
            amount = float(cfg.get("amount", 0.5))
            bias = float(cfg.get("bias", 0.0))
            noise_std = float(np.median(np.abs(w))) * 1.4826
            thresh = sigma * max(noise_std, 1e-7)
            if thresh > 0 and amount > 0:
                abs_w = np.abs(w)
                soft = np.sign(w) * np.maximum(abs_w - thresh, 0.0)
                # Blend soft-thresholded signal inside noise band with original
                w = np.where(abs_w < thresh, w * (1.0 - amount) + soft * amount, w)
            if abs(bias) > 1e-6:
                w = w * (1.0 + bias)
        out += w
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def mlt_denoise(
    data: np.ndarray,
    layers_config: list[dict[str, Any]] | None = None,
) -> np.ndarray:
    """Multiscale Linear Transform (wavelet soft-thresholding denoise + detail bias)."""
    if layers_config is None:
        layers_config = [
            {"sigma": 3.0, "amount": 0.75, "bias": 0.0, "enabled": True},
            {"sigma": 2.0, "amount": 0.50, "bias": 0.0, "enabled": True},
            {"sigma": 1.2, "amount": 0.30, "bias": 0.05, "enabled": True},
            {"sigma": 0.6, "amount": 0.15, "bias": 0.05, "enabled": True},
        ]
    if data.ndim == 2:
        return _denoise_plane(data, layers_config)
    out = np.empty_like(data, dtype=np.float32)
    for c in range(data.shape[2]):
        out[..., c] = _denoise_plane(data[..., c], layers_config)
    return out


def _gaussian_psf(sigma: float) -> np.ndarray:
    radius = max(2, int(np.ceil(3.0 * sigma)))
    ax = np.arange(-radius, radius + 1, dtype=np.float32)
    xx, yy = np.meshgrid(ax, ax)
    psf = np.exp(-(xx * xx + yy * yy) / (2.0 * sigma * sigma))
    psf /= np.sum(psf)
    return psf.astype(np.float32)


def _rl_plane(
    plane: np.ndarray,
    psf: np.ndarray,
    iterations: int,
    deringing: float,
) -> np.ndarray:
    eps = 1e-6
    img = np.maximum(plane.astype(np.float32, copy=False), eps)
    est = img.copy()
    psf_flip = psf[::-1, ::-1]
    local_min = cv2.erode(img, np.ones((3, 3), dtype=np.uint8))

    for _ in range(max(1, iterations)):
        conv = cv2.filter2D(est, -1, psf, borderType=cv2.BORDER_REFLECT)
        ratio = img / np.maximum(conv, eps)
        corr = cv2.filter2D(ratio, -1, psf_flip, borderType=cv2.BORDER_REFLECT)
        est = est * corr
        if deringing > 0:
            floor = np.maximum(0.0, local_min - deringing)
            est = np.maximum(est, floor)
        est = np.clip(est, 0.0, 1.0)
    return est.astype(np.float32)


def rl_deconvolution(
    data: np.ndarray,
    psf_sigma: float = 1.4,
    iterations: int = 10,
    deringing: float = 0.01,
    luminance_only: bool = True,
) -> np.ndarray:
    """Richardson-Lucy deconvolution for stellar/nebular detail sharpening."""
    psf = _gaussian_psf(max(0.4, float(psf_sigma)))
    if data.ndim == 2:
        return _rl_plane(data, psf, iterations, deringing)

    if luminance_only:
        lum = (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]).astype(
            np.float32
        )
        lum_sharp = _rl_plane(lum, psf, iterations, deringing)
        ratio = lum_sharp / np.maximum(lum, 1e-5)
        ratio = np.clip(ratio, 0.25, 4.0)
        return np.clip(data * ratio[..., np.newaxis], 0.0, 1.0).astype(np.float32)

    out = np.empty_like(data, dtype=np.float32)
    for c in range(data.shape[2]):
        out[..., c] = _rl_plane(data[..., c], psf, iterations, deringing)
    return out


def star_reduction(
    data: np.ndarray,
    strength: float = 0.45,
    radius: int = 2,
    threshold_sigma: float = 4.0,
) -> np.ndarray:
    """Morphological star size reduction guided by a feathered wavelet star mask."""
    from backend.engine.mask import create_star_mask

    star_mask = create_star_mask(
        data,
        threshold_sigma=threshold_sigma,
        layers=4,
        dilate_radius=max(1, radius),
        blur_sigma=max(1.0, float(radius)),
    )
    ksize = max(3, 2 * int(radius) + 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    eroded = cv2.erode(data, kernel)
    blend = np.clip(float(strength), 0.0, 1.0) * star_mask
    if data.ndim == 3:
        blend = blend[..., np.newaxis]
    return np.clip(data * (1.0 - blend) + eroded * blend, 0.0, 1.0).astype(np.float32)


def compute_edge_weight(
    height: int,
    width: int,
    inner_radius: float = 0.52,
    power: float = 1.35,
) -> np.ndarray:
    """Compute normalized box-elliptical edge/corner weight covering outer borders and corners."""
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    cx, cy = max(width * 0.5, 1.0), max(height * 0.5, 1.0)
    r_ellip = np.hypot((xx - cx) / cx, (yy - cy) / cy) / np.sqrt(2.0)
    r_box = np.maximum(np.abs(xx - cx) / cx, np.abs(yy - cy) / cy) * 0.92
    r_edge = np.maximum(r_ellip, r_box)
    ir = float(np.clip(inner_radius, 0.1, 0.92))
    span = max(1.0 - ir - 0.04, 0.05)
    return (np.clip((r_edge - ir) / span, 0.0, 1.0) ** float(max(0.2, power))).astype(np.float32)


def separate_stars(
    data: np.ndarray,
    sensitivity: float = 3.5,
    halo_radius: int = 3,
    edge_halo_radius: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """Separate image into Starless (nebula/background) and Stars layers in 32-bit float.

    Uses multiscale normalized Gaussian hole-filling so 32-bit dynamic range is preserved
    without 8-bit quantization, and computes the exact Screen complement for stars:
        1 - (1 - starless) * (1 - stars) == data
    Optionally blends a wider outer-edge/corner separation when edge_halo_radius > halo_radius.
    """
    from backend.engine.mask import create_star_mask

    def _separate_core(sens: float, h_rad: int) -> tuple[np.ndarray, np.ndarray]:
        raw_mask = create_star_mask(
            data,
            threshold_sigma=sens,
            layers=4,
            dilate_radius=max(1, int(h_rad)),
            blur_sigma=1.0,
        )
        hole = (raw_mask > 0.16).astype(np.float32)
        keep = 1.0 - hole

        def _inpaint_plane(plane: np.ndarray) -> np.ndarray:
            est = plane.copy()
            for sigma in (18.0, 9.0, 4.0, 1.8):
                num = cv2.GaussianBlur(est * keep, (0, 0), sigmaX=sigma, sigmaY=sigma)
                den = cv2.GaussianBlur(keep, (0, 0), sigmaX=sigma, sigmaY=sigma)
                filled = np.where(den > 1e-5, num / np.maximum(den, 1e-5), est)
                est = np.where(hole > 0.5, filled, plane)
            soft = np.clip(raw_mask * 1.25, 0.0, 1.0)
            return np.clip(plane * (1.0 - soft) + est * soft, 0.0, 1.0).astype(np.float32)

        if data.ndim == 2:
            inpainted = _inpaint_plane(data)
        else:
            inpainted = np.empty_like(data, dtype=np.float32)
            for c in range(3):
                inpainted[..., c] = _inpaint_plane(data[..., c])

        starless_c = np.minimum(data, inpainted).astype(np.float32)
        stars_c = np.clip(1.0 - (1.0 - data) / np.maximum(1.0 - starless_c, 1e-4), 0.0, 1.0).astype(
            np.float32
        )
        return starless_c, stars_c

    starless, stars = _separate_core(sensitivity, halo_radius)
    if int(edge_halo_radius) > int(halo_radius):
        sl_wide, st_wide = _separate_core(max(1.8, float(sensitivity) - 0.6), int(edge_halo_radius))
        w_edge = compute_edge_weight(data.shape[0], data.shape[1])
        wb = w_edge[..., np.newaxis] if data.ndim == 3 else w_edge
        starless = np.clip(starless * (1.0 - wb) + sl_wide * wb, 0.0, 1.0).astype(np.float32)
        stars = np.clip(stars * (1.0 - wb) + st_wide * wb, 0.0, 1.0).astype(np.float32)
    return starless, stars


def recombine_stars(
    starless: np.ndarray,
    stars: np.ndarray,
    star_strength: float = 1.0,
) -> np.ndarray:
    """Recombine Starless and Stars layers via Screen blend."""
    if starless.shape != stars.shape:
        raise ValueError(f"Starless {starless.shape} 与 Stars {stars.shape} 尺寸或通道数不一致")
    s_scaled = np.clip(stars * float(np.clip(star_strength, 0.0, 2.0)), 0.0, 1.0)
    out = 1.0 - (1.0 - np.clip(starless, 0.0, 1.0)) * (1.0 - s_scaled)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def round_edge_stars(
    data: np.ndarray,
    strength: float = 0.85,
    inner_radius: float = 0.52,
    core_sigma: float = 1.2,
    peak_threshold: float = 0.04,
    chromatic_clamp: float = 0.85,
    corner_attenuate: float = 0.15,
) -> np.ndarray:
    """Replace outer-edge/corner optical coma streaks with symmetric peak-centered circular PSFs."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    st = float(np.clip(strength, 0.0, 1.0))
    if st <= 1e-4:
        return work.copy()

    lum_in = work if work.ndim == 2 else (0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2])
    is_stars_layer = float(np.median(lum_in)) < 0.03
    if not is_stars_layer:
        starless, stars_work = separate_stars(work, sensitivity=3.0, halo_radius=3, edge_halo_radius=6)
    else:
        starless, stars_work = None, work

    h, w = stars_work.shape[:2]
    w_edge = compute_edge_weight(h, w, inner_radius=inner_radius)
    w_round = np.clip((w_edge - 0.10) / 0.55, 0.0, 1.0) * st

    out = stars_work.copy()
    if out.ndim == 3 and out.shape[2] == 3:
        lum_c = (0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]).astype(np.float32)
        cc = float(np.clip(chromatic_clamp, 0.0, 1.0))
        max_b = lum_c * 1.04 + 0.002
        max_r = lum_c * 1.08 + 0.002
        out[..., 2] = out[..., 2] * (1.0 - cc * w_edge) + np.minimum(out[..., 2], max_b) * (cc * w_edge)
        out[..., 0] = out[..., 0] * (1.0 - cc * w_edge) + np.minimum(out[..., 0], max_r) * (cc * w_edge)
        lum_o = (0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]).astype(np.float32)
        c_sig = max(0.5, 0.7 * float(core_sigma))
        core_vals = np.clip(gaussian_filter(out, sigma=(c_sig, c_sig, 0.0)) * 1.30, 0.0, 1.0).astype(np.float32)
    else:
        lum_o = out.astype(np.float32, copy=False)
        c_sig = max(0.5, 0.7 * float(core_sigma))
        core_vals = np.clip(gaussian_filter(out, sigma=(c_sig, c_sig)) * 1.30, 0.0, 1.0).astype(np.float32)

    lum_pk = gaussian_filter(lum_o, sigma=max(0.6, 0.65 * float(core_sigma)))
    ksize = max(5, int(round(float(core_sigma) * 4.0)) | 1)
    is_peak = (lum_pk == maximum_filter(lum_pk, size=ksize)) & (lum_o > float(peak_threshold))
    mask_pk = is_peak[..., np.newaxis] if out.ndim == 3 else is_peak
    imp = np.where(mask_pk, core_vals, 0.0).astype(np.float32)

    s1 = float(np.clip(core_sigma, 0.6, 4.0))
    s2 = s1 * 1.9
    sig1 = (s1, s1, 0.0) if out.ndim == 3 else (s1, s1)
    sig2 = (s2, s2, 0.0) if out.ndim == 3 else (s2, s2)
    g1 = gaussian_filter(imp, sigma=sig1) * (2.0 * np.pi * s1 * s1)
    g2 = gaussian_filter(imp, sigma=sig2) * (2.0 * np.pi * s2 * s2)
    stars_round = np.clip((0.85 * g1 + 0.15 * g2) * 0.90, 0.0, 1.0).astype(np.float32)

    wr = w_round[..., np.newaxis] if out.ndim == 3 else w_round
    res = out * (1.0 - wr) + stars_round * wr
    att = 1.0 - float(np.clip(corner_attenuate, 0.0, 0.6)) * (w_edge ** 2)
    res *= att[..., np.newaxis] if out.ndim == 3 else att
    res = np.clip(res, 0.0, 1.0).astype(np.float32)

    if starless is not None:
        return recombine_stars(starless, res, star_strength=1.0)
    return res


def thin_faint_stars(
    data: np.ndarray,
    amount: float = 0.65,
    magnitude_pivot: float = 0.18,
    star_sensitivity: float = 2.8,
    halo_radius: int = 3,
) -> np.ndarray:
    """Attenuate faint background carpet stars while keeping brighter constellation stars intact."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    amt = float(np.clip(amount, 0.0, 1.0))
    if amt <= 1e-4:
        return work.copy()

    lum_in = work if work.ndim == 2 else (0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2])
    is_stars_layer = float(np.median(lum_in)) < 0.03
    if not is_stars_layer:
        starless, stars_work = separate_stars(work, sensitivity=star_sensitivity, halo_radius=halo_radius)
    else:
        starless, stars_work = None, work

    lum_st = (
        stars_work
        if stars_work.ndim == 2
        else (0.2126 * stars_work[..., 0] + 0.7152 * stars_work[..., 1] + 0.0722 * stars_work[..., 2]).astype(np.float32)
    )
    peak_mag = maximum_filter(gaussian_filter(lum_st, sigma=1.2), size=9)
    low = max(0.02, float(magnitude_pivot) * 0.30)
    span = max(0.05, float(magnitude_pivot) * 1.15)
    t = np.clip((peak_mag - low) / span, 0.0, 1.0)
    keep_w = ((1.0 - 0.90 * amt) + (0.90 * amt) * (t * t * (3.0 - 2.0 * t))).astype(np.float32)
    kw = keep_w[..., np.newaxis] if stars_work.ndim == 3 else keep_w
    thinned = np.clip(stars_work * kw, 0.0, 1.0).astype(np.float32)

    if starless is not None:
        return recombine_stars(starless, thinned, star_strength=1.0)
    return thinned


def mmt_denoise(
    data: np.ndarray,
    n_layers: int = 4,
    sigma_scale: float = 2.5,
    amount: float = 0.65,
) -> np.ndarray:
    """Multiscale Median Transform (MMT) denoising — ringing-free around bright stars."""
    from scipy.ndimage import median_filter

    layers = max(2, min(5, int(n_layers)))
    amt = float(np.clip(amount, 0.0, 1.0))
    sig_base = float(np.clip(sigma_scale, 0.2, 8.0))

    def _mmt_plane(plane: np.ndarray) -> np.ndarray:
        cur = plane.astype(np.float32, copy=False)
        details: list[np.ndarray] = []
        for j in range(layers):
            ksize = 2 * (1 << j) + 1  # 3, 5, 9, 17...
            med = median_filter(cur, size=min(ksize, 17), mode="reflect")
            details.append((cur - med).astype(np.float32))
            cur = med
        out = cur.copy()
        for j, w in enumerate(details):
            # Decay threshold on coarser layers
            sigma_j = sig_base * (0.75 ** j)
            noise_std = max(float(np.median(np.abs(w))) * 1.4826, 1e-7)
            thresh = sigma_j * noise_std
            soft = np.sign(w) * np.maximum(np.abs(w) - thresh, 0.0)
            w_clean = np.where(np.abs(w) < thresh, w * (1.0 - amt) + soft * amt, w)
            out += w_clean
        return np.clip(out, 0.0, 1.0).astype(np.float32)

    if data.ndim == 2:
        return _mmt_plane(data)
    out = np.empty_like(data, dtype=np.float32)
    for c in range(data.shape[2]):
        out[..., c] = _mmt_plane(data[..., c])
    return out


def tgv_denoise(
    data: np.ndarray,
    strength: float = 0.035,
    chrominance_boost: float = 1.6,
    max_iter: int = 40,
) -> np.ndarray:
    """Edge-preserving Total Variation / TGV-style denoising in luminance & chrominance."""
    from skimage.restoration import denoise_tv_chambolle

    from backend.engine.accel import tv_chambolle_numba_fast

    w_lum = float(np.clip(strength, 0.002, 0.25))
    iters = max(10, min(80, int(max_iter)))

    def _tv_plane(pl: np.ndarray, wt: float) -> np.ndarray:
        nb = tv_chambolle_numba_fast(pl, weight=wt, max_iter=iters)
        if nb is not None:
            return nb
        return denoise_tv_chambolle(pl.astype(np.float32), weight=wt, max_num_iter=iters).astype(np.float32)

    if data.ndim == 2:
        return np.clip(_tv_plane(data, w_lum), 0.0, 1.0).astype(np.float32)

    ycrcb = cv2.cvtColor(data.astype(np.float32, copy=False), cv2.COLOR_RGB2YCrCb)
    ycrcb[..., 0] = _tv_plane(ycrcb[..., 0], w_lum)
    w_chr = w_lum * float(np.clip(chrominance_boost, 0.5, 4.0))
    ycrcb[..., 1] = _tv_plane(ycrcb[..., 1], w_chr)
    ycrcb[..., 2] = _tv_plane(ycrcb[..., 2], w_chr)
    rgb = cv2.cvtColor(ycrcb, cv2.COLOR_YCrCb2RGB)
    return np.clip(rgb, 0.0, 1.0).astype(np.float32)


def unsharp_mask(
    data: np.ndarray,
    sigma: float = 2.0,
    amount: float = 0.5,
    threshold: float = 0.015,
    luminance_only: bool = True,
) -> np.ndarray:
    """Gaussian UnsharpMask with background-noise threshold protection."""
    sig = max(0.4, float(sigma))
    amt = float(np.clip(amount, 0.0, 3.0))
    thr = float(np.clip(threshold, 0.0, 0.3))

    def _usm_plane(p: np.ndarray) -> np.ndarray:
        blur = cv2.GaussianBlur(p, (0, 0), sigmaX=sig, sigmaY=sig)
        diff = p - blur
        mask = np.abs(diff) >= thr
        return np.clip(np.where(mask, p + amt * diff, p), 0.0, 1.0).astype(np.float32)

    if data.ndim == 2:
        return _usm_plane(data)
    if luminance_only:
        lum = (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]).astype(
            np.float32
        )
        lum_sharp = _usm_plane(lum)
        ratio = np.clip(lum_sharp / np.maximum(lum, 1e-5), 0.25, 3.5)
        return np.clip(data * ratio[..., np.newaxis], 0.0, 1.0).astype(np.float32)

    out = np.empty_like(data, dtype=np.float32)
    for c in range(3):
        out[..., c] = _usm_plane(data[..., c])
    return out


def measure_psf(data: np.ndarray, max_stars: int = 60) -> dict[str, Any]:
    """Measure empirical stellar PSF (FWHM, sigma, eccentricity) across the field (DynamicPSF)."""
    from backend.engine.preprocess import detect_stars

    stars = detect_stars(data, threshold_sigma=5.5, max_stars=max_stars)
    if not stars:
        return {
            "star_count": 0,
            "median_fwhm": 3.2,
            "psf_sigma": 1.36,
            "median_eccentricity": 0.0,
        }
    med_fwhm = float(np.median([s["fwhm"] for s in stars]))
    med_ecc = float(np.median([s.get("eccentricity", 0.0) for s in stars]))
    sigma = float(np.clip(med_fwhm / 2.355, 0.5, 4.5))
    return {
        "star_count": len(stars),
        "median_fwhm": round(med_fwhm, 3),
        "psf_sigma": round(sigma, 3),
        "median_eccentricity": round(med_ecc, 3),
    }


def dynamic_psf_deconvolution(
    data: np.ndarray,
    iterations: int = 10,
    deringing: float = 0.015,
    sigma_scale: float = 1.0,
    luminance_only: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Auto-fit PSF from field stars (DynamicPSF) and execute Richardson-Lucy Deconvolution."""
    psf_info = measure_psf(data)
    eff_sigma = float(np.clip(psf_info["psf_sigma"] * float(sigma_scale), 0.5, 4.0))
    psf_info["effective_sigma"] = round(eff_sigma, 3)
    out = rl_deconvolution(
        data,
        psf_sigma=eff_sigma,
        iterations=iterations,
        deringing=deringing,
        luminance_only=luminance_only,
    )
    return out, psf_info


def fit_moffat_2d(cutout: np.ndarray) -> dict[str, float] | None:
    """Fit 2D elliptical Moffat(ax, ay, beta, theta) profile to a single star cutout."""
    from scipy.optimize import least_squares

    if cutout.ndim != 2 or cutout.shape[0] < 7 or cutout.shape[1] < 7:
        return None
    h, w = cutout.shape
    bg0 = float(np.percentile(cutout, 15.0))
    amp0 = float(np.max(cutout)) - bg0
    if amp0 <= 1e-4:
        return None

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    cy0, cx0 = (h - 1) * 0.5, (w - 1) * 0.5

    def _res(p: np.ndarray) -> np.ndarray:
        bg, amp, x0, y0, ax, ay, beta, theta = p
        dx = xx - x0
        dy = yy - y0
        ct, st = math.cos(theta), math.sin(theta)
        xr = dx * ct + dy * st
        yr = -dx * st + dy * ct
        r2 = (xr / ax) ** 2 + (yr / ay) ** 2
        model = bg + amp * np.power(1.0 + r2, -beta)
        return (model - cutout).ravel()

    import math

    p0 = np.array([bg0, amp0, cx0, cy0, 2.2, 2.2, 3.0, 0.0], dtype=np.float64)
    lo = np.array([0.0, 1e-4, 1.0, 1.0, 0.6, 0.6, 1.2, -math.pi], dtype=np.float64)
    hi = np.array([1.0, 2.0, w - 2.0, h - 2.0, w * 0.8, h * 0.8, 12.0, math.pi], dtype=np.float64)
    try:
        sol = least_squares(_res, p0, bounds=(lo, hi), method="trf", max_nfev=40)
    except Exception:
        return None
    if not sol.success and sol.cost > amp0 * amp0 * h * w:
        return None

    _, _, x0, y0, ax, ay, beta, theta = [float(v) for v in sol.x]
    fwhm_scale = 2.0 * math.sqrt(max(2.0 ** (1.0 / beta) - 1.0, 1e-5))
    fx = ax * fwhm_scale
    fy = ay * fwhm_scale
    fwhm = math.sqrt(max(fx * fy, 0.25))
    major = max(fx, fy)
    minor = min(fx, fy)
    ecc = math.sqrt(max(0.0, 1.0 - (minor / max(major, 1e-5)) ** 2))
    return {
        "fwhm": fwhm,
        "beta": beta,
        "ax": ax,
        "ay": ay,
        "eccentricity": ecc,
        "theta_deg": math.degrees(theta),
    }


def measure_psf_moffat(data: np.ndarray, max_stars: int = 20) -> dict[str, Any]:
    """Measure field-wide 2D elliptical Moffat PSF (FWHM, beta, tilt between center and corners)."""
    from backend.engine.preprocess import detect_stars

    lum = (
        data.astype(np.float32, copy=False)
        if data.ndim == 2
        else (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]).astype(np.float32)
    )
    h, w = lum.shape
    stars = detect_stars(lum, threshold_sigma=5.5, max_stars=max(40, max_stars * 2))
    fits_list: list[dict[str, float]] = []
    center_fwhms: list[float] = []
    corner_fwhms: list[float] = []
    half_diag = float(np.hypot(w * 0.5, h * 0.5))

    for s in stars:
        cx, cy = int(round(s["x"])), int(round(s["y"]))
        if cx < 8 or cy < 8 or cx >= w - 8 or cy >= h - 8:
            continue
        cutout = lum[cy - 7 : cy + 8, cx - 7 : cx + 8].astype(np.float64)
        if float(np.max(cutout)) >= 0.96:
            continue
        m = fit_moffat_2d(cutout)
        if m is None or not (1.0 <= m["fwhm"] <= 14.0):
            continue
        fits_list.append(m)
        r_norm = float(np.hypot(cx - w * 0.5, cy - h * 0.5)) / max(half_diag, 1.0)
        if r_norm <= 0.4:
            center_fwhms.append(m["fwhm"])
        elif r_norm >= 0.55:
            corner_fwhms.append(m["fwhm"])
        if len(fits_list) >= max_stars:
            break

    if not fits_list:
        fallback = measure_psf(data)
        fallback["median_beta"] = 3.0
        fallback["center_fwhm"] = fallback["median_fwhm"]
        fallback["corner_fwhm"] = fallback["median_fwhm"]
        fallback["corner_tilt_pct"] = 0.0
        return fallback

    med_fwhm = float(np.median([f["fwhm"] for f in fits_list]))
    med_beta = float(np.median([f["beta"] for f in fits_list]))
    med_ecc = float(np.median([f["eccentricity"] for f in fits_list]))
    c_fwhm = float(np.median(center_fwhms)) if center_fwhms else med_fwhm
    o_fwhm = float(np.median(corner_fwhms)) if corner_fwhms else med_fwhm
    tilt_pct = 100.0 * abs(o_fwhm - c_fwhm) / max(c_fwhm, 1e-4)
    return {
        "star_count": len(fits_list),
        "median_fwhm": round(med_fwhm, 3),
        "median_beta": round(med_beta, 3),
        "psf_sigma": round(float(np.clip(med_fwhm / 2.355, 0.5, 4.5)), 3),
        "median_eccentricity": round(med_ecc, 3),
        "center_fwhm": round(c_fwhm, 3),
        "corner_fwhm": round(o_fwhm, 3),
        "corner_tilt_pct": round(tilt_pct, 1),
    }


def spatially_variant_deconvolution(
    data: np.ndarray,
    grid_n: int = 3,
    iterations: int = 8,
    deringing: float = 0.015,
    sigma_scale: float = 1.0,
    luminance_only: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Deconvolve over a grid_n x grid_n overlapping grid with per-tile Moffat PSF and cosine blending."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = work.shape[:2]
    gn = max(2, min(4, int(grid_n)))
    global_psf = measure_psf_moffat(work, max_stars=18)
    global_sig = float(np.clip(global_psf["psf_sigma"] * float(sigma_scale), 0.5, 4.0))

    margin = max(12, min(28, min(h, w) // (gn * 4)))
    y_edges = np.linspace(0, h, gn + 1, dtype=int)
    x_edges = np.linspace(0, w, gn + 1, dtype=int)

    acc = np.zeros_like(work, dtype=np.float64)
    acc_w = np.zeros((h, w), dtype=np.float64)
    tile_sigmas: list[float] = []

    for r in range(gn):
        for c in range(gn):
            y0 = max(0, int(y_edges[r]) - margin)
            y1 = min(h, int(y_edges[r + 1]) + margin)
            x0 = max(0, int(x_edges[c]) - margin)
            x1 = min(w, int(x_edges[c + 1]) + margin)
            tile = work[y0:y1, x0:x1]
            t_psf = measure_psf(tile, max_stars=20)
            sig = (
                float(np.clip(t_psf["psf_sigma"] * float(sigma_scale), 0.5, 4.0))
                if t_psf["star_count"] >= 2
                else global_sig
            )
            tile_sigmas.append(round(sig, 3))
            deconv_tile = rl_deconvolution(
                tile,
                psf_sigma=sig,
                iterations=iterations,
                deringing=deringing,
                luminance_only=luminance_only,
            )

            th, tw = tile.shape[:2]
            wy = np.hanning(max(th + 2, 4))[1 : th + 1] if th > 2 else np.ones(th)
            wx = np.hanning(max(tw + 2, 4))[1 : tw + 1] if tw > 2 else np.ones(tw)
            w2d = np.outer(np.maximum(wy, 0.05), np.maximum(wx, 0.05))
            if work.ndim == 3:
                acc[y0:y1, x0:x1] += deconv_tile.astype(np.float64) * w2d[..., None]
            else:
                acc[y0:y1, x0:x1] += deconv_tile.astype(np.float64) * w2d
            acc_w[y0:y1, x0:x1] += w2d

    out = acc / np.maximum(acc_w[..., None] if work.ndim == 3 else acc_w, 1e-6)
    return np.clip(out, 0.0, 1.0).astype(np.float32), {
        "grid_n": gn,
        "median_beta": global_psf["median_beta"],
        "corner_tilt_pct": global_psf["corner_tilt_pct"],
        "tile_sigmas": tile_sigmas,
    }


def morphological_transform(
    data: np.ndarray,
    operator: str = "erosion",
    radius: int = 2,
    amount: float = 0.5,
    iterations: int = 1,
) -> np.ndarray:
    """Morphological star/structure operator (erosion, dilation, opening, closing, median)."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    r = max(1, min(8, int(radius)))
    ksize = 2 * r + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    iters = max(1, min(5, int(iterations)))
    amt = float(np.clip(amount, 0.0, 1.0))
    op = operator.lower().strip()

    def _apply_plane(p: np.ndarray) -> np.ndarray:
        if op == "dilation":
            res = cv2.dilate(p, kernel, iterations=iters)
        elif op == "opening":
            res = cv2.morphologyEx(p, cv2.MORPH_OPEN, kernel, iterations=iters)
        elif op == "closing":
            res = cv2.morphologyEx(p, cv2.MORPH_CLOSE, kernel, iterations=iters)
        elif op == "median":
            from scipy.ndimage import median_filter

            res = median_filter(p, size=ksize, mode="reflect").astype(np.float32)
        else:
            res = cv2.erode(p, kernel, iterations=iters)
        return np.clip(p * (1.0 - amt) + res * amt, 0.0, 1.0).astype(np.float32)

    if work.ndim == 2:
        return _apply_plane(work)
    out = np.empty_like(work, dtype=np.float32)
    for c in range(work.shape[2]):
        out[..., c] = _apply_plane(work[..., c])
    return out


def acdnr_denoise(
    data: np.ndarray,
    lum_sigma: float = 1.5,
    lum_amount: float = 0.5,
    chrom_sigma: float = 2.5,
    chrom_amount: float = 0.7,
    lightness_mask: bool = True,
) -> np.ndarray:
    """Adaptive Contrast-Driven Noise Reduction (ACDNR) in luminance/chrominance space."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    l_sig = max(0.3, min(8.0, float(lum_sigma)))
    c_sig = max(0.3, min(10.0, float(chrom_sigma)))
    l_amt = float(np.clip(lum_amount, 0.0, 1.0))
    c_amt = float(np.clip(chrom_amount, 0.0, 1.0))

    d_lum = max(3, min(15, int(round(l_sig * 4)) | 1))
    d_chr = max(3, min(19, int(round(c_sig * 4)) | 1))

    if work.ndim == 2:
        filt = cv2.bilateralFilter(work, d=d_lum, sigmaColor=0.04 + 0.06 * l_sig, sigmaSpace=l_sig * 1.8)
        w_mask = np.clip(1.0 - np.power(work, 0.75), 0.15, 1.0) if lightness_mask else 1.0
        return np.clip(work * (1.0 - l_amt * w_mask) + filt * (l_amt * w_mask), 0.0, 1.0).astype(np.float32)

    ycrcb = cv2.cvtColor(work, cv2.COLOR_RGB2YCrCb)
    y_plane = ycrcb[..., 0]
    w_mask = np.clip(1.0 - np.power(np.clip(y_plane, 0.0, 1.0), 0.75), 0.15, 1.0) if lightness_mask else np.ones_like(y_plane)

    y_filt = cv2.bilateralFilter(y_plane, d=d_lum, sigmaColor=0.04 + 0.06 * l_sig, sigmaSpace=l_sig * 1.8)
    ycrcb[..., 0] = y_plane * (1.0 - l_amt * w_mask) + y_filt * (l_amt * w_mask)

    for ch in (1, 2):
        c_plane = ycrcb[..., ch]
        c_filt = cv2.bilateralFilter(c_plane, d=d_chr, sigmaColor=0.08 + 0.08 * c_sig, sigmaSpace=c_sig * 2.2)
        ycrcb[..., ch] = c_plane * (1.0 - c_amt) + c_filt * c_amt

    rgb = cv2.cvtColor(ycrcb, cv2.COLOR_YCrCb2RGB)
    return np.clip(rgb, 0.0, 1.0).astype(np.float32)


def noise_evaluation(data: np.ndarray) -> dict[str, Any]:
    """High-pass MAD noise estimator (NoiseEvaluation) reporting per-channel sigma and SNR (dB)."""
    from scipy.ndimage import gaussian_filter

    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)

    def _plane_sigma(plane: np.ndarray) -> float:
        hp = plane - gaussian_filter(plane, sigma=1.0, mode="reflect")
        med = float(np.median(hp))
        mad = float(np.median(np.abs(hp - med))) * 1.4826
        # Compensate for (I - G_sigma) variance attenuation (~0.85 for uncorrelated white noise)
        return max(mad / 0.85, 1e-6)

    if work.ndim == 2:
        sig_l = _plane_sigma(work)
        sig_rgb = [round(sig_l, 6)]
        lum = work
    else:
        lum = (0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2]).astype(np.float32)
        sig_l = _plane_sigma(lum)
        sig_rgb = [round(_plane_sigma(work[..., c]), 6) for c in range(3)]

    p99 = float(np.percentile(lum, 99.5))
    bg = float(np.median(lum))
    dyn = max(p99 - bg, 1e-6)
    snr_db = float(20.0 * np.log10(dyn / sig_l))
    return {
        "sigma_lum": round(sig_l, 6),
        "sigma_rgb": sig_rgb,
        "snr_db": round(snr_db, 2),
    }


def multiscale_tgv_denoise(
    data: np.ndarray,
    n_scales: int = 4,
    strength: float = 0.045,
    scale_decay: float = 0.65,
    edge_protection: float = 0.70,
    chrominance_boost: float = 1.8,
    max_iter: int = 30,
) -> np.ndarray:
    """PixInsight 1.9.6 MultiscaleTGVDenoise: Chambolle TV regularization across a trous wavelet scales with gradient edge protection."""
    from skimage.restoration import denoise_tv_chambolle

    from backend.engine.accel import tv_chambolle_numba_fast

    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    scales = max(2, min(6, int(n_scales)))
    w_base = float(np.clip(strength, 0.004, 0.25))
    decay = float(np.clip(scale_decay, 0.35, 0.95))
    ep = float(np.clip(edge_protection, 0.0, 0.98))
    iters = max(10, min(60, int(max_iter)))

    def _tv_plane(pl: np.ndarray, wt: float) -> np.ndarray:
        nb = tv_chambolle_numba_fast(pl, weight=wt, max_iter=iters)
        if nb is not None:
            return nb
        return denoise_tv_chambolle(pl.astype(np.float32), weight=wt, max_num_iter=iters).astype(np.float32)

    def _mstgv_plane(plane: np.ndarray, base_wt: float) -> np.ndarray:
        details, residual = atrous_b3_decompose(plane, n_layers=scales)
        edge_src = cv2.GaussianBlur(plane, (0, 0), sigmaX=1.8)
        gx = cv2.Sobel(edge_src, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(edge_src, cv2.CV_32F, 0, 1, ksize=3)
        grad_mag = np.hypot(gx, gy)
        noise_g = max(1.4826 * float(np.median(grad_mag)), 1e-4)
        g_scale = max(float(np.percentile(grad_mag, 97.5)) * 0.45, 4.0 * noise_g)
        prot = np.clip((grad_mag - 1.2 * noise_g) / max(g_scale - 1.2 * noise_g, 1e-4), 0.0, 1.0).astype(
            np.float32
        )

        acc = _tv_plane(residual, min(0.22, base_wt * 1.4)) * (1.0 - ep * prot * 0.4) + residual * (ep * prot * 0.4)
        for j, w_j in enumerate(details):
            sigma_j = max(1.4826 * float(np.median(np.abs(w_j))), 1e-5)
            w_max = max(float(np.max(np.abs(w_j))), 1e-4)
            w_shift = (0.5 + w_j / (2.0 * w_max)).astype(np.float32)
            # Match Chambolle TV threshold to noise jump size (sigma_j / w_max) inside [0, 1]
            eff_wt = float(np.clip(base_wt * (28.0 * sigma_j / w_max) * (decay ** j), 0.010, 0.40))
            w_tv_shift = _tv_plane(w_shift, eff_wt)
            w_tv = (w_tv_shift - 0.5) * (2.0 * w_max)
            blend_denoise = 1.0 - ep * prot * (0.85 ** j)
            w_clean = w_j * (1.0 - blend_denoise) + w_tv * blend_denoise
            acc = acc + w_clean
        return np.clip(acc, 0.0, 1.0).astype(np.float32)

    if work.ndim == 2:
        return _mstgv_plane(work, w_base)

    ycrcb = cv2.cvtColor(work, cv2.COLOR_RGB2YCrCb)
    ycrcb[..., 0] = _mstgv_plane(ycrcb[..., 0], w_base)
    w_chr = w_base * float(np.clip(chrominance_boost, 0.5, 4.0))
    ycrcb[..., 1] = _mstgv_plane(ycrcb[..., 1], w_chr)
    ycrcb[..., 2] = _mstgv_plane(ycrcb[..., 2], w_chr)
    rgb = cv2.cvtColor(ycrcb, cv2.COLOR_YCrCb2RGB)
    return np.clip(rgb, 0.0, 1.0).astype(np.float32)
