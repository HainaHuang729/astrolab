"""BXT-Lite: Empirical 2D Non-Symmetric Spatial PSF Extraction & Star/Nebula Decoupled Deconvolution."""

from __future__ import annotations

import math
from typing import Any

import cv2
import numpy as np

from backend.engine.color import channel_match
from backend.engine.denoise_sharpen import (
    _gaussian_psf,
    recombine_stars,
    separate_stars,
    unsharp_mask,
)
from backend.engine.preprocess import detect_stars


def _extract_empirical_psf_patch(
    plane: np.ndarray,
    stars: list[dict[str, float]],
    radius: int = 8,
) -> np.ndarray | None:
    """Align & median-stack unsaturated isolated stars to capture true non-symmetric 2D PSF (coma/astigmatism/trailing)."""
    h, w = plane.shape[:2]
    r = int(radius)
    size = 2 * r + 1
    patches: list[np.ndarray] = []

    sorted_stars = sorted(stars, key=lambda s: -float(s.get("flux", 0.0)))
    for s in sorted_stars:
        ix = int(round(float(s["x"])))
        iy = int(round(float(s["y"])))
        if ix <= r + 2 or iy <= r + 2 or ix >= w - r - 2 or iy >= h - r - 2:
            continue
        sub = plane[iy - r - 1 : iy + r + 2, ix - r - 1 : ix + r + 2].astype(np.float64)
        peak = float(np.max(sub))
        if peak < 0.06 or peak > 0.90:
            continue

        border = np.concatenate([sub[0, :], sub[-1, :], sub[1:-1, 0], sub[1:-1, -1]])
        sky = float(np.median(border))
        sig = np.maximum(sub - sky, 0.0)
        tot = float(np.sum(sig))
        if tot < 1e-4:
            continue

        # Flux-weighted subpixel centroid relative to patch center
        yy, xx = np.mgrid[0 : sub.shape[0], 0 : sub.shape[1]].astype(np.float64)
        cx_sub = float(np.sum(xx * sig) / tot)
        cy_sub = float(np.sum(yy * sig) / tot)
        dx = float(r + 1) - cx_sub
        dy = float(r + 1) - cy_sub
        mat = np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]], dtype=np.float32)
        shifted = cv2.warpAffine(
            sig.astype(np.float32),
            mat,
            (sub.shape[1], sub.shape[0]),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=0.0,
        )
        crop = np.maximum(shifted[1 : size + 1, 1 : size + 1], 0.0)
        c_sum = float(np.sum(crop))
        if c_sum > 1e-5:
            patches.append(crop / c_sum)
        if len(patches) >= 24:
            break

    if not patches:
        return None

    med_psf = np.median(np.stack(patches, axis=0), axis=0).astype(np.float32)
    med_psf = np.maximum(med_psf, 0.0)
    # Soft circular taper on outermost border so wrap/edge artifacts cannot form
    gy, gx = np.mgrid[0:size, 0:size].astype(np.float32)
    dist = np.hypot(gx - r, gy - r)
    taper = np.clip(1.0 - np.maximum(dist - (r - 1.5), 0.0) / 2.2, 0.0, 1.0).astype(np.float32)
    med_psf *= taper
    s_tot = float(np.sum(med_psf))
    if s_tot <= 1e-6:
        return None
    return (med_psf / s_tot).astype(np.float32)


def _pad_or_crop_psf(psf: np.ndarray, size: int) -> np.ndarray:
    ph, pw = psf.shape[:2]
    if ph == size and pw == size:
        return psf
    out = np.zeros((size, size), dtype=np.float32)
    if ph > size:
        y0 = (ph - size) // 2
        psf = psf[y0 : y0 + size, :]
        ph = size
    if pw > size:
        x0 = (pw - size) // 2
        psf = psf[:, x0 : x0 + size]
        pw = size
    oy = (size - ph) // 2
    ox = (size - pw) // 2
    out[oy : oy + ph, ox : ox + pw] = psf
    s = float(np.sum(out))
    return (out / max(s, 1e-8)).astype(np.float32)


def _estimate_psf_minor_sigma(psf: np.ndarray) -> float:
    """Estimate the tightest axis Gaussian-equivalent sigma of an empirical 2D PSF."""
    ph, pw = psf.shape[:2]
    cy, cx = (ph - 1) * 0.5, (pw - 1) * 0.5
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float64)
    p = np.maximum(psf.astype(np.float64), 0.0)
    tot = max(float(np.sum(p)), 1e-9)
    dx = xx - cx
    dy = yy - cy
    mxx = float(np.sum(p * dx * dx) / tot)
    myy = float(np.sum(p * dy * dy) / tot)
    mxy = float(np.sum(p * dx * dy) / tot)
    tr = mxx + myy
    det = max(math.sqrt(max((mxx - myy) ** 2 + 4.0 * mxy * mxy, 0.0)), 0.0)
    lam_min = max(0.25, 0.5 * (tr - det))
    return float(np.clip(math.sqrt(lam_min), 0.75, 2.5))


