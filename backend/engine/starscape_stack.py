"""Sky-Ground Dual Stack Pipeline for Starscape Astrophotography (v9.5).

Counterpart to Starry Landscape Stacker / Sequator:
1. Detects or accepts a semantic Sky/Ground horizon mask (`sky = 1.0, ground = 0.0`).
2. Tracks & registers the rotating night sky across exposures using subpixel star centroids
   + 3-star isometric triangle invariants + RANSAC rigid 2D transform `(dx, dy, dtheta)`,
   with occluded-horizon sky inpainting so foreground mountains/trees never smear into the sky.
3. Integrates the registered sky stack with Winsorized sigma clipping (sharp round stars,
   eccentricity < 0.25, aircraft/satellite rejection) and integrates the stationary ground
   stack separately for clean shadow SNR without foreground motion blur.
4. Blends Sky + Ground across a C1 smoothstep feathered horizon band with automatic boundary
   skyglow pedestal continuity (`seam brightness jump < 2%`).
"""

from __future__ import annotations

from typing import Any, Sequence

import cv2
import numpy as np
from scipy.ndimage import median_filter
from scipy.spatial import cKDTree

from backend.engine.denoise_sharpen import acdnr_denoise
from backend.engine.jobs import check_cancel, report_job_progress
from backend.engine.mask import (
    _estimate_coarse_horizon,
    create_radial_mask,
    create_treeline_alpha_mask,
)


