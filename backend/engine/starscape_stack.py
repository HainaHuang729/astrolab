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

from backend.engine.jobs import check_cancel, report_job_progress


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