def _rotate_psf(psf: np.ndarray, angle_deg: float) -> np.ndarray:
    """Rotate a normalized 2D PSF patch around its center for radial optical symmetry."""
    ph, pw = psf.shape[:2]
    mat = cv2.getRotationMatrix2D(((pw - 1) * 0.5, (ph - 1) * 0.5), float(angle_deg), 1.0)
    rot = cv2.warpAffine(
        psf.astype(np.float32),
        mat,
        (pw, ph),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0.0,
    )
    rot = np.maximum(rot, 0.0)
    s = float(np.sum(rot))
    return (rot / max(s, 1e-8)).astype(np.float32)


def _interpolate_radial_psf_grid(
    lum: np.ndarray,
    stars: list[dict[str, float]],
    global_psf: np.ndarray,
    g: int,
    psf_radius: int,
) -> list[list[np.ndarray]]:
    """Build spatially continuous PSF field using local stars + radial optical symmetry fallback."""
    h, w = lum.shape[:2]
    tile_h = max(32, math.ceil(h / g))
    tile_w = max(32, math.ceil(w / g))
    cx_img, cy_img = w * 0.5, h * 0.5

    raw_grid: list[list[np.ndarray | None]] = [[None for _ in range(g)] for _ in range(g)]
    sampled_cells: list[tuple[float, float, float, np.ndarray]] = []  # (r_norm, theta_deg, gy/gx, psf)

    for gy in range(g):
        y0, y1 = gy * tile_h, min(h, (gy + 1) * tile_h)
        cy = 0.5 * (y0 + y1)
        for gx in range(g):
            x0, x1 = gx * tile_w, min(w, (gx + 1) * tile_w)
            cx = 0.5 * (x0 + x1)
            local_stars = [
                s for s in stars if x0 - 14 <= s["x"] <= x1 + 14 and y0 - 14 <= s["y"] <= y1 + 14
            ]
            min_per_cell = 1 if len(stars) < 18 else 2
            local_psf = (
                _extract_empirical_psf_patch(lum, local_stars, radius=psf_radius)
                if len(local_stars) >= min_per_cell
                else None
            )
            raw_grid[gy][gx] = local_psf
            if local_psf is not None:
                dx = cx - cx_img
                dy = cy - cy_img
                r_norm = math.hypot(dx / max(cx_img, 1.0), dy / max(cy_img, 1.0))
                theta_deg = math.degrees(math.atan2(dy, dx))
                sampled_cells.append((r_norm, theta_deg, 1.0, local_psf))

    # Fill sparse cells via radial-symmetry rotation from nearest radial-distance sampled cell,
    # then apply gentle 3x3 neighbor smoothing for continuous transition across the sensor.
    filled: list[list[np.ndarray]] = []
    for gy in range(g):
        y0, y1 = gy * tile_h, min(h, (gy + 1) * tile_h)
        cy = 0.5 * (y0 + y1)
        row: list[np.ndarray] = []
        for gx in range(g):
            p = raw_grid[gy][gx]
            if p is not None:
                row.append(p)
                continue
            if not sampled_cells:
                row.append(global_psf)
                continue
            x0, x1 = gx * tile_w, min(w, (gx + 1) * tile_w)
            cx = 0.5 * (x0 + x1)
            dx, dy = cx - cx_img, cy - cy_img
            r_tgt = math.hypot(dx / max(cx_img, 1.0), dy / max(cy_img, 1.0))
            th_tgt = math.degrees(math.atan2(dy, dx))

            # Radial inverse-distance weighted blend of rotated PSFs
            acc = np.zeros_like(global_psf, dtype=np.float64)
            w_tot = 0.0
            for r_src, th_src, _, psf_src in sampled_cells:
                dr = abs(r_tgt - r_src)
                wt = 1.0 / (0.05 + dr * dr)
                d_ang = th_tgt - th_src if (r_tgt > 0.15 and r_src > 0.15) else 0.0
                rot_p = _rotate_psf(psf_src, -d_ang) if abs(d_ang) > 2.0 else psf_src
                acc += rot_p.astype(np.float64) * wt
                w_tot += wt
            p_interp = (acc / max(w_tot, 1e-8)).astype(np.float32)
            p_interp /= max(float(np.sum(p_interp)), 1e-8)
            row.append(p_interp)
        filled.append(row)

    if g >= 3:
        # Light spatial continuity blend across adjacent grid cells (prevents abrupt corner jumps)
        smooth_grid: list[list[np.ndarray]] = []
        for gy in range(g):
            srow: list[np.ndarray] = []
            for gx in range(g):
                acc = filled[gy][gx].astype(np.float64) * 0.72
                wt = 0.72
                for ny, nx in ((gy - 1, gx), (gy + 1, gx), (gy, gx - 1), (gy, gx + 1)):
                    if 0 <= ny < g and 0 <= nx < g:
                        acc += filled[ny][nx].astype(np.float64) * 0.07
                        wt += 0.07
                p_sm = (acc / wt).astype(np.float32)
                p_sm /= max(float(np.sum(p_sm)), 1e-8)
                srow.append(p_sm)
            smooth_grid.append(srow)
        return smooth_grid
    return filled