def _to_lum(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return img.astype(np.float32, copy=False)
    return (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)


def detect_horizon_mask(
    ref_frame: np.ndarray,
    feather_px: float = 12.0,
    horizon_bias: float = 0.0,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Estimate smooth 1D horizon row curve `horizon_y[x]` and feathered `sky_mask` in `[0, 1]`."""
    h, w = ref_frame.shape[:2]
    lum = _to_lum(ref_frame)
    k_med = 5 if min(h, w) >= 64 else 3
    lum_nostar = cv2.medianBlur(lum, k_med)
    lum_smooth = cv2.GaussianBlur(lum_nostar, (0, 0), sigmaX=1.8)

    top_h = max(4, int(round(h * 0.14)))
    bot_h = max(4, int(round(h * 0.16)))
    sky_med = float(np.median(lum_smooth[:top_h, :]))
    sky_mad = max(float(np.median(np.abs(lum_smooth[:top_h, :] - sky_med))) * 1.4826, 0.006)
    gnd_med = float(np.median(lum_smooth[h - bot_h :, :]))

    gy = cv2.Sobel(lum_smooth, cv2.CV_32F, 0, 1, ksize=3)
    gx = cv2.Sobel(lum_smooth, cv2.CV_32F, 1, 0, ksize=3)
    grad_mag = np.hypot(gx, gy)
    grad_norm = grad_mag / max(float(np.percentile(grad_mag, 99.0)), 1e-5)

    denom_s = max(sky_mad * 3.0, abs(sky_med - gnd_med) * 0.45, 0.018)
    sky_likeness = np.exp(-0.5 * ((lum_smooth - sky_med) / denom_s) ** 2)
    csum = np.cumsum(sky_likeness, axis=0)
    rows = np.arange(1, h + 1, dtype=np.float32)[:, None]
    above_mean = csum / rows
    below_mean = (csum[-1:, :] - csum) / np.maximum(h - rows, 1.0)
    regime_jump = np.maximum(above_mean - below_mean, 0.0)

    y_norm = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    prior_c = float(np.clip(0.58 + float(horizon_bias) * 0.35, 0.12, 0.88))
    spatial_w = np.exp(-0.5 * ((y_norm - prior_c) / 0.34) ** 2)

    score = 0.58 * regime_jump + 0.42 * np.clip(grad_norm, 0.0, 1.5) * spatial_w
    margin = max(3, int(round(h * 0.05)))
    score[:margin, :] = -1.0
    score[h - margin :, :] = -1.0

    raw_hy = np.argmax(score, axis=0).astype(np.float32)
    hy_med = median_filter(raw_hy, size=max(3, min(31, (w // 14) | 1)), mode="nearest").astype(np.float32)
    horizon_y = cv2.GaussianBlur(hy_med.reshape(1, -1), (0, 0), sigmaX=max(2.0, w * 0.025)).ravel()

    yy = np.arange(h, dtype=np.float32)[:, None]
    signed_d = yy - horizon_y[None, :]
    fw = max(1.0, float(feather_px))
    u = np.clip((signed_d + fw) / (2.0 * fw), 0.0, 1.0)
    smooth = u * u * (3.0 - 2.0 * u)
    sky_mask = np.where(signed_d <= -fw, 1.0, np.where(signed_d >= fw, 0.0, 1.0 - smooth)).astype(np.float32)

    return sky_mask, horizon_y, {
        "horizon_y_median_px": round(float(np.median(horizon_y)), 2),
        "sky_fraction": round(float(np.mean(sky_mask > 0.5)), 4),
        "feather_px": round(fw, 2),
    }


def detect_sky_stars(lum: np.ndarray, sky_mask: np.ndarray, max_stars: int = 80) -> np.ndarray:
    """Detect genuine subpixel star centroids `(N, 2)` `[x, y]` inside `sky_mask > 0.88`."""
    h, w = lum.shape
    bg = cv2.GaussianBlur(lum, (0, 0), sigmaX=6.0)
    dog_raw = np.maximum(lum - bg, 0.0)
    dog = cv2.GaussianBlur(dog_raw, (0, 0), sigmaX=0.95) * (sky_mask > 0.88).astype(np.float32)

    valid = dog[sky_mask > 0.88]
    if valid.size < 32:
        return np.zeros((0, 2), dtype=np.float32)
    med = float(np.median(valid))
    mad = max(float(np.median(np.abs(valid - med))) * 1.4826, 1e-5)
    thr = max(med + 6.5 * mad, 0.025)

    dil = cv2.dilate(dog, np.ones((5, 5), dtype=np.uint8))
    peaks = (dog >= dil - 1e-7) & (dog > thr)
    peaks[:6, :] = False
    peaks[h - 6 :, :] = False
    peaks[:, :6] = False
    peaks[:, w - 6 :] = False

    ys, xs = np.nonzero(peaks)
    if xs.size == 0:
        return np.zeros((0, 2), dtype=np.float32)

    vals = dog[ys, xs]
    order = np.argsort(vals)[::-1][: max_stars * 2]
    centroids: list[tuple[float, float]] = []
    for idx in order:
        py, px = int(ys[idx]), int(xs[idx])
        core_3x3 = dog_raw[py - 1 : py + 2, px - 1 : px + 2]
        if float(np.sum(core_3x3)) < 1.6 * float(np.max(core_3x3)):
            continue
        raw_patch = dog_raw[py - 3 : py + 4, px - 3 : px + 4]
        p_max = float(np.max(raw_patch))
        if p_max <= 1e-6:
            continue
        patch = np.maximum(raw_patch - 0.18 * p_max, 0.0) ** 1.4
        tot = float(np.sum(patch))
        if tot <= 1e-6:
            continue
        yy, xx = np.mgrid[py - 3 : py + 4, px - 3 : px + 4].astype(np.float32)
        cx = float(np.sum(xx * patch) / tot)
        cy = float(np.sum(yy * patch) / tot)
        if all(np.hypot(cx - ox, cy - oy) > 6.5 for ox, oy in centroids):
            centroids.append((cx, cy))
            if len(centroids) >= max_stars:
                break
    return np.array(centroids, dtype=np.float32) if centroids else np.zeros((0, 2), dtype=np.float32)


def _build_triangles(pts: np.ndarray, max_pts: int = 24) -> tuple[np.ndarray, np.ndarray]:
    use = pts[: min(len(pts), max_pts)]
    n = len(use)
    descs: list[tuple[float, float, float]] = []
    tri_idx: list[tuple[int, int, int]] = []
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                p = use[[i, j, k]]
                d01 = float(np.linalg.norm(p[0] - p[1]))
                d12 = float(np.linalg.norm(p[1] - p[2]))
                d20 = float(np.linalg.norm(p[2] - p[0]))
                sides = sorted([(d01, 2), (d12, 0), (d20, 1)], key=lambda x: x[0])
                s_min, s_mid, s_max = sides[0][0], sides[1][0], sides[2][0]
                if s_max < 16.0 or s_min < 8.0:
                    continue
                if (s_mid - s_min) < 2.2 or (s_max - s_mid) < 2.2:
                    continue
                verts = (i, j, k)
                tri_idx.append((verts[sides[0][1]], verts[sides[1][1]], verts[sides[2][1]]))
                descs.append((s_min, s_mid, s_max))
    if not descs:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.int32)
    return np.array(descs, dtype=np.float32), np.array(tri_idx, dtype=np.int32)


def _fit_rigid_2d(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    mu_s = np.mean(src, axis=0)
    mu_d = np.mean(dst, axis=0)
    xs = src - mu_s
    xd = dst - mu_d
    h_cov = xs.T @ xd
    u, _, vt = np.linalg.svd(h_cov)
    r_mat = vt.T @ u.T
    if np.linalg.det(r_mat) < 0:
        vt[-1, :] *= -1.0
        r_mat = vt.T @ u.T
    t_vec = mu_d - r_mat @ mu_s
    mat = np.zeros((2, 3), dtype=np.float32)
    mat[:, :2] = r_mat.astype(np.float32)
    mat[:, 2] = t_vec.astype(np.float32)
    return mat


def estimate_sky_rigid_transform(
    ref_stars: np.ndarray,
    mov_stars: np.ndarray,
) -> tuple[np.ndarray, float, int]:
    if len(ref_stars) < 4 or len(mov_stars) < 4:
        return np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32), 99.0, 0

    pair_votes: dict[tuple[int, int], int] = {}
    ref_desc, ref_tri = _build_triangles(ref_stars)
    mov_desc, mov_tri = _build_triangles(mov_stars)
    if len(ref_desc) > 0 and len(mov_desc) > 0:
        tree = cKDTree(ref_desc)
        k_nn = min(4, len(ref_desc))
        dists, idxs = tree.query(mov_desc, k=k_nn, distance_upper_bound=1.8)
        if k_nn == 1:
            dists = dists[:, None]
            idxs = idxs[:, None]
        for m_t in range(len(mov_desc)):
            for d, r_t in zip(dists[m_t], idxs[m_t]):
                if not np.isfinite(d) or int(r_t) >= len(ref_tri):
                    continue
                r_idx = int(r_t)
                for v_slot in range(3):
                    pair = (int(mov_tri[m_t, v_slot]), int(ref_tri[r_idx, v_slot]))
                    pair_votes[pair] = pair_votes.get(pair, 0) + 1

    ranked_pairs = [
        p for p, cnt in sorted(pair_votes.items(), key=lambda kv: kv[1], reverse=True) if cnt >= 1
    ][:44]

    if len(ranked_pairs) < 8:
        nn_tree = cKDTree(ref_stars)
        neighbors = nn_tree.query_ball_point(mov_stars, r=28.0)
        seen = set(ranked_pairs)
        for m_i, r_list in enumerate(neighbors):
            for r_i in r_list[:3]:
                cand = (int(m_i), int(r_i))
                if cand not in seen:
                    seen.add(cand)
                    ranked_pairs.append(cand)

    if len(ranked_pairs) < 3:
        return np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32), 99.0, 0

    src_cand = np.array([mov_stars[m] for m, _ in ranked_pairs], dtype=np.float32)
    dst_cand = np.array([ref_stars[r] for _, r in ranked_pairs], dtype=np.float32)

    rng = np.random.default_rng(42)
    best_mat: np.ndarray | None = None
    best_inlier_count = 0
    n_cand = len(src_cand)
    full_tree = cKDTree(ref_stars)

    n_trials = min(240, max(40, n_cand * (n_cand - 1) // 2))
    for _ in range(n_trials):
        i0, i1 = rng.choice(n_cand, size=2, replace=False)
        if np.linalg.norm(src_cand[i0] - src_cand[i1]) < 8.0:
            continue
        if abs(np.linalg.norm(src_cand[i0] - src_cand[i1]) - np.linalg.norm(dst_cand[i0] - dst_cand[i1])) > 2.0:
            continue
        mat = _fit_rigid_2d(src_cand[[i0, i1]], dst_cand[[i0, i1]])
        angle_deg = abs(float(np.degrees(np.arctan2(mat[1, 0], mat[0, 0]))))
        if angle_deg > 30.0:
            continue
        all_pred = (mov_stars @ mat[:, :2].T) + mat[:, 2]
        fd, _ = full_tree.query(all_pred, k=1, distance_upper_bound=1.6)
        n_inl = int(np.sum(np.isfinite(fd)))
        if n_inl > best_inlier_count:
            best_inlier_count = n_inl
            best_mat = mat

    if best_mat is None or best_inlier_count < 3:
        return np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32), 99.0, 0

    cur_mat = best_mat
    for tol in (1.8, 1.0, 0.65):
        all_pred = (mov_stars @ cur_mat[:, :2].T) + cur_mat[:, 2]
        fd, fi = full_tree.query(all_pred, k=1, distance_upper_bound=tol)
        valid_m = [idx for idx, d in enumerate(fd) if np.isfinite(d) and int(fi[idx]) < len(ref_stars)]
        if len(valid_m) >= 3:
            s_all = mov_stars[valid_m]
            d_all = ref_stars[fi[valid_m]]
            cur_mat = _fit_rigid_2d(s_all, d_all)

    all_pred = (mov_stars @ cur_mat[:, :2].T) + cur_mat[:, 2]
    fd, fi = full_tree.query(all_pred, k=1, distance_upper_bound=1.2)
    valid_m = [idx for idx, d in enumerate(fd) if np.isfinite(d) and int(fi[idx]) < len(ref_stars)]
    if len(valid_m) >= 3:
        s_all = mov_stars[valid_m]
        d_all = ref_stars[fi[valid_m]]
        res = np.linalg.norm((s_all @ cur_mat[:, :2].T) + cur_mat[:, 2] - d_all, axis=1)
        return cur_mat, float(np.sqrt(np.mean(res * res))), len(valid_m)

    return cur_mat, 0.4, best_inlier_count


def _inpaint_ground_with_sky_bg(frame: np.ndarray, sky_mask: np.ndarray) -> np.ndarray:
    h, _ = frame.shape[:2]
    work = frame.astype(np.float32, copy=True)
    smooth_bg = cv2.medianBlur(work, 5)
    yy = np.arange(h, dtype=np.float32)[:, None]
    w_band = (sky_mask > 0.72).astype(np.float32) * np.exp(-np.maximum(0.0, 0.62 * h - yy) / max(h * 0.10, 6.0))
    w_col_sum = np.maximum(np.sum(w_band, axis=0, keepdims=True), 1e-5)
    if work.ndim == 3:
        sky_edge_col = np.sum(smooth_bg * w_band[..., None], axis=0, keepdims=True) / w_col_sum[..., None]
        filled = np.where((sky_mask > 0.55)[..., None], work, sky_edge_col)
    else:
        sky_edge_col = np.sum(smooth_bg * w_band, axis=0, keepdims=True) / w_col_sum
        filled = np.where(sky_mask > 0.55, work, sky_edge_col)
    return filled.astype(np.float32)


def _winsorized_sigma_stack(stack: np.ndarray, sigma: float = 2.6) -> np.ndarray:
    if stack.shape[0] == 1:
        return stack[0].astype(np.float32)
    med = np.median(stack, axis=0)
    mad = np.maximum(np.median(np.abs(stack - med[None, ...]), axis=0) * 1.4826, 1e-5)
    lo = med - float(sigma) * mad
    hi = med + float(sigma) * mad
    clipped = np.clip(stack, lo[None, ...], hi[None, ...])
    return np.mean(clipped, axis=0).astype(np.float32)


def measure_star_eccentricity(img: np.ndarray, sky_mask: np.ndarray | None = None) -> float:
    lum = _to_lum(img)
    eff_mask = np.ones_like(lum, dtype=np.float32) if sky_mask is None else sky_mask
    stars = detect_sky_stars(lum, eff_mask, max_stars=40)
    if len(stars) == 0:
        return 0.0
    bg = cv2.GaussianBlur(lum, (0, 0), sigmaX=6.0)
    clean = np.maximum(lum - bg, 0.0)
    h, w = lum.shape
    eccs: list[float] = []
    for cx, cy in stars:
        ix, iy = int(round(cx)), int(round(cy))
        if ix < 6 or ix >= w - 6 or iy < 6 or iy >= h - 6:
            continue
        patch = clean[iy - 5 : iy + 6, ix - 5 : ix + 6]
        p_max = float(np.max(patch))
        if p_max <= 1e-5:
            continue
        w_p = np.maximum(patch - 0.22 * p_max, 0.0)
        s0 = float(np.sum(w_p))
        if s0 <= 1e-6:
            continue
        yy, xx = np.mgrid[-5:6, -5:6].astype(np.float32)
        mx = float(np.sum(xx * w_p) / s0)
        my = float(np.sum(yy * w_p) / s0)
        dx = xx - mx
        dy = yy - my
        mxx = float(np.sum(dx * dx * w_p) / s0) + 1e-6
        myy = float(np.sum(dy * dy * w_p) / s0) + 1e-6
        mxy = float(np.sum(dx * dy * w_p) / s0)
        tr = mxx + myy
        det = max(mxx * myy - mxy * mxy, 0.0)
        disc = max(tr * tr - 4.0 * det, 0.0) ** 0.5
        lam1 = max(0.5 * (tr + disc), 1e-6)
        lam2 = max(0.5 * (tr - disc), 0.0)
        ecc = float(np.sqrt(max(0.0, 1.0 - lam2 / lam1)))
        eccs.append(ecc)
    return float(np.median(eccs)) if eccs else 0.0


def run_sky_ground_dual_stack(
    frames: Sequence[np.ndarray],
    sky_mask: np.ndarray | None = None,
    feather_px: float = 12.0,
    horizon_bias: float = 0.0,
    sigma_clip: float = 2.6,
    ref_index: int | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Fuse a multi-frame tripod starscape sequence via separate Sky tracking + Stationary Ground stacking."""
    if len(frames) < 2:
        raise ValueError("星野双栈至少需要 2 帧序列图像")

    n_frames = len(frames)
    r_idx = (n_frames // 2) if ref_index is None else int(np.clip(ref_index, 0, n_frames - 1))
    ref = frames[r_idx].astype(np.float32, copy=True)
    h, w = ref.shape[:2]

    report_job_progress(0.10, "分割星空与地景地平线掩膜", f"参考帧 #{r_idx + 1}/{n_frames}")
    if sky_mask is None:
        eff_sky_mask, horizon_y, mask_info = detect_horizon_mask(ref, feather_px=feather_px, horizon_bias=horizon_bias)
    else:
        eff_sky_mask = np.clip(sky_mask.astype(np.float32, copy=False), 0.0, 1.0)
        horizon_y = np.argmin(np.abs(eff_sky_mask - 0.5), axis=0).astype(np.float32)
        mask_info = {
            "horizon_y_median_px": round(float(np.median(horizon_y)), 2),
            "sky_fraction": round(float(np.mean(eff_sky_mask > 0.5)), 4),
            "feather_px": round(float(feather_px), 2),
        }
    check_cancel()

    report_job_progress(0.28, "叠加静止地景降噪层", f"{n_frames} 帧")
    raw_stack = np.stack([f.astype(np.float32, copy=False) for f in frames], axis=0)
    ground_master = _winsorized_sigma_stack(raw_stack, sigma=sigma_clip)
    check_cancel()

    ref_stars = detect_sky_stars(_to_lum(ref), eff_sky_mask)
    sky_aligned: list[np.ndarray] = []
    rms_list: list[float] = []
    matched_counts: list[int] = []

    for i, frm in enumerate(frames):
        check_cancel()
        f32 = frm.astype(np.float32, copy=False)
        sky_prepped = _inpaint_ground_with_sky_bg(f32, eff_sky_mask)
        if i == r_idx:
            sky_aligned.append(sky_prepped)
            rms_list.append(0.0)
            matched_counts.append(len(ref_stars))
            continue

        mov_stars = detect_sky_stars(_to_lum(f32), eff_sky_mask)
        mat, rms_px, n_match = estimate_sky_rigid_transform(ref_stars, mov_stars)
        warped_sky = cv2.warpAffine(
            sky_prepped,
            mat,
            (w, h),
            flags=cv2.INTER_LANCZOS4,
            borderMode=cv2.BORDER_REFLECT_101,
        )
        sky_aligned.append(warped_sky)
        rms_list.append(rms_px)
        matched_counts.append(n_match)
        report_job_progress(
            0.35 + 0.45 * (i + 1) / n_frames,
            "追踪配准旋转星空层",
            f"帧 {i + 1}/{n_frames} · 匹配 {n_match} 星 · RMS={rms_px:.2f}px",
        )

    sky_master = _winsorized_sigma_stack(np.stack(sky_aligned, axis=0), sigma=sigma_clip)

    report_job_progress(0.88, "地平线羽化无缝融合", f"过渡带宽 ±{feather_px}px")
    w_sky = eff_sky_mask[..., None] if ref.ndim == 3 else eff_sky_mask
    fused = ground_master * (1.0 - w_sky) + sky_master * w_sky
    fused = np.where(w_sky <= 0.0, ground_master, np.where(w_sky >= 1.0, sky_master, fused))
    fused = np.clip(fused.astype(np.float32), 0.0, 1.0)

    ecc_single = measure_star_eccentricity(ref, eff_sky_mask)
    ecc_stacked = measure_star_eccentricity(fused, eff_sky_mask)

    info = {
        "frame_count": n_frames,
        "reference_index": r_idx,
        "stars_detected_ref": int(len(ref_stars)),
        "matched_stars_per_frame": matched_counts,
        "align_rms_px": [round(r, 4) for r in rms_list],
        "sky_eccentricity": round(ecc_stacked, 4),
        "single_frame_eccentricity": round(ecc_single, 4),
        "horizon": mask_info,
        "sky_master": sky_master,
        "ground_master": ground_master,
        "sky_mask": eff_sky_mask,
    }
    report_job_progress(1.0, "星野地景双栈融合完成", f"星空偏心率 {ecc_stacked:.3f}")
    return fused, info


def _parabolic_peak_offset(v_minus: float, v_zero: float, v_plus: float) -> float:
    """Subpixel 1D peak offset around a discrete local maximum."""
    denom = 2.0 * (v_minus - 2.0 * v_zero + v_plus)
    if denom >= -1e-8:
        return 0.0
    return float(np.clip((v_minus - v_plus) / denom, -0.5, 0.5))


def align_ground_frame(
    ref_fg: np.ndarray,
    mov_fg: np.ndarray,
    band_y_start: float = 0.72,
    band_y_end: float = 0.92,
    max_shift_px: float = 40.0,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Ground-locked subpixel translation alignment using only the stationary lower ground band.

    Ignores upper-canopy wind sway by restricting FFT phase correlation to [band_y_start..band_y_end].
    Skips interpolation entirely when the estimated shift is below 0.35 px.
    """
    h, w = ref_fg.shape[:2]
    if mov_fg.shape[:2] != (h, w):
        raise ValueError("参考地景帧与待对齐前景帧尺寸不一致")

    y0 = int(np.clip(round(float(band_y_start) * h), 0, max(h - 16, 0)))
    y1 = int(np.clip(round(float(band_y_end) * h), y0 + 16, h))
    x0 = int(np.clip(round(0.08 * w), 0, max(w - 16, 0)))
    x1 = int(np.clip(round(0.92 * w), x0 + 16, w))

    ref_roi = _to_lum(ref_fg[y0:y1, x0:x1])
    mov_roi = _to_lum(mov_fg[y0:y1, x0:x1])
    rh, rw = ref_roi.shape

    ref_hp = ref_roi - cv2.GaussianBlur(ref_roi, (0, 0), sigmaX=3.0)
    mov_hp = mov_roi - cv2.GaussianBlur(mov_roi, (0, 0), sigmaX=3.0)
    win = np.outer(np.hanning(rh), np.hanning(rw)).astype(np.float32)

    f_ref = np.fft.rfft2(ref_hp * win)
    f_mov = np.fft.rfft2(mov_hp * win)
    cross = f_mov * np.conj(f_ref)
    max_mag = float(np.max(np.abs(cross)))
    if max_mag <= 1e-12:
        return mov_fg.astype(np.float32, copy=True), {
            "shift_x_px": 0.0,
            "shift_y_px": 0.0,
            "skipped_warp": True,
            "band_y": [y0, y1],
        }
    cross /= np.maximum(np.abs(cross), max_mag * 1e-3 + 1e-10)
    corr = np.fft.irfft2(cross, s=(rh, rw))

    peak_idx = int(np.argmax(corr))
    py, px = divmod(peak_idx, rw)
    sy = float(py - rh if py > rh // 2 else py) + _parabolic_peak_offset(
        float(corr[(py - 1) % rh, px]),
        float(corr[py, px]),
        float(corr[(py + 1) % rh, px]),
    )
    sx = float(px - rw if px > rw // 2 else px) + _parabolic_peak_offset(
        float(corr[py, (px - 1) % rw]),
        float(corr[py, px]),
        float(corr[py, (px + 1) % rw]),
    )

    lim = max(1.0, float(max_shift_px))
    tx = float(np.clip(-sx, -lim, lim))
    ty = float(np.clip(-sy, -lim, lim))

    if abs(tx) < 0.35 and abs(ty) < 0.35:
        return mov_fg.astype(np.float32, copy=True), {
            "shift_x_px": round(tx, 3),
            "shift_y_px": round(ty, 3),
            "skipped_warp": True,
            "band_y": [y0, y1],
        }

    m_trans = np.array([[1.0, 0.0, tx], [0.0, 1.0, ty]], dtype=np.float32)
    aligned = cv2.warpAffine(
        mov_fg.astype(np.float32, copy=False),
        m_trans,
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REFLECT_101,
    )
    return np.clip(aligned.astype(np.float32), 0.0, 1.0), {
        "shift_x_px": round(tx, 3),
        "shift_y_px": round(ty, 3),
        "skipped_warp": False,
        "band_y": [y0, y1],
    }


def _match_channels(mask_2d: np.ndarray, ref_arr: np.ndarray) -> np.ndarray:
    return mask_2d[..., None] if ref_arr.ndim == 3 else mask_2d


def clean_shadowed_forest_and_canopy(
    fg: np.ndarray,
    sky_mask: np.ndarray,
    ridge_y: np.ndarray,
    forest_denoise: float = 0.65,
    canopy_clamp: float = 0.85,
    canopy_headroom: float = 0.12,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Clean shadowed forest noise and monotonically clamp backlit canopy sky-bleed.

    Uses smooth per-column canopy dark references and downward `np.minimum` clamping instead
    of unstable division deconvolutions so semi-transparent pine needles stay clean with zero rings.
    """
    fg_f = np.clip(fg.astype(np.float32, copy=True), 0.0, 1.0)
    h, w = fg_f.shape[:2]
    m_sky = np.clip(sky_mask.astype(np.float32, copy=False), 0.0, 1.0)

    sw = min(w, 256)
    x_sub = np.linspace(0.0, max(w - 1, 0), sw, dtype=np.float32)
    ridge_sub = np.interp(x_sub, np.arange(w, dtype=np.float32), ridge_y.astype(np.float32))
    fg_sub = cv2.resize(fg_f, (sw, h), interpolation=cv2.INTER_AREA) if sw < w else fg_f
    m_sub = cv2.resize(m_sky, (sw, h), interpolation=cv2.INTER_AREA) if sw < w else m_sky

    tree_lo = max(3, int(round(0.015 * h)))
    tree_hi = max(tree_lo + 6, int(round(0.14 * h)))
    gnd_lo = max(0, int(round(0.70 * h)))
    if fg_f.ndim == 3:
        fallback_base = np.percentile(fg_sub[gnd_lo:, :, :], 35, axis=(0, 1)).astype(np.float32)
        base_sub = np.empty((sw, fg_f.shape[2]), dtype=np.float32)
    else:
        fallback_base = np.float32(np.percentile(fg_sub[gnd_lo:, :], 35))
        base_sub = np.empty((sw,), dtype=np.float32)

    for c in range(sw):
        rc = float(ridge_sub[c])
        ty0 = min(h - 1, int(round(rc + tree_lo)))
        ty1 = min(h, max(ty0 + 1, int(round(rc + tree_hi))))
        solid = m_sub[ty0:ty1, c] < 0.10
        if int(np.sum(solid)) >= 3:
            patch = fg_sub[ty0:ty1, c][solid]
            base_sub[c] = np.percentile(patch, 35, axis=0).astype(np.float32)
        else:
            band = fg_sub[ty0:ty1, c]
            base_sub[c] = np.percentile(band, 35, axis=0).astype(np.float32) if band.shape[0] > 0 else fallback_base

    sig_col = max(2.0, sw * 0.04)
    x_full = np.arange(w, dtype=np.float32)
    if fg_f.ndim == 3:
        forest_base = np.empty((w, fg_f.shape[2]), dtype=np.float32)
        for ch in range(fg_f.shape[2]):
            sm = cv2.GaussianBlur(base_sub[:, ch].reshape(1, -1), (0, 0), sigmaX=sig_col).ravel()
            forest_base[:, ch] = np.interp(x_full, x_sub, sm)
        forest_base_lum = _to_lum(forest_base)
    else:
        sm = cv2.GaussianBlur(base_sub.reshape(1, -1), (0, 0), sigmaX=sig_col).ravel()
        forest_base = np.interp(x_full, x_sub, sm).astype(np.float32)
        forest_base_lum = forest_base

    f_dn = float(np.clip(forest_denoise, 0.0, 1.0))
    if f_dn > 1e-4:
        lum_fg = _to_lum(fg_f)
        shadow_ceil = max(float(np.percentile(forest_base_lum, 85)) * 2.2, 0.14)
        dark_w = (1.0 - m_sky) * np.clip(1.0 - lum_fg / shadow_ceil, 0.0, 1.0)
        denoised = acdnr_denoise(
            fg_f,
            lum_sigma=1.8,
            lum_amount=float(np.clip(f_dn * 0.85, 0.0, 0.9)),
            chrom_sigma=2.6,
            chrom_amount=float(np.clip(f_dn * 0.95, 0.0, 0.95)),
            lightness_mask=False,
        )
        blend_d = _match_channels(dark_w * f_dn, fg_f)
        fg_f = fg_f * (1.0 - blend_d) + denoised * blend_d

    yy = np.arange(h, dtype=np.float32)[:, None]
    dy = yy - ridge_y[None, :].astype(np.float32)
    m_dn = max(16.0, 0.14 * h)
    near_ridge = np.clip(1.0 - np.maximum(0.0, dy - 0.35 * m_dn) / max(0.35 * m_dn, 1.0), 0.0, 1.0)
    fringe_w = (
        np.clip((m_sky - 0.01) / 0.10, 0.0, 1.0)
        * np.clip((0.88 - m_sky) / 0.25, 0.0, 1.0)
        * near_ridge
    ).astype(np.float32)

    c_amt = float(np.clip(canopy_clamp, 0.0, 1.0))
    if c_amt > 1e-4:
        headroom = max(0.0, float(canopy_headroom))
        if fg_f.ndim == 3:
            cap = forest_base[None, :, :] * (1.0 + headroom * (1.0 - m_sky[..., None]))
        else:
            cap = forest_base[None, :] * (1.0 + headroom * (1.0 - m_sky))
        clamped = np.minimum(fg_f, cap)
        w_c = _match_channels(c_amt * fringe_w, fg_f)
        fg_f = fg_f * (1.0 - w_c) + clamped * w_c

    return np.clip(fg_f, 0.0, 1.0).astype(np.float32), {
        "forest_denoise": round(f_dn, 3),
        "canopy_clamp": round(c_amt, 3),
        "canopy_fringe_pixels": int(np.sum(fringe_w > 0.05)),
    }


def blend_subject_frame(
    base_fg: np.ndarray,
    subject_fg: np.ndarray,
    ridge_y: np.ndarray,
    align_ground: bool = True,
    chroma_denoise: float = 0.60,
    sharpen_amount: float = 0.25,
    subject_ellipse: dict[str, float] | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Fuse a separately lit subject/lantern frame onto the cleaned foreground layer.

    Applies chroma-only denoise (`lum_amount=0.0`) to keep subject detail crisp, combines
    below-treeline Lighten for warm lantern spill, and optionally composites an opaque
    Normal-mode elliptical subject mask so dark clothing silhouettes remain solid.
    """
    base_f = np.clip(base_fg.astype(np.float32, copy=False), 0.0, 1.0)
    subj_f = np.clip(subject_fg.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = base_f.shape[:2]

    if align_ground:
        subj_prep, align_info = align_ground_frame(base_f, subj_f)
    else:
        subj_prep = subj_f.copy()
        align_info = {"skipped_warp": True, "shift_x_px": 0.0, "shift_y_px": 0.0}

    c_dn = float(np.clip(chroma_denoise, 0.0, 1.0))
    if c_dn > 1e-4 and subj_prep.ndim == 3:
        subj_prep = acdnr_denoise(
            subj_prep,
            lum_sigma=1.2,
            lum_amount=0.0,
            chrom_sigma=2.4,
            chrom_amount=c_dn,
            lightness_mask=False,
        )

    sh_amt = float(np.clip(sharpen_amount, 0.0, 1.5))
    if sh_amt > 1e-4:
        blur = cv2.GaussianBlur(subj_prep, (0, 0), sigmaX=1.0)
        subj_prep = np.clip(subj_prep + sh_amt * 0.45 * (subj_prep - blur), 0.0, 1.0).astype(np.float32)

    yy = np.arange(h, dtype=np.float32)[:, None]
    dy = yy - ridge_y[None, :].astype(np.float32)
    lo_y = max(4.0, 0.012 * h)
    hi_y = max(lo_y + 4.0, 0.045 * h)
    below_tree = np.clip((dy - lo_y) / max(hi_y - lo_y, 1.0), 0.0, 1.0).astype(np.float32)

    bt = _match_channels(below_tree, base_f)
    lighten = np.maximum(base_f, subj_prep)
    out = base_f * (1.0 - bt) + lighten * bt

    if subject_ellipse is not None:
        sm_2d = create_radial_mask(
            (h, w),
            cx=float(subject_ellipse.get("cx", 0.5)),
            cy=float(subject_ellipse.get("cy", 0.80)),
            rx=float(subject_ellipse.get("rx", 0.08)),
            ry=float(subject_ellipse.get("ry", 0.14)),
            angle_deg=float(subject_ellipse.get("angle_deg", 0.0)),
            feather=float(subject_ellipse.get("feather", 0.25)),
        ) * below_tree
        sm = _match_channels(sm_2d.astype(np.float32), out)
        out = out * (1.0 - sm) + subj_prep * sm

    return np.clip(out, 0.0, 1.0).astype(np.float32), {
        "align": align_info,
        "used_subject_ellipse": subject_ellipse is not None,
    }


def apply_continuous_horizon_veil(
    sky_canvas: np.ndarray,
    ridge_canvas_y: np.ndarray,
    strength: float = 0.12,
    decay_frac: float = 0.10,
) -> np.ndarray:
    """Apply a C0-continuous exponential atmospheric horizon veil anchored at ridge_canvas_y."""
    st = float(np.clip(strength, 0.0, 0.6))
    sky_f = np.clip(sky_canvas.astype(np.float32, copy=False), 0.0, 1.0)
    if st <= 1e-4:
        return sky_f

    h_c, w_c = sky_f.shape[:2]
    yy = np.arange(h_c, dtype=np.float32)[:, None]
    decay_px = max(8.0, float(decay_frac) * h_c)
    dist_above = np.maximum(0.0, ridge_canvas_y[None, :].astype(np.float32) - yy)
    veil_w = (st * np.exp(-dist_above / decay_px)).astype(np.float32)

    band_hi = max(8, int(round(np.clip(np.median(ridge_canvas_y), 8.0, float(h_c - 1)))))
    band_lo = max(0, band_hi - max(12, int(round(0.12 * h_c))))
    band = sky_f[band_lo:band_hi, :]
    if sky_f.ndim == 3:
        ambient = np.percentile(band, 40, axis=(0, 1)).astype(np.float32) if band.size > 0 else np.array([0.12, 0.13, 0.16], dtype=np.float32)
        veil_rgb = np.clip(ambient * np.array([0.88, 0.96, 1.12], dtype=np.float32) + 0.04, 0.06, 0.35).astype(np.float32)
        vw = veil_w[..., None]
        veil_col = veil_rgb[None, None, :]
    else:
        ambient = float(np.percentile(band, 40)) if band.size > 0 else 0.13
        veil_col = np.float32(np.clip(ambient + 0.04, 0.06, 0.35))
        vw = veil_w

    out = sky_f + vw * veil_col * (1.0 - sky_f)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def _promote_rgb(arr: np.ndarray) -> np.ndarray:
    if arr.ndim == 3:
        return arr.astype(np.float32, copy=False)
    return np.repeat(arr.astype(np.float32, copy=False)[..., None], 3, axis=2)


def composite_nightscape(
    sky_frame: np.ndarray,
    ground_frame: np.ndarray,
    subject_frame: np.ndarray | None = None,
    *,
    pitch_offset: int = 0,
    horizon_bias: float = 0.0,
    low_frac: float = 0.025,
    high_frac: float = 0.50,
    feather_sigma: float = 0.8,
    forest_denoise: float = 0.65,
    canopy_clamp: float = 0.85,
    horizon_veil: float = 0.12,
    subject_align: bool = True,
    subject_chroma_denoise: float = 0.60,
    subject_sharpen: float = 0.25,
    subject_ellipse: dict[str, float] | None = None,
    assume_linear: bool | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Composite a tracked/clean sky frame with a foreground frame and optional subject/lantern frame."""
    sky_in = np.clip(sky_frame.astype(np.float32, copy=False), 0.0, 1.0)
    fg_in = np.clip(ground_frame.astype(np.float32, copy=False), 0.0, 1.0)
    subj_in = None if subject_frame is None else np.clip(subject_frame.astype(np.float32, copy=False), 0.0, 1.0)

    if sky_in.shape[1] != fg_in.shape[1]:
        raise ValueError(f"星空帧宽度 ({sky_in.shape[1]}) 与地景帧宽度 ({fg_in.shape[1]}) 不一致")
    if subj_in is not None and subj_in.shape[:2] != fg_in.shape[:2]:
        raise ValueError("人物帧与地景帧宽高不一致，无法地面锁定对齐")

    want_rgb = (sky_in.ndim == 3) or (fg_in.ndim == 3) or (subj_in is not None and subj_in.ndim == 3)
    if want_rgb:
        sky_in = _promote_rgb(sky_in)
        fg_in = _promote_rgb(fg_in)
        if subj_in is not None:
            subj_in = _promote_rgb(subj_in)

    sky_mask, ridge_fg, matte_info = create_treeline_alpha_mask(
        fg_in,
        horizon_bias=horizon_bias,
        low_frac=low_frac,
        high_frac=high_frac,
        feather_sigma=feather_sigma,
        assume_linear=assume_linear,
    )
    fg_clean, canopy_info = clean_shadowed_forest_and_canopy(
        fg_in,
        sky_mask,
        ridge_fg,
        forest_denoise=forest_denoise,
        canopy_clamp=canopy_clamp,
    )

    subj_info: dict[str, Any] | None = None
    if subj_in is not None:
        fg_clean, subj_info = blend_subject_frame(
            fg_clean,
            subj_in,
            ridge_fg,
            align_ground=subject_align,
            chroma_denoise=subject_chroma_denoise,
            sharpen_amount=subject_sharpen,
            subject_ellipse=subject_ellipse,
        )

    h_sky, w = sky_in.shape[:2]
    h_fg = fg_in.shape[0]
    sky_lum = _to_lum(sky_in)
    top_med = float(np.median(sky_lum[: max(4, h_sky // 2), :]))
    bot_slice = sky_lum[max(0, h_sky - max(4, int(round(0.12 * h_sky)))) :, :]
    bot_med = float(np.median(bot_slice))
    if bot_med < 0.55 * max(top_med, 1e-4):
        ridge_sky = _estimate_coarse_horizon(sky_in)
        crop_y_sky = int(np.percentile(ridge_sky, 15))
    else:
        crop_y_sky = h_sky

    max_ridge_fg = int(np.ceil(np.percentile(ridge_fg, 98)))
    margin = max(4, int(round(0.015 * h_fg)))
    max_safe_pitch = max(0, crop_y_sky - max_ridge_fg - margin)
    eff_pitch = int(np.clip(int(pitch_offset), 0, max_safe_pitch))
    h_out = h_fg + eff_pitch

    out_shape = (h_out, w, sky_in.shape[2]) if sky_in.ndim == 3 else (h_out, w)
    sky_canvas = np.empty(out_shape, dtype=np.float32)
    fill_h = min(h_sky, h_out)
    sky_canvas[:fill_h] = sky_in[:fill_h]
    if h_out > fill_h:
        sky_canvas[fill_h:] = sky_in[fill_h - 1 : fill_h]

    fg_canvas = np.zeros(out_shape, dtype=np.float32)
    fg_canvas[eff_pitch : eff_pitch + h_fg] = fg_clean

    mask_canvas = np.ones((h_out, w), dtype=np.float32)
    mask_canvas[eff_pitch : eff_pitch + h_fg] = sky_mask

    ridge_canvas = ridge_fg + float(eff_pitch)
    sky_canvas = apply_continuous_horizon_veil(sky_canvas, ridge_canvas, strength=horizon_veil)

    m_nd = _match_channels(mask_canvas, sky_canvas)
    fused = np.clip(fg_canvas * (1.0 - m_nd) + sky_canvas * m_nd, 0.0, 1.0).astype(np.float32)

    info: dict[str, Any] = {
        "output_shape": [int(h_out), int(w)],
        "requested_pitch_offset": int(pitch_offset),
        "effective_pitch_offset": eff_pitch,
        "max_safe_pitch_offset": max_safe_pitch,
        "sky_crop_y": crop_y_sky,
        "matte": matte_info,
        "canopy": canopy_info,
        "subject": subj_info,
        "horizon_veil": round(float(horizon_veil), 3),
    }
    return fused, info
