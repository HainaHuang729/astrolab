"""Multi-panel astrophotography Mosaic stitching (star registration + gradient matching + distance feathering)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import cv2
import numpy as np
from scipy.spatial import cKDTree

from backend.engine.io_handler import generate_synthetic_nebula
from backend.engine.preprocess import _triangle_descriptors, detect_stars


def _match_affine_to_anchor(
    src_img: np.ndarray,
    anchor_stars: list[dict[str, float]],
    src_stars: list[dict[str, float]],
) -> tuple[np.ndarray, int]:
    """Estimate 2x3 similarity transform mapping src_img -> anchor coordinate frame."""
    f_anc, t_anc = _triangle_descriptors(anchor_stars, limit=32)
    f_src, t_src = _triangle_descriptors(src_stars, limit=32)
    if len(f_anc) < 3 or len(f_src) < 3:
        raise ValueError("拼接面板间公共星点不足，无法自动配准")

    tree = cKDTree(f_anc)
    dists, idxs = tree.query(f_src, distance_upper_bound=0.018)

    votes: dict[tuple[int, int], int] = defaultdict(int)
    for s_i, (dist, a_i) in enumerate(zip(dists, idxs)):
        if not np.isfinite(dist) or a_i >= len(t_anc):
            continue
        sv1, sv2, sv3 = t_src[s_i]
        av1, av2, av3 = t_anc[a_i]
        votes[(sv1, av1)] += 1
        votes[(sv2, av2)] += 1
        votes[(sv3, av3)] += 1

    if len(votes) < 4:
        raise ValueError("拼接面板重叠区三角形星点匹配失败")

    pairs = sorted(votes.items(), key=lambda kv: -kv[1])[:48]
    src_pts = np.array([[src_stars[si]["x"], src_stars[si]["y"]] for (si, _), _ in pairs], dtype=np.float32)
    dst_pts = np.array([[anchor_stars[ai]["x"], anchor_stars[ai]["y"]] for (_, ai), _ in pairs], dtype=np.float32)

    mat, inliers = cv2.estimateAffinePartial2D(
        src_pts, dst_pts, method=cv2.RANSAC, ransacReprojThreshold=3.0, maxIters=2500
    )
    if mat is None or inliers is None or int(np.sum(inliers)) < 4:
        raise ValueError("拼接面板 RANSAC 几何变换收敛失败")
    return mat, int(np.sum(inliers))


def _match_overlap_photometry(
    panel: np.ndarray,
    panel_mask: np.ndarray,
    ref_canvas: np.ndarray,
    ref_mask: np.ndarray,
) -> np.ndarray:
    """Match panel linear offset & scale to accumulated mosaic inside overlap region."""
    overlap = panel_mask & ref_mask
    if int(np.sum(overlap)) < 64:
        return panel

    out = panel.copy()
    if out.ndim == 2:
        p_vals = out[overlap]
        r_vals = ref_canvas[overlap]
        p_med = float(np.median(p_vals))
        r_med = float(np.median(r_vals))
        p_mad = max(float(np.median(np.abs(p_vals - p_med))) * 1.4826, 1e-5)
        r_mad = max(float(np.median(np.abs(r_vals - r_med))) * 1.4826, 1e-5)
        gain = float(np.clip(r_mad / p_mad, 0.7, 1.4))
        out = np.where(panel_mask, np.clip(r_med + (out - p_med) * gain, 0.0, 1.0), 0.0)
        return out.astype(np.float32)

    for c in range(out.shape[2]):
        p_vals = out[..., c][overlap]
        r_vals = ref_canvas[..., c][overlap]
        p_med = float(np.median(p_vals))
        r_med = float(np.median(r_vals))
        p_mad = max(float(np.median(np.abs(p_vals - p_med))) * 1.4826, 1e-5)
        r_mad = max(float(np.median(np.abs(r_vals - r_med))) * 1.4826, 1e-5)
        gain = float(np.clip(r_mad / p_mad, 0.7, 1.4))
        out[..., c] = np.where(panel_mask, np.clip(r_med + (out[..., c] - p_med) * gain, 0.0, 1.0), 0.0)
    return out.astype(np.float32)


def _poisson_blend_mosaic(
    warped_panels: list[np.ndarray],
    panel_covs: list[np.ndarray],
    panel_weights: list[np.ndarray],
    base_mosaic: np.ndarray,
) -> np.ndarray:
    """Solve Neumann 2D Poisson equation via DCT over blended panel gradients for seamless mosaic stitching."""
    from scipy.fft import dctn, idctn

    h, w = base_mosaic.shape[:2]
    is_rgb = base_mosaic.ndim == 3
    n_ch = base_mosaic.shape[2] if is_rgb else 1

    # Eigenvalues of discrete 5-point Laplacian with Neumann BCs for DCT-II
    iy = np.arange(h, dtype=np.float64)[:, None]
    ix = np.arange(w, dtype=np.float64)[None, :]
    denom = 2.0 * np.cos(np.pi * iy / max(h, 1)) + 2.0 * np.cos(np.pi * ix / max(w, 1)) - 4.0
    denom[0, 0] = 1.0

    w_sum = np.zeros((h, w), dtype=np.float64)
    for cov, wt in zip(panel_covs, panel_weights):
        w_sum += np.where(cov, wt, 0.0)
    w_safe = np.maximum(w_sum, 1e-6)

    out = np.empty_like(base_mosaic, dtype=np.float32)
    for c in range(n_ch):
        gx_acc = np.zeros((h, w), dtype=np.float64)
        gy_acc = np.zeros((h, w), dtype=np.float64)
        for img, cov, wt in zip(warped_panels, panel_covs, panel_weights):
            plane = (img[..., c] if is_rgb else img).astype(np.float64)
            w_eff = np.where(cov, wt, 0.0)
            gx = np.zeros((h, w), dtype=np.float64)
            gy = np.zeros((h, w), dtype=np.float64)
            same_x = cov[:, :-1] & cov[:, 1:]
            same_y = cov[:-1, :] & cov[1:, :]
            gx[:, :-1] = np.where(same_x, plane[:, 1:] - plane[:, :-1], 0.0)
            gy[:-1, :] = np.where(same_y, plane[1:, :] - plane[:-1, :], 0.0)
            gx_acc += gx * w_eff
            gy_acc += gy * w_eff

        gx_blend = gx_acc / w_safe
        gy_blend = gy_acc / w_safe

        # Backward divergence div(G)
        div = np.zeros((h, w), dtype=np.float64)
        div[:, 0] = gx_blend[:, 0]
        div[:, 1:] = gx_blend[:, 1:] - gx_blend[:, :-1]
        div[0, :] += gy_blend[0, :]
        div[1:, :] += gy_blend[1:, :] - gy_blend[:-1, :]

        rhs_dct = dctn(div, type=2, norm="ortho")
        u_dct = rhs_dct / denom
        u_dct[0, 0] = 0.0
        solved = idctn(u_dct, type=2, norm="ortho")

        ref_plane = (base_mosaic[..., c] if is_rgb else base_mosaic).astype(np.float64)
        valid_mask = w_sum > 1e-6
        if np.any(valid_mask):
            offset = float(np.median(ref_plane[valid_mask] - solved[valid_mask]))
            solved = np.where(valid_mask, solved + offset, 0.0)
        if is_rgb:
            out[..., c] = np.clip(solved, 0.0, 1.0).astype(np.float32)
        else:
            out = np.clip(solved, 0.0, 1.0).astype(np.float32)
    return out


def stitch_mosaic(
    panels: list[tuple[str, np.ndarray]],
    feather_px: int = 48,
    match_gradients: bool = True,
    blend_mode: str = "feather",
) -> tuple[np.ndarray, dict[str, Any]]:
    """Register overlapping panels and blend seamlessly via distance feathering or Poisson gradient fusion."""
    if len(panels) < 2:
        raise ValueError("马赛克拼接至少需要 2 张存在重叠区的面板图像")

    # Normalize channel count to match first panel (promote mono to RGB if mixed)
    max_ch = max(1 if arr.ndim == 2 else arr.shape[2] for _, arr in panels)
    norm_panels: list[tuple[str, np.ndarray]] = []
    for name, arr in panels:
        if max_ch == 3 and arr.ndim == 2:
            norm_panels.append((name, np.repeat(arr[..., None], 3, axis=2).astype(np.float32)))
        else:
            norm_panels.append((name, arr.astype(np.float32, copy=False)))

    anchor_name, anchor_img = norm_panels[0]
    anchor_stars = detect_stars(anchor_img, threshold_sigma=4.8, max_stars=100)

    transforms: list[np.ndarray] = [np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)]
    panel_diag: list[dict[str, Any]] = [
        {"filename": anchor_name, "role": "锚点面板", "stars": len(anchor_stars), "inliers": len(anchor_stars)}
    ]

    from backend.engine.jobs import check_cancel, report_job_progress

    report_job_progress(0.20, "面板星点检测与几何配准", anchor_name)
    for p_idx, (name, img) in enumerate(norm_panels[1:], start=2):
        check_cancel()
        report_job_progress(0.20 + 0.30 * (p_idx / len(norm_panels)), "面板星点检测与几何配准", name)
        stars = detect_stars(img, threshold_sigma=4.8, max_stars=100)
        mat, inliers = _match_affine_to_anchor(img, anchor_stars, stars)
        transforms.append(mat)
        panel_diag.append(
            {"filename": name, "role": "已拼接", "stars": len(stars), "inliers": inliers}
        )

    # Compute unified bounding box across all panels
    all_corners = []
    for (_, img), mat in zip(norm_panels, transforms):
        ph, pw = img.shape[:2]
        corners = np.array([[0, 0, 1], [pw, 0, 1], [pw, ph, 1], [0, ph, 1]], dtype=np.float64)
        proj = (mat @ corners.T).T
        all_corners.append(proj)
    stacked_c = np.vstack(all_corners)
    min_x = int(np.floor(np.min(stacked_c[:, 0])))
    max_x = int(np.ceil(np.max(stacked_c[:, 0])))
    min_y = int(np.floor(np.min(stacked_c[:, 1])))
    max_y = int(np.ceil(np.max(stacked_c[:, 1])))

    out_w = min(8192, max(16, max_x - min_x))
    out_h = min(8192, max(16, max_y - min_y))

    acc_num = np.zeros((out_h, out_w, max_ch) if max_ch == 3 else (out_h, out_w), dtype=np.float64)
    acc_den = np.zeros((out_h, out_w), dtype=np.float64)
    acc_mask = np.zeros((out_h, out_w), dtype=bool)
    feather = max(8.0, float(feather_px))
    warped_list: list[np.ndarray] = []
    cov_list: list[np.ndarray] = []
    wt_list: list[np.ndarray] = []

    for m_idx, ((pname, img), mat) in enumerate(zip(norm_panels, transforms), start=1):
        check_cancel()
        report_job_progress(0.55 + 0.35 * (m_idx / len(norm_panels)), "重投影测光匹配与羽化融合", pname)
        ph, pw = img.shape[:2]
        shifted_mat = mat.copy()
        shifted_mat[0, 2] -= min_x
        shifted_mat[1, 2] -= min_y

        warped = cv2.warpAffine(
            img, shifted_mat, (out_w, out_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0
        )
        src_mask = np.ones((ph, pw), dtype=np.uint8) * 255
        warped_mask_u8 = cv2.warpAffine(
            src_mask, shifted_mat, (out_w, out_h), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0
        )
        cov = warped_mask_u8 > 127

        if match_gradients and np.any(acc_mask):
            current_mosaic = np.where(
                acc_mask[..., None] if max_ch == 3 else acc_mask,
                acc_num / np.maximum(acc_den[..., None] if max_ch == 3 else acc_den, 1e-6),
                0.0,
            ).astype(np.float32)
            warped = _match_overlap_photometry(warped, cov, current_mosaic, acc_mask)

        dist = cv2.distanceTransform(warped_mask_u8, cv2.DIST_L2, 5).astype(np.float64)
        weight = np.where(cov, np.clip(dist / feather, 0.02, 1.0), 0.0)
        warped_list.append(warped)
        cov_list.append(cov)
        wt_list.append(weight)

        if max_ch == 3:
            acc_num += warped.astype(np.float64) * weight[..., None]
        else:
            acc_num += warped.astype(np.float64) * weight
        acc_den += weight
        acc_mask |= cov

    if max_ch == 3:
        mosaic = np.where(acc_den[..., None] > 1e-6, acc_num / np.maximum(acc_den[..., None], 1e-6), 0.0)
    else:
        mosaic = np.where(acc_den > 1e-6, acc_num / np.maximum(acc_den, 1e-6), 0.0)
    mosaic_f32 = np.clip(mosaic, 0.0, 1.0).astype(np.float32)

    mode = blend_mode.lower().strip()
    if mode == "poisson":
        mosaic_f32 = _poisson_blend_mosaic(warped_list, cov_list, wt_list, mosaic_f32)

    return mosaic_f32, {
        "width": out_w,
        "height": out_h,
        "panels_placed": len(norm_panels),
        "blend_mode": mode,
        "panels": panel_diag,
    }


def generate_synthetic_mosaic_panels(seed: int = 24) -> list[tuple[str, np.ndarray]]:
    """Generate two overlapping 440x360 panels from a 680x440 nebula field for mosaic demo/testing."""
    wide, _ = generate_synthetic_nebula(width=680, height=440, seed=seed)
    p1 = wide[40:400, 10:450].copy()  # left panel (440x360)

    # Right panel shifted & slightly rotated + subtle sky pedestal offset to test gradient matching
    p2_raw = wide[40:400, 230:670].copy()
    mat = cv2.getRotationMatrix2D((220.0, 180.0), 0.8, 1.0)
    p2 = cv2.warpAffine(p2_raw, mat, (440, 360), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    p2 = np.clip(p2 * 1.06 + 0.008, 0.0, 1.0).astype(np.float32)
    return [("Mosaic_Panel_West.fits", p1), ("Mosaic_Panel_East.fits", p2)]