def _regularized_rl_2d(
    plane: np.ndarray,
    psf: np.ndarray,
    iterations: int = 12,
    reg_weight: float = 0.0012,
    deringing: float = 0.012,
    sparsity_weight: float = 0.025,
) -> np.ndarray:
    """Wiener optical-aberration inverse toward round diffraction target + sparse Huber/RL polish."""
    img = plane.astype(np.float32, copy=False)
    h, w = img.shape[:2]

    med_bg = float(np.median(img))
    mad_bg = max(1.4826 * float(np.median(np.abs(img - med_bg))), 1e-5)
    sig_gate = np.clip((img - (med_bg + 1.0 * mad_bg)) / max(2.5 * mad_bg, 0.006), 0.0, 1.0).astype(np.float32)

    # 1. Optical aberration restoration in Fourier domain targeting a round PSF matched to minor axis
    sig_tgt = _estimate_psf_minor_sigma(psf)
    psf_size = psf.shape[0]
    r = psf_size // 2
    yy, xx = np.mgrid[-r : r + 1, -r : r + 1].astype(np.float32)
    target_round = np.exp(-(xx * xx + yy * yy) / (2.0 * sig_tgt * sig_tgt)).astype(np.float32)
    target_round /= max(float(np.sum(target_round)), 1e-8)

    pad_h = max(h + psf_size, 64)
    pad_w = max(w + psf_size, 64)
    pad_img = np.pad(img - med_bg, ((0, pad_h - h), (0, pad_w - w)), mode="reflect").astype(np.float64)

    k_emp = np.zeros((pad_h, pad_w), dtype=np.float64)
    k_tgt = np.zeros((pad_h, pad_w), dtype=np.float64)
    k_emp[:psf_size, :psf_size] = psf.astype(np.float64)
    k_tgt[:psf_size, :psf_size] = target_round.astype(np.float64)
    k_emp = np.roll(k_emp, shift=(-r, -r), axis=(0, 1))
    k_tgt = np.roll(k_tgt, shift=(-r, -r), axis=(0, 1))

    H_emp = np.fft.rfft2(k_emp)
    H_tgt = np.fft.rfft2(k_tgt)
    lam = float(np.clip(reg_weight, 0.0005, 0.08))
    W = (np.conj(H_emp) * H_tgt) / (np.abs(H_emp) ** 2 + lam)
    restored_pad = np.fft.irfft2(np.fft.rfft2(pad_img) * W, s=(pad_h, pad_w))
    est = restored_pad[:h, :w].astype(np.float32) + med_bg
    est = np.maximum(est, np.maximum(0.0, img - deringing) * (1.0 - sig_gate) + med_bg * 0.9 * sig_gate)
    est = img * (1.0 - sig_gate) + est * sig_gate
    peak = float(np.max(est))
    if peak > 0.95:
        est = np.where(
            est > 0.85,
            0.85 + 0.14 * np.tanh((est - 0.85) / max(peak - 0.85, 0.15)),
            est,
        ).astype(np.float32)
    est = np.clip(est, 0.0, 1.0).astype(np.float32)

    # 2. Gentle symmetric RL polish with L0/Huber star-wing sparsity prior to suppress dark ringing
    polish_iters = max(1, min(6, int(iterations) // 3))
    psf_sym = target_round
    psf_sym_flip = psf_sym[::-1, ::-1]
    local_min = cv2.erode(img, np.ones((3, 3), dtype=np.uint8))
    eps = 1e-6
    cur = np.maximum(est, eps)
    sp_w = float(np.clip(sparsity_weight, 0.0, 0.15))
    for _ in range(polish_iters):
        conv = cv2.filter2D(cur, -1, psf_sym, borderType=cv2.BORDER_REFLECT)
        corr = cv2.filter2D(np.maximum(est, eps) / np.maximum(conv, eps), -1, psf_sym_flip, borderType=cv2.BORDER_REFLECT)
        upd = cur * corr
        if sp_w > 0.0:
            # Huber-like soft shrinkage on faint residual halo above background, preserving bright cores
            above_bg = np.maximum(upd - med_bg, 0.0)
            shrink = np.where(above_bg < 4.0 * mad_bg, above_bg * (1.0 - sp_w), above_bg)
            upd = med_bg + shrink
        cur = cur * (1.0 - sig_gate) + upd * sig_gate
        cur = np.maximum(cur, np.maximum(0.0, local_min - deringing * 0.75))
        cur = np.clip(cur, 0.0, 1.0)
    return cur.astype(np.float32)


def _tiled_spatial_psf_deconv_plane(
    plane: np.ndarray,
    psf_grid: list[list[np.ndarray]],
    grid_n: int,
    iterations: int,
    reg_weight: float = 0.0012,
) -> np.ndarray:
    h, w = plane.shape[:2]
    if grid_n <= 1:
        return _regularized_rl_2d(plane, psf_grid[0][0], iterations=iterations, reg_weight=reg_weight)

    pad = 16
    tile_h = max(32, math.ceil(h / grid_n))
    tile_w = max(32, math.ceil(w / grid_n))
    acc = np.zeros((h, w), dtype=np.float64)
    w_sum = np.zeros((h, w), dtype=np.float64)

    from backend.engine.jobs import check_cancel, report_job_progress

    tot_tiles = max(1, grid_n * grid_n)
    done_tiles = 0
    for gy in range(grid_n):
        y0 = gy * tile_h
        y1 = min(h, (gy + 1) * tile_h) if gy < grid_n - 1 else h
        py0 = max(0, y0 - pad)
        py1 = min(h, y1 + pad)
        for gx in range(grid_n):
            check_cancel()
            done_tiles += 1
            report_job_progress(
                0.20 + 0.55 * (done_tiles / tot_tiles),
                "分块物理 PSF 反卷积复原",
                f"区块 {done_tiles}/{tot_tiles}",
            )
            x0 = gx * tile_w
            x1 = min(w, (gx + 1) * tile_w) if gx < grid_n - 1 else w
            px0 = max(0, x0 - pad)
            px1 = min(w, x1 + pad)

            sub = plane[py0:py1, px0:px1]
            sub_out = _regularized_rl_2d(
                sub,
                psf_grid[gy][gx],
                iterations=iterations,
                reg_weight=reg_weight,
            )

            th, tw = py1 - py0, px1 - px0
            wy = np.ones(th, dtype=np.float64)
            wx = np.ones(tw, dtype=np.float64)
            if py0 > 0:
                ov = min(pad * 2, th)
                wy[:ov] = 0.5 - 0.5 * np.cos(np.pi * np.linspace(0.0, 1.0, ov))
            if py1 < h:
                ov = min(pad * 2, th)
                wy[-ov:] *= 0.5 + 0.5 * np.cos(np.pi * np.linspace(0.0, 1.0, ov))
            if px0 > 0:
                ov = min(pad * 2, tw)
                wx[:ov] = 0.5 - 0.5 * np.cos(np.pi * np.linspace(0.0, 1.0, ov))
            if px1 < w:
                ov = min(pad * 2, tw)
                wx[-ov:] *= 0.5 + 0.5 * np.cos(np.pi * np.linspace(0.0, 1.0, ov))
            win = np.outer(wy, wx)
            acc[py0:py1, px0:px1] += sub_out.astype(np.float64) * win
            w_sum[py0:py1, px0:px1] += win

    return np.clip(acc / np.maximum(w_sum, 1e-8), 0.0, 1.0).astype(np.float32)


def bxt_lite_deconvolution(
    data: np.ndarray,
    correct_only: bool = False,
    sharpen_stars: float = 0.45,
    adjust_halos: float = 0.25,
    sharpen_nonstellar: float = 0.40,
    grid_n: int = 3,
    iterations: int = 12,
    align_channels: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Physical BXT-Lite: chromatic alignment + 2D non-symmetric empirical PSF correction + decoupled star/nebula sharpening."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = work.shape[:2]

    # Step A: Correct subtle R/B lateral dispersion before PSF deconvolution
    if align_channels and work.ndim == 3 and work.shape[2] >= 3:
        work, _ = channel_match(work, auto_align=True)

    lum = (
        work
        if work.ndim == 2
        else (0.2126 * work[..., 0] + 0.7152 * work[..., 1] + 0.0722 * work[..., 2]).astype(np.float32)
    )
    stars = detect_stars(lum, threshold_sigma=5.0, max_stars=150)
    ecc_before = float(np.median([s.get("eccentricity", 0.0) for s in stars])) if stars else 0.0
    fwhm_before = float(np.median([s.get("fwhm", 0.0) for s in stars])) if stars else 0.0

    psf_radius = 8
    psf_size = 2 * psf_radius + 1
    global_psf = _extract_empirical_psf_patch(lum, stars, radius=psf_radius)
    if global_psf is None:
        global_psf = _pad_or_crop_psf(_gaussian_psf(1.5), psf_size)

    g = max(1, min(4, int(grid_n)))
    psf_grid = _interpolate_radial_psf_grid(lum, stars, global_psf, g=g, psf_radius=psf_radius)

    iters = max(4, min(28, int(iterations)))
    # Step B: Spatial empirical 2D PSF aberration restoration
    if work.ndim == 2:
        repaired = _tiled_spatial_psf_deconv_plane(work, psf_grid, g, iterations=iters)
    else:
        repaired_lum = _tiled_spatial_psf_deconv_plane(lum, psf_grid, g, iterations=iters)
        ratio = np.clip(repaired_lum / np.maximum(lum, 1e-5), 0.20, 4.5).astype(np.float32)
        repaired = np.clip(work * ratio[..., np.newaxis], 0.0, 1.0).astype(np.float32)

    out = repaired
    # Step C: Star vs Non-Stellar decoupled sharpening unless Correct Only is selected
    if not correct_only:
        s_star = float(np.clip(sharpen_stars, 0.0, 1.0))
        s_halo = float(np.clip(adjust_halos, -0.5, 1.0))
        s_neb = float(np.clip(sharpen_nonstellar, 0.0, 1.0))

        starless, stars_layer = separate_stars(repaired, sensitivity=3.5, halo_radius=3)

        # Tighten star cores & optionally tame outer bright halos
        if abs(s_halo) > 1e-3 or s_star > 1e-3:
            gamma_h = float(np.clip(1.0 + 0.65 * s_halo, 0.65, 1.85))
            stars_adj = np.power(np.clip(stars_layer, 0.0, 1.0), gamma_h).astype(np.float32)
            if s_star > 1e-3:
                k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
                eroded = cv2.erode(stars_adj, k3)
                core_mask = np.clip(stars_adj / max(float(np.percentile(stars_adj, 99.5)), 0.1), 0.0, 1.0)
                # Sharpen bright peak and contract wing slightly
                wing = np.clip(1.0 - core_mask, 0.0, 1.0)
                stars_adj = np.clip(
                    stars_adj * (1.0 - 0.55 * s_star * wing) + eroded * (0.55 * s_star * wing),
                    0.0,
                    1.0,
                )
                stars_adj = np.clip(stars_adj * (1.0 + 0.25 * s_star * core_mask), 0.0, 1.0)
        else:
            stars_adj = stars_layer

        # Noise-gated non-stellar nebula detail sharpening
        if s_neb > 1e-3:
            lum_sl = (
                starless
                if starless.ndim == 2
                else (0.2126 * starless[..., 0] + 0.7152 * starless[..., 1] + 0.0722 * starless[..., 2])
            )
            med_sl = float(np.median(lum_sl))
            mad_sl = max(1.4826 * float(np.median(np.abs(lum_sl - med_sl))), 1e-5)
            starless_adj = unsharp_mask(
                starless,
                sigma=2.2,
                amount=0.9 * s_neb,
                threshold=max(0.008, 2.0 * mad_sl),
                luminance_only=True,
            )
        else:
            starless_adj = starless

        out = recombine_stars(starless_adj, stars_adj, star_strength=1.0)

    lum_after = (
        out
        if out.ndim == 2
        else (0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]).astype(np.float32)
    )
    stars_after = detect_stars(lum_after, threshold_sigma=5.0, max_stars=150)
    ecc_after = float(np.median([s.get("eccentricity", 0.0) for s in stars_after])) if stars_after else ecc_before
    fwhm_after = float(np.median([s.get("fwhm", 0.0) for s in stars_after])) if stars_after else fwhm_before

    return out.astype(np.float32), {
        "correct_only": bool(correct_only),
        "grid_n": g,
        "stars_sampled": len(stars),
        "ecc_before": round(ecc_before, 3),
        "ecc_after": round(ecc_after, 3),
        "fwhm_before": round(fwhm_before, 3),
        "fwhm_after": round(fwhm_after, 3),
    }
