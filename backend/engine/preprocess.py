"""Pre-processing pipeline (WBPP 2.x): calibration, Dark optimization, SubframeSelector, LocalNorm, FastIntegration, Drizzle."""

from __future__ import annotations

import ast
import math
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter, median_filter
from scipy.optimize import minimize_scalar
from scipy.spatial import cKDTree

from backend.engine.wbpp_inputs import FrameSource, read_wbpp_frame, save_wbpp_frame


def build_master_frame(frames: list[np.ndarray], method: str = "median") -> np.ndarray:
    """Combine calibration frames (Bias, Dark, Flat, FlatDark) into a master frame."""
    if not frames:
        raise ValueError("校准帧列表为空")
    stack = np.stack([f.astype(np.float32, copy=False) for f in frames], axis=0)
    if method == "mean":
        return np.clip(np.mean(stack, axis=0), 0.0, 1.0).astype(np.float32)
    return np.clip(np.median(stack, axis=0), 0.0, 1.0).astype(np.float32)


def _optimize_dark_scale(base_light: np.ndarray, dark_signal: np.ndarray) -> float:
    """Estimate optimal Dark scaling factor k by minimizing high-pass thermal/hot-pixel residual."""
    h, w = base_light.shape[:2]
    # Use up to 512x512 center crop at full pixel resolution so single hot pixels are preserved
    y0, y1 = max(0, h // 2 - 256), min(h, h // 2 + 256)
    x0, x1 = max(0, w // 2 - 256), min(w, w // 2 + 256)
    l_crop = base_light[y0:y1, x0:x1]
    d_crop = dark_signal[y0:y1, x0:x1]
    if l_crop.ndim == 3:
        l_crop = 0.2126 * l_crop[..., 0] + 0.7152 * l_crop[..., 1] + 0.0722 * l_crop[..., 2]
        d_crop = 0.2126 * d_crop[..., 0] + 0.7152 * d_crop[..., 1] + 0.0722 * d_crop[..., 2]

    # High-pass filter isolates pixel-level dark pattern & hot pixels while canceling smooth nebula/vignetting
    hp_l = l_crop - median_filter(l_crop, size=3, mode="reflect")
    hp_d = d_crop - median_filter(d_crop, size=3, mode="reflect")
    if float(np.std(hp_d)) < 1e-6:
        return 1.0

    def _loss(k: float) -> float:
        return float(np.mean(np.abs(hp_l - float(k) * hp_d)))

    opt = minimize_scalar(_loss, bounds=(0.2, 2.5), method="bounded")
    return float(opt.x) if opt.success else 1.0


class CalibrationShapeError(ValueError):
    """A supplied calibration frame and the light use different pixel grids."""


def calibrate_light(
    light: np.ndarray,
    master_bias: np.ndarray | None = None,
    master_dark: np.ndarray | None = None,
    master_flat: np.ndarray | None = None,
    master_flat_dark: np.ndarray | None = None,
    dark_optimization: bool = False,
    pedestal: float = 0.0,
    *,
    light_name: str = "Light",
) -> np.ndarray:
    """Calibrate light frame with Bias, Dark (optional thermal scaling), Flat/FlatDark, and output pedestal."""
    for role, master in (("Dark", master_dark), ("Bias", master_bias),
                         ("Flat", master_flat), ("FlatDark", master_flat_dark)):
        if master is not None and master.shape != light.shape:
            raise CalibrationShapeError(
                f"{light_name} {light.shape} 与 {role} 校准帧 {master.shape} 的尺寸或通道不匹配"
            )
    work = light.astype(np.float32, copy=True)

    if master_dark is not None:
        if dark_optimization:
            if master_bias is not None:
                work = work - master_bias
                dark_sig = master_dark - master_bias
            else:
                dark_sig = master_dark
            k = _optimize_dark_scale(work, dark_sig)
            work = work - k * dark_sig
        else:
            work = work - master_dark
    elif master_bias is not None:
        work = work - master_bias

    if master_flat is not None:
        flat_corr = master_flat.astype(np.float32, copy=True)
        if master_flat_dark is not None:
            flat_corr = np.maximum(flat_corr - master_flat_dark, 1e-4)
        elif master_bias is not None:
            flat_corr = np.maximum(flat_corr - master_bias, 1e-4)

        if flat_corr.ndim == 2:
            norm = max(float(np.median(flat_corr)), 1e-4)
            work = work / np.maximum(flat_corr / norm, 1e-4)
        else:
            for c in range(flat_corr.shape[2]):
                norm = max(float(np.median(flat_corr[..., c])), 1e-4)
                work[..., c] = work[..., c] / np.maximum(flat_corr[..., c] / norm, 1e-4)

    if pedestal > 0.0:
        work = work + float(pedestal)

    return np.clip(work, 0.0, 1.0).astype(np.float32)


def cosmetic_correction(
    img: np.ndarray,
    hot_sigma: float = 5.0,
    cold_sigma: float = 5.0,
) -> np.ndarray:
    """Detect and replace isolated hot/cold pixels with 3x3 local median."""
    def _clean_plane(p: np.ndarray) -> np.ndarray:
        med_local = median_filter(p, size=3, mode="reflect")
        diff = p - med_local
        mad = max(float(np.median(np.abs(diff))) * 1.4826, 1e-5)
        bad = (diff > float(hot_sigma) * mad) | (diff < -float(cold_sigma) * mad)
        return np.where(bad, med_local, p).astype(np.float32)

    if img.ndim == 2:
        return _clean_plane(img)
    out = np.empty_like(img, dtype=np.float32)
    for c in range(img.shape[2]):
        out[..., c] = _clean_plane(img[..., c])
    return out


def debayer(mono_img: np.ndarray, pattern: str = "RGGB") -> np.ndarray:
    """Debayer a 2D Bayer CFA float32 frame into RGB float32 using OpenCV."""
    if mono_img.ndim != 2:
        return mono_img.astype(np.float32, copy=False)
    code_map = {
        "RGGB": cv2.COLOR_BAYER_BG2RGB,
        "BGGR": cv2.COLOR_BAYER_RG2RGB,
        "GRBG": cv2.COLOR_BAYER_GB2RGB,
        "GBRG": cv2.COLOR_BAYER_GR2RGB,
    }
    code = code_map.get(pattern.upper())
    if code is None:
        raise ValueError(f"不支持的 Bayer 排列: {pattern}")
    u16 = np.clip(mono_img * 65535.0 + 0.5, 0, 65535).astype(np.uint16)
    rgb16 = cv2.cvtColor(u16, code)
    return (rgb16.astype(np.float32) / 65535.0).astype(np.float32)


def detect_stars(
    img: np.ndarray,
    threshold_sigma: float = 5.5,
    max_stars: int = 80,
) -> list[dict[str, float]]:
    """Detect stars with subpixel centroids, flux, FWHM, and elongation eccentricity."""
    lum = (
        img.astype(np.float32, copy=False)
        if img.ndim == 2
        else (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)
    )
    h, w = lum.shape
    smooth = gaussian_filter(lum, sigma=1.3)
    bg_med = float(np.median(smooth))
    bg_mad = max(float(np.median(np.abs(smooth - bg_med))) * 1.4826, 1e-5)
    bg_sub = smooth - bg_med
    thresh = float(threshold_sigma) * bg_mad

    local_max = maximum_filter(bg_sub, size=9, mode="constant")
    peaks = (bg_sub == local_max) & (bg_sub > thresh)
    peaks[:6, :] = False
    peaks[-6:, :] = False
    peaks[:, :6] = False
    peaks[:, -6:] = False

    ys, xs = np.where(peaks)
    if len(xs) == 0:
        return []

    peak_vals = bg_sub[ys, xs]
    order = np.argsort(-peak_vals)[: max_stars * 2]

    stars: list[dict[str, float]] = []
    raw_sub = np.maximum(lum - bg_med, 0.0)
    for idx in order:
        px, py = int(xs[idx]), int(ys[idx])
        x0, x1 = max(0, px - 4), min(w, px + 5)
        y0, y1 = max(0, py - 4), min(h, py + 5)
        patch = raw_sub[y0:y1, x0:x1]
        total_flux = float(np.sum(patch))
        if total_flux <= 1e-6:
            continue
        gy, gx = np.mgrid[y0:y1, x0:x1]
        cx = float(np.sum(gx * patch) / total_flux)
        cy = float(np.sum(gy * patch) / total_flux)
        dx = gx - cx
        dy = gy - cy
        mu20 = float(np.sum((dx * dx) * patch) / total_flux)
        mu02 = float(np.sum((dy * dy) * patch) / total_flux)
        mu11 = float(np.sum((dx * dy) * patch) / total_flux)
        var_r = mu20 + mu02
        fwhm = 2.355 * float(np.sqrt(max(var_r * 0.5, 0.2)))
        diff = mu20 - mu02
        rad = float(np.hypot(diff, 2.0 * mu11))
        lam1 = max((mu20 + mu02 + rad) * 0.5, 1e-6)
        lam2 = max((mu20 + mu02 - rad) * 0.5, 1e-6)
        ecc = float(np.sqrt(max(0.0, 1.0 - lam2 / lam1)))
        if 1.0 <= fwhm <= 14.0:
            stars.append(
                {
                    "x": cx,
                    "y": cy,
                    "flux": total_flux,
                    "fwhm": fwhm,
                    "eccentricity": ecc,
                }
            )
        if len(stars) >= max_stars:
            break

    return stars


def measure_subframe_quality(img: np.ndarray, stars: list[dict[str, float]] | None = None) -> dict[str, Any]:
    """Compute SubframeSelector-style metrics (FWHM, eccentricity, noise MAD, quality score)."""
    lum = (
        img.astype(np.float32, copy=False)
        if img.ndim == 2
        else (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)
    )
    h, w = lum.shape
    step = max(1, min(h, w) // 256)
    sample = lum[::step, ::step]
    bg_med = float(np.median(sample))
    noise_mad = max(float(np.median(np.abs(sample - bg_med))) * 1.4826, 1e-6)

    det = stars if stars is not None else detect_stars(img, threshold_sigma=5.5, max_stars=80)
    star_count = len(det)
    med_fwhm = float(np.median([s["fwhm"] for s in det])) if det else 0.0
    med_ecc = float(np.median([s.get("eccentricity", 0.0) for s in det])) if det else 0.0
    med_flux = float(np.median([s.get("flux", 0.05) for s in det])) if det else 0.01

    score = float(
        max(star_count, 1)
        / ((max(med_fwhm, 1.2) ** 2) * max(noise_mad * 1000.0, 0.2) * (1.0 + med_ecc))
    )
    # PixInsight WBPP PSFSignalWeight: SNR^2 / PSF_area / (1 + 0.5 * ecc)
    psf_signal_weight = float(
        ((med_flux / (max(noise_mad, 1e-5) * max(med_fwhm, 1.0))) ** 2)
        / (1.0 + 0.5 * med_ecc)
        * 1e-4
    )
    return {
        "star_count": star_count,
        "median_fwhm": round(med_fwhm, 3),
        "median_eccentricity": round(med_ecc, 3),
        "noise_mad": round(noise_mad, 6),
        "bg_median": round(bg_med, 6),
        "quality_score": round(score, 4),
        "psf_signal_weight": round(max(psf_signal_weight, 1e-4), 4),
    }


_SAFE_BINOPS: dict[type[ast.AST], Any] = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Pow: lambda a, b: a ** b,
}
_SAFE_UNARYOPS: dict[type[ast.AST], Any] = {
    ast.UAdd: lambda a: +a,
    ast.USub: lambda a: -a,
}
_SAFE_FUNCS: dict[str, Any] = {
    "min": min,
    "max": max,
    "abs": abs,
    "sqrt": math.sqrt,
    "log": math.log,
    "exp": math.exp,
}


def evaluate_subframe_formula(formula: str, metrics: dict[str, Any]) -> float:
    """Safely evaluate a custom SubframeSelector weight expression using AST node whitelisting."""
    expr_str = (formula or "").strip()
    if not expr_str:
        raise ValueError("权重公式不能为空")
    try:
        tree = ast.parse(expr_str, mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"权重公式语法错误: {exc}") from exc

    fwhm = max(float(metrics.get("median_fwhm", 0.0) or 0.0), 0.5)
    ecc = max(float(metrics.get("median_eccentricity", 0.0) or 0.0), 0.0)
    stars = float(metrics.get("star_count", 0) or 0)
    noise = max(float(metrics.get("noise_mad", 1e-4) or 1e-4), 1e-6)
    med = float(metrics.get("bg_median", 0.0) or 0.0)
    snr = float(metrics.get("psf_signal_weight", 1.0) or 1.0)
    env: dict[str, float] = {
        "FWHM": fwhm,
        "ECC": ecc,
        "STARS": stars,
        "SNR": snr,
        "NOISE": noise,
        "MEDIAN": med,
    }

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                return float(node.value)
            raise ValueError("公式仅支持数值常量")
        if isinstance(node, ast.Name):
            key = node.id.upper()
            if key in env:
                return env[key]
            raise ValueError(f"未知或受限变量: {node.id} (可用: FWHM, ECC, STARS, SNR, NOISE, MEDIAN)")
        if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_UNARYOPS:
            return float(_SAFE_UNARYOPS[type(node.op)](_eval(node.operand)))
        if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_BINOPS:
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Div) and abs(right) < 1e-12:
                raise ValueError("公式计算出现除以零")
            return float(_SAFE_BINOPS[type(node.op)](left, right))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fname = node.func.id.lower()
            if fname not in _SAFE_FUNCS or node.keywords:
                raise ValueError(f"禁止调用函数: {node.func.id}")
            args = [_eval(a) for a in node.args]
            return float(_SAFE_FUNCS[fname](*args))
        raise ValueError(f"禁止使用的语法结构: {type(node).__name__}")

    val = float(_eval(tree))
    if not math.isfinite(val):
        raise ValueError("权重公式求值结果非有限实数")
    return max(1e-4, val)


def _triangle_descriptors(stars: list[dict[str, float]], limit: int = 28) -> tuple[np.ndarray, list[tuple[int, int, int]]]:
    """Compute scale- and rotation-invariant triangle side-ratio features."""
    pts = np.array([[s["x"], s["y"]] for s in stars[:limit]], dtype=np.float64)
    n = len(pts)
    feats: list[tuple[float, float]] = []
    tris: list[tuple[int, int, int]] = []
    if n < 3:
        return np.empty((0, 2), dtype=np.float64), []

    for i in range(n - 2):
        for j in range(i + 1, n - 1):
            dij = float(np.linalg.norm(pts[i] - pts[j]))
            if dij < 10.0:
                continue
            for k in range(j + 1, n):
                dik = float(np.linalg.norm(pts[i] - pts[k]))
                djk = float(np.linalg.norm(pts[j] - pts[k]))
                sides = sorted([(dij, i, j), (dik, i, k), (djk, j, k)], key=lambda t: t[0])
                d1, d2, d3 = sides[0][0], sides[1][0], sides[2][0]
                if d1 < 8.0 or d3 < 15.0:
                    continue
                all_idx = {i, j, k}
                v1 = (all_idx - {sides[0][1], sides[0][2]}).pop()
                v2 = (all_idx - {sides[1][1], sides[1][2]}).pop()
                v3 = (all_idx - {sides[2][1], sides[2][2]}).pop()
                feats.append((d2 / d3, d1 / d3))
                tris.append((v1, v2, v3))

    return np.asarray(feats, dtype=np.float64), tris


def align_frame(
    target: np.ndarray,
    ref_stars: list[dict[str, float]],
    target_stars: list[dict[str, float]],
    ref_shape: tuple[int, int],
) -> tuple[np.ndarray, dict[str, Any]]:
    """Register target frame onto reference star positions via triangle invariants + RANSAC."""
    h, w = ref_shape
    f_ref, t_ref = _triangle_descriptors(ref_stars)
    f_tgt, t_tgt = _triangle_descriptors(target_stars)

    if len(f_ref) < 3 or len(f_tgt) < 3:
        return target.copy(), {
            "success": False,
            "dx": 0.0,
            "dy": 0.0,
            "angle_deg": 0.0,
            "scale": 1.0,
            "inliers": 0,
            "reason": "星点数量不足",
        }

    tree = cKDTree(f_ref)
    dists, idxs = tree.query(f_tgt, distance_upper_bound=0.015)

    votes: dict[tuple[int, int], int] = defaultdict(int)
    for t_i, (dist, r_i) in enumerate(zip(dists, idxs)):
        if not np.isfinite(dist) or r_i >= len(t_ref):
            continue
        tv1, tv2, tv3 = t_tgt[t_i]
        rv1, rv2, rv3 = t_ref[r_i]
        votes[(tv1, rv1)] += 1
        votes[(tv2, rv2)] += 1
        votes[(tv3, rv3)] += 1

    if len(votes) < 3:
        return target.copy(), {
            "success": False,
            "dx": 0.0,
            "dy": 0.0,
            "angle_deg": 0.0,
            "scale": 1.0,
            "inliers": 0,
            "reason": "星点三角形匹配失败",
        }

    sorted_pairs = sorted(votes.items(), key=lambda kv: -kv[1])[:40]
    src_pts = np.array([[target_stars[ti]["x"], target_stars[ti]["y"]] for (ti, _), _ in sorted_pairs], dtype=np.float32)
    dst_pts = np.array([[ref_stars[ri]["x"], ref_stars[ri]["y"]] for (_, ri), _ in sorted_pairs], dtype=np.float32)

    mat, inliers = cv2.estimateAffinePartial2D(
        src_pts,
        dst_pts,
        method=cv2.RANSAC,
        ransacReprojThreshold=2.5,
        maxIters=2000,
    )
    if mat is None or inliers is None or int(np.sum(inliers)) < 3:
        return target.copy(), {
            "success": False,
            "dx": 0.0,
            "dy": 0.0,
            "angle_deg": 0.0,
            "scale": 1.0,
            "inliers": 0,
            "reason": "RANSAC 变换估计失败",
        }

    aligned = cv2.warpAffine(
        target.astype(np.float32, copy=False),
        mat,
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0.0,
    )
    scale = float(np.hypot(mat[0, 0], mat[1, 0]))
    angle_deg = float(np.degrees(np.arctan2(mat[1, 0], mat[0, 0])))
    cx, cy = w * 0.5, h * 0.5
    new_cx = mat[0, 0] * cx + mat[0, 1] * cy + mat[0, 2]
    new_cy = mat[1, 0] * cx + mat[1, 1] * cy + mat[1, 2]

    return np.clip(aligned, 0.0, 1.0).astype(np.float32), {
        "success": True,
        "dx": round(float(new_cx - cx), 2),
        "dy": round(float(new_cy - cy), 2),
        "angle_deg": round(angle_deg, 3),
        "scale": round(scale, 5),
        "inliers": int(np.sum(inliers)),
        "matrix": mat.tolist(),
    }


def align_frame_tps(
    target: np.ndarray,
    ref_stars: list[dict[str, float]],
    target_stars: list[dict[str, float]],
    ref_shape: tuple[int, int],
) -> tuple[np.ndarray, dict[str, Any]]:
    """2-stage alignment: RANSAC similarity + 2D Thin-Plate Spline (TPS) non-rigid distortion correction."""
    from scipy.interpolate import RBFInterpolator

    affine_out, info = align_frame(target, ref_stars, target_stars, ref_shape)
    if not info.get("success"):
        return affine_out, info

    h, w = ref_shape
    aff_stars = detect_stars(affine_out, threshold_sigma=5.0, max_stars=80)
    if len(ref_stars) < 8 or len(aff_stars) < 8:
        info["tps_applied"] = False
        return affine_out, info

    ref_pts = np.array([[s["x"], s["y"]] for s in ref_stars], dtype=np.float64)
    aff_pts = np.array([[s["x"], s["y"]] for s in aff_stars], dtype=np.float64)
    tree = cKDTree(aff_pts)
    dists, idxs = tree.query(ref_pts, distance_upper_bound=6.5)

    ctrl_ref = []
    ctrl_delta = []
    for ri, (d, ai) in enumerate(zip(dists, idxs)):
        if np.isfinite(d) and ai < len(aff_pts):
            ctrl_ref.append(ref_pts[ri])
            # Source displacement relative to reference pixel: src_x = ref_x + dx
            ctrl_delta.append(aff_pts[ai] - ref_pts[ri])

    if len(ctrl_ref) < 8:
        info["tps_applied"] = False
        return affine_out, info

    src_xy = np.asarray(ctrl_ref, dtype=np.float64)
    dxy = np.asarray(ctrl_delta, dtype=np.float64)
    # Reject isolated false match outliers before fitting TPS
    med_d = np.median(dxy, axis=0)
    keep = np.linalg.norm(dxy - med_d, axis=1) <= 5.5
    if int(np.sum(keep)) < 8:
        info["tps_applied"] = False
        return affine_out, info
    src_xy = src_xy[keep]
    dxy = dxy[keep]

    try:
        rbf = RBFInterpolator(src_xy, dxy, kernel="thin_plate_spline", smoothing=0.8)
    except Exception:
        info["tps_applied"] = False
        return affine_out, info

    gn = 33
    gy_c, gx_c = np.mgrid[0 : h - 1 : complex(0, gn), 0 : w - 1 : complex(0, gn)]
    grid_pts = np.column_stack([gx_c.ravel(), gy_c.ravel()])
    pred_d = rbf(grid_pts).reshape(gn, gn, 2)
    pred_d = np.clip(pred_d, -12.0, 12.0).astype(np.float32)

    dx_full = cv2.resize(pred_d[..., 0], (w, h), interpolation=cv2.INTER_CUBIC)
    dy_full = cv2.resize(pred_d[..., 1], (w, h), interpolation=cv2.INTER_CUBIC)
    yy_f, xx_f = np.mgrid[0:h, 0:w].astype(np.float32)
    map_x = (xx_f + dx_full).astype(np.float32)
    map_y = (yy_f + dy_full).astype(np.float32)

    tps_out = cv2.remap(
        affine_out,
        map_x,
        map_y,
        interpolation=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0.0,
    )
    info["tps_applied"] = True
    info["tps_controls"] = int(len(src_xy))
    return np.clip(tps_out, 0.0, 1.0).astype(np.float32), info


def local_normalize(
    target: np.ndarray,
    reference: np.ndarray,
    scale_px: int = 48,
) -> np.ndarray:
    """Match target frame's large-scale sky gradient & contrast to reference frame (LocalNormalization)."""
    if target.shape != reference.shape:
        return target
    h, w = target.shape[:2]
    # Active mask excludes zero-padded registration borders
    if target.ndim == 2:
        active = target > 1e-6
    else:
        active = np.max(target, axis=2) > 1e-6
    if not np.any(active):
        return target

    def _smooth_bg(plane: np.ndarray) -> tuple[np.ndarray, float, float]:
        vals = plane[active]
        med = float(np.median(vals))
        mad = max(float(np.median(np.abs(vals - med))) * 1.4826, 1e-5)
        clipped = np.where(active, np.minimum(plane, med + 2.5 * mad), med).astype(np.float32)
        ds_w = max(8, w // 4)
        ds_h = max(8, h // 4)
        small = cv2.resize(clipped, (ds_w, ds_h), interpolation=cv2.INTER_AREA)
        sig = max(2.0, float(scale_px) / 4.0)
        bg_small = cv2.GaussianBlur(small, (0, 0), sigmaX=sig, sigmaY=sig)
        bg_full = cv2.resize(bg_small, (w, h), interpolation=cv2.INTER_CUBIC)
        return bg_full, med, mad

    def _norm_plane(t_p: np.ndarray, r_p: np.ndarray) -> np.ndarray:
        bg_r, _, mad_r = _smooth_bg(r_p)
        bg_t, _, mad_t = _smooth_bg(t_p)
        gain = float(np.clip(mad_r / max(mad_t, 1e-5), 0.7, 1.4))
        out_p = bg_r + (t_p - bg_t) * gain
        return np.where(active, np.clip(out_p, 0.0, 1.0), 0.0).astype(np.float32)

    if target.ndim == 2:
        return _norm_plane(target, reference)
    out = np.empty_like(target, dtype=np.float32)
    for c in range(target.shape[2]):
        out[..., c] = _norm_plane(target[..., c], reference[..., c])
    return out


def integrate_frames(
    frames: list[np.ndarray],
    method: str = "winsorized_sigma",
    sigma_low: float = 3.0,
    sigma_high: float = 3.0,
    max_iters: int = 5,
    weights: list[float] | None = None,
) -> np.ndarray:
    """Stack aligned frames: Average, Median, FastIntegration, Sigma Clip, or Winsorized Sigma Clip."""
    if not frames:
        raise ValueError("待叠加图像列表为空")
    if len(frames) == 1:
        return frames[0].astype(np.float32, copy=False)

    stack = np.stack([f.astype(np.float32, copy=False) for f in frames], axis=0)
    n_frames = stack.shape[0]
    m = method.lower()
    if m == "calibration_median":
        return np.median(stack, axis=0).astype(np.float32)

    if weights is not None and len(weights) == n_frames:
        w_arr = np.asarray(weights, dtype=np.float32)
        w_arr = np.maximum(w_arr, 1e-4)
        w_arr = w_arr / float(np.sum(w_arr))
    else:
        w_arr = np.full(n_frames, 1.0 / n_frames, dtype=np.float32)
    w_shape = (n_frames,) + (1,) * (stack.ndim - 1)
    w_broad = w_arr.reshape(w_shape)

    if m == "average":
        return np.clip(np.sum(stack * w_broad, axis=0), 0.0, 1.0).astype(np.float32)
    if m == "median":
        return np.clip(np.median(stack, axis=0), 0.0, 1.0).astype(np.float32)
    if m == "fast":
        # FastIntegration: single-pass vectorized trimmed mean (reject lowest & highest pixel at each site)
        if n_frames >= 4:
            sorted_s = np.sort(stack, axis=0)
            return np.clip(np.mean(sorted_s[1:-1], axis=0), 0.0, 1.0).astype(np.float32)
        return np.clip(np.mean(stack, axis=0), 0.0, 1.0).astype(np.float32)

    if m == "esd":
        # Generalized Extreme Studentized Deviate (Rosner sequential outlier rejection)
        from scipy.stats import t as student_t

        from backend.engine.accel import esd_clip_fast

        max_out = max(1, min(n_frames - 3, int(round(0.30 * n_frames))))
        if n_frames >= 5:
            lambdas = np.empty(max_out, dtype=np.float64)
            for k in range(max_out):
                nk = n_frames - k
                p_crit = 1.0 - 0.05 / (2.0 * nk)
                t_crit = float(student_t.ppf(p_crit, max(1, nk - 2)))
                lambdas[k] = ((nk - 1.0) * t_crit) / np.sqrt((nk - 2.0 + t_crit * t_crit) * nk)
            fast_esd = esd_clip_fast(stack, w_arr, max_out, lambdas)
            if fast_esd is not None:
                return fast_esd

            valid_e = np.ones(stack.shape, dtype=bool)
            step_order = np.full(stack.shape, n_frames + 1, dtype=np.int32)
            last_sig_k = np.zeros(stack.shape[1:], dtype=np.int32)
            for k in range(max_out):
                lam = float(lambdas[k])

                cnt = np.sum(valid_e, axis=0, keepdims=True)
                s_v = np.where(valid_e, stack, 0.0)
                mu = np.sum(s_v, axis=0, keepdims=True) / np.maximum(cnt, 1)
                var = np.sum(np.where(valid_e, (stack - mu) ** 2, 0.0), axis=0, keepdims=True) / np.maximum(cnt - 1, 1)
                sd = np.sqrt(np.maximum(var, 1e-12))
                z = np.where(valid_e, np.abs(stack - mu) / sd, -1.0)
                argmax_idx = np.argmax(z, axis=0)
                max_z = np.take_along_axis(z, argmax_idx[None, ...], axis=0)[0]

                step_mask = np.zeros(stack.shape, dtype=bool)
                np.put_along_axis(step_mask, argmax_idx[None, ...], True, axis=0)
                step_order = np.where(step_mask, k + 1, step_order)
                last_sig_k = np.maximum(last_sig_k, np.where(max_z > lam, k + 1, 0))
                valid_e = valid_e & (~step_mask)

            valid = step_order > last_sig_k[None, ...]
            w_valid = np.where(valid, w_broad, 0.0)
            w_sum = np.sum(w_valid, axis=0)
            weighted_sum = np.sum(np.where(valid, stack * w_broad, 0.0), axis=0)
            out = np.where(w_sum > 1e-7, weighted_sum / np.maximum(w_sum, 1e-7), np.median(stack, axis=0))
            return np.clip(out, 0.0, 1.0).astype(np.float32)

    if m == "linear_fit":
        # LinearFit Clipping: regress core trimmed distribution (ignoring top/bottom outliers), then reject residuals
        from backend.engine.accel import linear_fit_clip_fast

        fast_lf = linear_fit_clip_fast(stack, w_arr, sigma_low=sigma_low, sigma_high=sigma_high)
        if fast_lf is not None:
            return fast_lf

        sorted_s = np.sort(stack, axis=0)
        order = np.argsort(stack, axis=0)
        t_axis = np.linspace(-1.0, 1.0, n_frames, dtype=np.float32).reshape((n_frames,) + (1,) * (stack.ndim - 1))
        lo_i = max(1, n_frames // 5) if n_frames >= 6 else 0
        hi_i = min(n_frames - 1, n_frames - max(1, n_frames // 4)) if n_frames >= 6 else n_frames
        if hi_i - lo_i < 2:
            lo_i, hi_i = 0, n_frames
        core_s = sorted_s[lo_i:hi_i]
        core_t = t_axis[lo_i:hi_i]
        ct_mean = float(np.mean(core_t))
        ct_c = core_t - ct_mean
        denom = max(float(np.sum(ct_c * ct_c)), 1e-6)
        b_core = np.mean(core_s, axis=0, keepdims=True)
        m_fit = np.sum((core_s - b_core) * ct_c, axis=0, keepdims=True) / denom
        pred = b_core + m_fit * (t_axis - ct_mean)
        resid = sorted_s - pred
        core_mad = np.maximum(np.median(np.abs(resid[lo_i:hi_i]), axis=0, keepdims=True) * 1.4826, 1e-4)
        valid_sorted = (resid >= -float(sigma_low) * core_mad) & (resid <= float(sigma_high) * core_mad)
        any_ok = np.any(valid_sorted, axis=0, keepdims=True)
        valid_sorted = np.where(any_ok, valid_sorted, True)
        w_sorted = np.take_along_axis(np.broadcast_to(w_broad, stack.shape), order, axis=0)
        w_valid = np.where(valid_sorted, w_sorted, 0.0)
        w_sum = np.sum(w_valid, axis=0)
        out = np.sum(np.where(valid_sorted, sorted_s * w_sorted, 0.0), axis=0) / np.maximum(w_sum, 1e-7)
        return np.clip(out, 0.0, 1.0).astype(np.float32)

    if m == "winsorized_sigma":
        from backend.engine.accel import winsorized_sigma_clip_fast

        fast_res = winsorized_sigma_clip_fast(
            stack, w_arr, sigma_low=sigma_low, sigma_high=sigma_high, max_iters=max_iters
        )
        if fast_res is not None:
            return fast_res

    valid = np.ones(stack.shape, dtype=bool)
    for _ in range(max_iters):
        masked = np.where(valid, stack, np.nan)
        med = np.nanmedian(masked, axis=0)
        if m == "winsorized_sigma":
            mad = np.nanmedian(np.abs(masked - med), axis=0) * 1.4826
            w_bound = 1.5 * np.maximum(mad, 1e-6)
            wins = np.clip(masked, med - w_bound, med + w_bound)
            center = np.nanmedian(wins, axis=0)
            sigma = 1.134 * np.nanstd(wins, axis=0)
        else:
            center = np.nanmean(masked, axis=0)
            sigma = np.nanstd(masked, axis=0)

        sigma = np.maximum(sigma, 1e-6)
        new_valid = (stack >= center - float(sigma_low) * sigma) & (
            stack <= center + float(sigma_high) * sigma
        )
        if np.array_equal(new_valid, valid):
            break
        any_ok = np.any(new_valid, axis=0)
        valid = np.where(any_ok[np.newaxis, ...], new_valid, valid)

    w_valid = np.where(valid, w_broad, 0.0)
    w_sum = np.sum(w_valid, axis=0)
    weighted_sum = np.sum(np.where(valid, stack * w_broad, 0.0), axis=0)
    fallback_med = np.median(stack, axis=0)
    out = np.where(w_sum > 1e-7, weighted_sum / np.maximum(w_sum, 1e-7), fallback_med)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def drizzle_integrate(
    frames: Sequence[FrameSource],
    scale: int = 2,
    method: str = "winsorized_sigma",
    sigma_low: float = 2.8,
    sigma_high: float = 2.8,
    weights: list[float] | None = None,
    scratch_dir: Path | None = None,
) -> np.ndarray:
    """2x Fast Drizzle upsampled Lanczos integration for sub-pixel detail recovery."""
    sc = max(2, min(3, int(scale)))
    from backend.engine.jobs import check_cancel
    from backend.engine.wbpp_streaming import integrate_frames_streaming

    upscaled: list[FrameSource] = []
    for idx, source in enumerate(frames):
        check_cancel()
        f = read_wbpp_frame(source)
        h, w = f.shape[:2]
        up = cv2.resize(f.astype(np.float32, copy=False), (w * sc, h * sc), interpolation=cv2.INTER_LANCZOS4)
        np.clip(up, 0.0, 1.0, out=up)
        upscaled.append(save_wbpp_frame(scratch_dir / f"drizzle_{idx}.npy", up) if scratch_dir else up)
    options = dict(method=method, sigma_low=sigma_low, sigma_high=sigma_high, weights=weights)
    if scratch_dir:
        result, _ = integrate_frames_streaming(upscaled, progress_range=(0.85, 0.93), **options)
        return result
    return integrate_frames(upscaled, **options)


def cfa_drizzle_integrate(
    cfa_frames: Sequence[FrameSource],
    matrices: list[np.ndarray],
    pattern: str = "RGGB",
    scale: int = 2,
    weights: list[float] | None = None,
) -> np.ndarray:
    """True CFA Bayer Drizzle: splat raw R/G/B photosites directly into upsampled RGB grid without pre-debayer blur."""
    if not cfa_frames:
        raise ValueError("CFA Drizzle 帧列表为空")
    sc = max(2, min(3, int(scale)))
    h, w = read_wbpp_frame(cfa_frames[0]).shape[:2]
    out_h, out_w = h * sc, w * sc
    pat = pattern.upper()
    pat_map = {
        "RGGB": np.array([[0, 1], [1, 2]]),
        "BGGR": np.array([[2, 1], [1, 0]]),
        "GRBG": np.array([[1, 0], [2, 1]]),
        "GBRG": np.array([[1, 2], [0, 1]]),
    }.get(pat, np.array([[0, 1], [1, 2]]))

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ch_grid = pat_map[(yy.astype(np.int32) & 1), (xx.astype(np.int32) & 1)]

    w_arr = [float(wt) for wt in weights] if weights and len(weights) == len(cfa_frames) else [1.0] * len(cfa_frames)
    acc_num = np.zeros((out_h, out_w, 3), dtype=np.float64)
    acc_den = np.zeros((out_h, out_w, 3), dtype=np.float64)

    from backend.engine.jobs import check_cancel

    for idx, source in enumerate(cfa_frames):
        check_cancel()
        frame = read_wbpp_frame(source)
        f2d = frame if frame.ndim == 2 else (0.2126 * frame[..., 0] + 0.7152 * frame[..., 1] + 0.0722 * frame[..., 2])
        m = np.asarray(matrices[idx], dtype=np.float32)
        wt = max(w_arr[idx], 1e-4)

        rx = (m[0, 0] * xx + m[0, 1] * yy + m[0, 2]) * sc
        ry = (m[1, 0] * xx + m[1, 1] * yy + m[1, 2]) * sc
        ix = np.floor(rx).astype(np.int32)
        iy = np.floor(ry).astype(np.int32)
        fx = rx - ix
        fy = ry - iy

        valid = (ix >= 0) & (ix < out_w - 1) & (iy >= 0) & (iy < out_h - 1)
        for ch in (0, 1, 2):
            cm = valid & (ch_grid == ch)
            if not np.any(cm):
                continue
            vals = f2d[cm].astype(np.float64)
            cx0 = ix[cm]
            cy0 = iy[cm]
            cfx = fx[cm].astype(np.float64)
            cfy = fy[cm].astype(np.float64)

            for ox, oy, wxy in (
                (0, 0, (1.0 - cfx) * (1.0 - cfy)),
                (1, 0, cfx * (1.0 - cfy)),
                (0, 1, (1.0 - cfx) * cfy),
                (1, 1, cfx * cfy),
            ):
                k = wt * wxy
                np.add.at(acc_num[..., ch], (cy0 + oy, cx0 + ox), vals * k)
                np.add.at(acc_den[..., ch], (cy0 + oy, cx0 + ox), k)

    out = np.zeros((out_h, out_w, 3), dtype=np.float32)
    for ch in (0, 1, 2):
        num = acc_num[..., ch]
        den = acc_den[..., ch]
        # Smooth local interpolation only at empty holes where no Bayer photosite landed
        if float(np.min(den)) <= 1e-7:
            num_b = cv2.GaussianBlur(num.astype(np.float32), (0, 0), sigmaX=1.2)
            den_b = cv2.GaussianBlur(den.astype(np.float32), (0, 0), sigmaX=1.2)
            hole_val = num_b / np.maximum(den_b, 1e-6)
            out[..., ch] = np.where(den > 1e-7, num / np.maximum(den, 1e-7), hole_val)
        else:
            out[..., ch] = num / den
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def run_wbpp_pipeline(
    light_items: list[tuple[str, FrameSource]],
    darks: list[FrameSource] | None = None,
    flats: list[FrameSource] | None = None,
    flat_darks: list[FrameSource] | None = None,
    biases: list[FrameSource] | None = None,
    do_cosmetic: bool = True,
    debayer_pattern: str | None = None,
    do_align: bool = True,
    distortion_correction: bool = False,
    dark_optimization: bool = False,
    pedestal: float = 0.0,
    do_local_norm: bool = False,
    drizzle_scale: int = 1,
    cfa_drizzle: bool = False,
    use_quality_weights: bool = True,
    max_fwhm: float = 0.0,
    max_eccentricity: float = 0.0,
    min_stars: int = 0,
    excluded_filenames: set[str] | None = None,
    integration_method: str = "winsorized_sigma",
    sigma_low: float = 2.8,
    sigma_high: float = 2.8,
    weight_formula: str | None = None,
    drop_size: float = 1.0,
    scratch_dir: Path | None = None,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Execute full WBPP 3.0: Calibration -> Cosmetic -> Debayer / CFA Drizzle -> SubframeSelector -> Alignment -> LocalNorm -> Integration/Drizzle."""
    if not light_items:
        raise ValueError("请至少提供 1 张亮场 (Light) 图像")

    from backend.engine.jobs import check_cancel, report_job_progress
    from backend.engine.wbpp_streaming import integrate_frames_streaming

    def master_frame(frames: list[FrameSource] | None) -> np.ndarray | None:
        if not frames:
            return None
        if scratch_dir is None:
            return build_master_frame(frames)
        master, _ = integrate_frames_streaming(frames, method="calibration_median", progress_range=None)
        return master

    def stage(kind: str, idx: int, pixels: np.ndarray) -> FrameSource:
        return save_wbpp_frame(scratch_dir / f"{kind}_{idx}.npy", pixels) if scratch_dir else pixels

    master_bias = master_frame(biases)
    master_dark = master_frame(darks)
    master_flat = master_frame(flats)
    master_flat_dark = master_frame(flat_darks)

    report_job_progress(0.15, "合成主校准场并校准单帧", f"共 {len(light_items)} 帧")
    use_cfa_drizzle = bool(cfa_drizzle and debayer_pattern and int(drizzle_scale) >= 2)
    use_drop_shrink = int(drizzle_scale) >= 2 and drop_size < 0.99
    calibrated: list[tuple[str, FrameSource]] = []
    raw_cfa: dict[int, FrameSource] = {}
    for f_i, (fname, source) in enumerate(light_items):
        check_cancel()
        report_job_progress(
            0.15 + 0.30 * ((f_i + 1) / max(len(light_items), 1)),
            "校准与解拜耳预处理",
            fname,
        )
        cal = calibrate_light(
            read_wbpp_frame(source), light_name=fname,
            master_bias=master_bias,
            master_dark=master_dark,
            master_flat=master_flat,
            master_flat_dark=master_flat_dark,
            dark_optimization=dark_optimization,
            pedestal=pedestal,
        )
        if do_cosmetic:
            cal = cosmetic_correction(cal)
        if use_cfa_drizzle and cal.ndim == 2:
            raw_cfa[f_i] = stage("cfa", f_i, cal)
        if debayer_pattern and cal.ndim == 2:
            cal = debayer(cal, pattern=debayer_pattern)
        calibrated.append((fname, stage("calibrated", f_i, cal)))
        del cal
    del master_bias, master_dark, master_flat, master_flat_dark

    # Measure subframe quality to pick best reference frame & compute quality weights
    frame_stars: list[list[dict[str, float]]] = []
    frame_qualities: list[dict[str, Any]] = []
    custom_formula = (weight_formula or "").strip()
    for _, source in calibrated:
        check_cancel()
        img = read_wbpp_frame(source)
        stars = detect_stars(img) if (do_align or max_fwhm > 0 or max_eccentricity > 0 or use_quality_weights or custom_formula) else []
        qual = measure_subframe_quality(img, stars=stars)
        if custom_formula:
            qual["formula_weight"] = evaluate_subframe_formula(custom_formula, qual)
        frame_stars.append(stars)
        frame_qualities.append(qual)

    excl = set(excluded_filenames or ())
    # Pick best non-excluded frame as registration/normalization reference
    candidates = [i for i, (fn, _) in enumerate(calibrated) if fn not in excl] or list(range(len(calibrated)))
    ref_idx = max(candidates, key=lambda i: frame_qualities[i].get("formula_weight", frame_qualities[i]["quality_score"]))
    _, ref_source = calibrated[ref_idx]
    ref_img = read_wbpp_frame(ref_source)
    ref_shape = (ref_img.shape[0], ref_img.shape[1])
    ref_stars = frame_stars[ref_idx]

    aligned_frames: list[FrameSource] = []
    drop_frames: list[tuple[FrameSource, tuple[float, float], float]] = []
    accepted_cfa: list[FrameSource] = []
    accepted_mats: list[np.ndarray] = []
    accepted_weights: list[float] = []
    diagnostics: list[dict[str, Any]] = []

    for idx, (fname, source) in enumerate(calibrated):
        check_cancel()
        report_job_progress(
            0.50 + 0.35 * ((idx + 1) / max(len(calibrated), 1)),
            "Subframe 质量筛选与星点配准",
            fname,
        )
        stars = frame_stars[idx]
        qual = frame_qualities[idx]
        fwhm = qual["median_fwhm"]
        ecc = qual["median_eccentricity"]
        q_score = float(qual.get("formula_weight", qual["quality_score"]))

        # Subframe rejection check (never reject the reference frame itself)
        reject_reason = None
        if idx != ref_idx:
            if fname in excl:
                reject_reason = "手动剔除"
            elif min_stars > 0 and len(stars) < min_stars:
                reject_reason = f"星点<{min_stars}"
            elif max_fwhm > 0 and fwhm > max_fwhm:
                reject_reason = f"FWHM>{max_fwhm}"
            elif max_eccentricity > 0 and ecc > max_eccentricity:
                reject_reason = f"拉线>{max_eccentricity}"

        if reject_reason:
            diagnostics.append(
                {
                    "filename": fname,
                    "role": "质量剔除",
                    "stars": len(stars),
                    "fwhm": round(fwhm, 2),
                    "eccentricity": round(ecc, 2),
                    "weight": 0.0,
                    "dx": 0.0,
                    "dy": 0.0,
                    "angle_deg": 0.0,
                    "inliers": 0,
                    "status": reject_reason,
                }
            )
            continue

        img = read_wbpp_frame(source)
        mat_id = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32)
        if not do_align or idx == ref_idx:
            frame_out = img
            dx, dy, ang, inl = 0.0, 0.0, 0.0, len(stars)
            role = "参考帧" if idx == ref_idx else "未对齐"
            ok = True
            reason = "OK"
            mat = mat_id
        else:
            align_fn = align_frame_tps if distortion_correction else align_frame
            frame_out, info = align_fn(img, ref_stars, stars, ref_shape)
            ok = bool(info["success"])
            dx, dy, ang, inl = info["dx"], info["dy"], info["angle_deg"], info["inliers"]
            mat = np.asarray(info.get("matrix", mat_id), dtype=np.float32)
            role = ("TPS配准" if info.get("tps_applied") else "已配准") if ok else "配准失败(跳过)"
            reason = "OK" if ok else str(info.get("reason", "FAIL"))

        if ok:
            if do_local_norm and idx != ref_idx:
                frame_out = local_normalize(frame_out, ref_img)
            aligned = source if frame_out is img else stage("aligned", idx, frame_out)
            aligned_frames.append(aligned)
            if idx in raw_cfa:
                accepted_cfa.append(raw_cfa[idx])
                accepted_mats.append(mat)
            weight = q_score if use_quality_weights else 1.0
            accepted_weights.append(weight)
            if use_drop_shrink and not use_cfa_drizzle:
                # Drizzle translated samples on the finer grid before resampling.
                # Rotation, distortion and local normalization use the aligned data.
                if not distortion_correction and not do_local_norm and img.shape == ref_img.shape and np.allclose(mat[:, :2], mat_id[:, :2]):
                    entry = (source, (float(mat[0, 2]), float(mat[1, 2])), weight)
                else:
                    entry = (aligned, (0.0, 0.0), weight)
                if idx == ref_idx:
                    drop_frames.insert(0, entry)
                else:
                    drop_frames.append(entry)

        diagnostics.append(
            {
                "filename": fname,
                "role": role,
                "stars": len(stars),
                "fwhm": round(fwhm, 2),
                "eccentricity": round(ecc, 2),
                "weight": round(q_score, 3) if (ok and use_quality_weights) else (1.0 if ok else 0.0),
                "dx": dx,
                "dy": dy,
                "angle_deg": ang,
                "inliers": inl,
                "status": reason,
            }
        )

    if not aligned_frames:
        aligned_frames = [ref_source]
        accepted_weights = [1.0]
        if ref_idx in raw_cfa:
            accepted_cfa = [raw_cfa[ref_idx]]
            accepted_mats = [np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32)]

    del img, ref_img, frame_out

    # Normalize weights for display & integration
    w_sum = sum(accepted_weights) or 1.0
    norm_weights = [w / w_sum for w in accepted_weights]

    if use_cfa_drizzle and accepted_cfa:
        master = cfa_drizzle_integrate(
            accepted_cfa,
            accepted_mats,
            pattern=debayer_pattern or "RGGB",
            scale=int(drizzle_scale),
            weights=norm_weights if use_quality_weights else None,
        )
    elif drop_frames:
        frames, shifts, weights = zip(*drop_frames)
        master, drizzle_info = drizzle_integrate_drop_shrink(
            list(frames), shifts=list(shifts), scale=int(drizzle_scale), drop_size=drop_size,
            weights=list(weights),
        )
        for diagnostic in diagnostics:
            if diagnostic["status"] == "OK":
                diagnostic.update(drizzle_info)
    elif int(drizzle_scale) > 1:
        master = drizzle_integrate(
            aligned_frames,
            scale=int(drizzle_scale),
            method=integration_method,
            sigma_low=sigma_low,
            sigma_high=sigma_high,
            weights=norm_weights if use_quality_weights else None,
            scratch_dir=scratch_dir,
        )
    elif scratch_dir:
        master, _ = integrate_frames_streaming(
            aligned_frames,
            method=integration_method,
            sigma_low=sigma_low,
            sigma_high=sigma_high,
            weights=norm_weights if use_quality_weights else None,
            progress_range=(0.85, 0.93),
        )
    else:
        master = integrate_frames(
            aligned_frames,
            method=integration_method,
            sigma_low=sigma_low,
            sigma_high=sigma_high,
            weights=norm_weights if use_quality_weights else None,
        )

    return master, diagnostics


def _norm_filter_name(header: dict[str, Any]) -> str:
    f = str(header.get("FILTER") or header.get("FILTER1") or "").strip()
    return f.upper() if f else "LIGHT"


def _parse_exptime(header: dict[str, Any]) -> float | None:
    for k in ("EXPTIME", "EXPOSURE"):
        if k in header:
            try:
                return float(header[k])
            except (TypeError, ValueError):
                pass
    return None


def run_wbpp_grouped_pipeline(
    light_entries: list[tuple[str, FrameSource, dict[str, Any]]],
    dark_entries: list[tuple[str, FrameSource, dict[str, Any]]] | None = None,
    flat_entries: list[tuple[str, FrameSource, dict[str, Any]]] | None = None,
    flat_dark_entries: list[tuple[str, FrameSource, dict[str, Any]]] | None = None,
    bias_entries: list[tuple[str, FrameSource, dict[str, Any]]] | None = None,
    **wbpp_kwargs: Any,
) -> dict[str, tuple[np.ndarray, list[dict[str, Any]]]]:
    """Group lights by FITS FILTER, match Flats by filter and Darks by closest EXPTIME, and stack each group."""
    if not light_entries:
        raise ValueError("请至少提供 1 张亮场 (Light) 图像")

    grouped_lights: dict[str, list[tuple[str, FrameSource, dict[str, Any]]]] = defaultdict(list)
    for item in light_entries:
        grouped_lights[_norm_filter_name(item[2])].append(item)

    bias_arrs = [arr for _, arr, _ in (bias_entries or [])] or None
    fd_arrs = [arr for _, arr, _ in (flat_dark_entries or [])] or None

    results: dict[str, tuple[np.ndarray, list[dict[str, Any]]]] = {}
    for filt, items in grouped_lights.items():
        # Match Flats by filter header if available
        matched_flats = [
            arr for _, arr, h in (flat_entries or []) if _norm_filter_name(h) == filt
        ]
        if not matched_flats and flat_entries:
            matched_flats = [arr for _, arr, _ in flat_entries]

        # Match Darks by closest EXPTIME to group's median exposure
        light_exps = [e for e in (_parse_exptime(h) for _, _, h in items) if e is not None]
        matched_darks: list[FrameSource] = []
        if dark_entries:
            if light_exps:
                target_exp = float(np.median(light_exps))
                exact = [
                    arr for _, arr, h in dark_entries
                    if _parse_exptime(h) is not None and abs(_parse_exptime(h) - target_exp) <= 1.0  # type: ignore[operator]
                ]
                matched_darks = exact if exact else [arr for _, arr, _ in dark_entries]
            else:
                matched_darks = [arr for _, arr, _ in dark_entries]

        master, diag = run_wbpp_pipeline(
            light_items=[(fn, arr) for fn, arr, _ in items],
            darks=matched_darks or None,
            flats=matched_flats or None,
            flat_darks=fd_arrs,
            biases=bias_arrs,
            **wbpp_kwargs,
        )
        for row in diag:
            row["filter"] = filt
        results[filt] = (master, diag)

    return results


def star_align_standalone(
    target: np.ndarray,
    reference: np.ndarray,
    distortion_correction: bool = False,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Standalone PixInsight StarAlignment: register target frame onto reference frame."""
    ref = np.clip(reference.astype(np.float32, copy=False), 0.0, 1.0)
    tgt = np.clip(target.astype(np.float32, copy=False), 0.0, 1.0)
    ref_stars = detect_stars(ref, threshold_sigma=4.5, max_stars=90)
    tgt_stars = detect_stars(tgt, threshold_sigma=4.5, max_stars=90)
    h, w = ref.shape[:2]
    if distortion_correction:
        aligned, info = align_frame_tps(tgt, ref_stars, tgt_stars, (h, w))
    else:
        aligned, info = align_frame(tgt, ref_stars, tgt_stars, (h, w))
    return aligned, {
        "dx": float(info.get("dx", 0.0)),
        "dy": float(info.get("dy", 0.0)),
        "angle_deg": float(info.get("angle_deg", 0.0)),
        "matched_stars": int(info.get("inliers", info.get("matched_stars", 0))),
        "tps_applied": bool(info.get("tps_applied", False)),
        "tps_controls": int(info.get("tps_controls", 0)),
        "rms_px": float(info.get("rms_px", 0.0)),
    }


def normalized_scale_gradient(
    target: np.ndarray,
    reference: np.ndarray,
    grid_n: int = 3,
) -> tuple[np.ndarray, dict[str, Any]]:
    """NSG (NormalizedScaleGradient): match photometric stellar flux scale and smooth sky gradient."""
    from scipy.spatial import cKDTree

    ref = np.clip(reference.astype(np.float32, copy=False), 0.0, 1.0)
    tgt = np.clip(target.astype(np.float32, copy=False), 0.0, 1.0)
    if ref.shape != tgt.shape:
        raise ValueError("NSG 要求目标图像与参考图像尺寸与通道数一致")

    h, w = ref.shape[:2]
    is_rgb = ref.ndim == 3
    ref_stars = detect_stars(ref, threshold_sigma=5.0, max_stars=80)
    tgt_stars = detect_stars(tgt, threshold_sigma=5.0, max_stars=80)

    scales = np.ones(3 if is_rgb else 1, dtype=np.float64)
    matched_count = 0

    if len(ref_stars) >= 3 and len(tgt_stars) >= 3:
        r_xy = np.array([[s["x"], s["y"]] for s in ref_stars], dtype=np.float64)
        t_xy = np.array([[s["x"], s["y"]] for s in tgt_stars], dtype=np.float64)
        dists, idxs = cKDTree(r_xy).query(t_xy, distance_upper_bound=4.0)

        yy, xx = np.mgrid[0:15, 0:15]
        dist2 = (xx - 7.0) ** 2 + (yy - 7.0) ** 2
        ap = dist2 <= 3.6 ** 2
        ann = (dist2 >= 4.8 ** 2) & (dist2 <= 7.2 ** 2)

        ratios: list[list[float]] = [[] for _ in range(len(scales))]
        for ti, (d, ri) in enumerate(zip(dists, idxs)):
            if not np.isfinite(d) or ri >= len(ref_stars):
                continue
            cx = int(round(0.5 * (r_xy[ri, 0] + t_xy[ti, 0])))
            cy = int(round(0.5 * (r_xy[ri, 1] + t_xy[ti, 1])))
            if cx < 8 or cy < 8 or cx >= w - 8 or cy >= h - 8:
                continue
            pr = ref[cy - 7 : cy + 8, cx - 7 : cx + 8]
            pt = tgt[cy - 7 : cy + 8, cx - 7 : cx + 8]
            if float(np.max(pr)) >= 0.92 or float(np.max(pt)) >= 0.92:
                continue
            matched_count += 1
            for c in range(len(scales)):
                rc = pr[..., c] if is_rgb else pr
                tc = pt[..., c] if is_rgb else pt
                fr = float(np.sum(rc[ap] - float(np.median(rc[ann]))))
                ft = float(np.sum(tc[ap] - float(np.median(tc[ann]))))
                if fr > 0.02 and ft > 0.02:
                    ratios[c].append(fr / ft)

        for c in range(len(scales)):
            if ratios[c]:
                scales[c] = float(np.clip(np.median(ratios[c]), 0.25, 4.0))

    if matched_count == 0:
        for c in range(len(scales)):
            rc = ref[..., c] if is_rgb else ref
            tc = tgt[..., c] if is_rgb else tgt
            p_r = float(np.percentile(rc, 90.0) - np.median(rc))
            p_t = float(np.percentile(tc, 90.0) - np.median(tc))
            if p_t > 1e-4 and p_r > 1e-4:
                scales[c] = float(np.clip(p_r / p_t, 0.25, 4.0))

    tgt_scaled = tgt.astype(np.float64) * (scales[np.newaxis, np.newaxis, :] if is_rgb else scales[0])

    # Smooth spatial sky-difference surface on grid_n x grid_n background cells
    gn = max(2, min(8, int(grid_n)))
    lum_ref = (0.2126 * ref[..., 0] + 0.7152 * ref[..., 1] + 0.0722 * ref[..., 2]) if is_rgb else ref
    r_med = float(np.median(lum_ref))
    r_mad = max(1.4826 * float(np.median(np.abs(lum_ref - r_med))), 1e-4)
    sky_mask = lum_ref <= (r_med + 2.5 * r_mad)

    diff = tgt_scaled - ref.astype(np.float64)
    grid_vals = np.zeros((gn, gn, len(scales)), dtype=np.float32)
    for gy in range(gn):
        y0, y1 = int(round(gy * h / gn)), int(round((gy + 1) * h / gn))
        for gx in range(gn):
            x0, x1 = int(round(gx * w / gn)), int(round((gx + 1) * w / gn))
            cell_mask = sky_mask[y0:y1, x0:x1]
            for c in range(len(scales)):
                d_cell = diff[y0:y1, x0:x1, c] if is_rgb else diff[y0:y1, x0:x1]
                px = d_cell[cell_mask] if np.sum(cell_mask) >= 16 else d_cell.ravel()
                grid_vals[gy, gx, c] = float(np.median(px))

    if is_rgb:
        grad_surf = cv2.resize(grid_vals, (w, h), interpolation=cv2.INTER_CUBIC)
    else:
        grad_surf = cv2.resize(grid_vals[..., 0], (w, h), interpolation=cv2.INTER_CUBIC)
    sig_g = max(8.0, min(w, h) / (gn * 2.0))
    grad_surf = cv2.GaussianBlur(grad_surf, (0, 0), sigmaX=sig_g, sigmaY=sig_g)

    out = np.clip(tgt_scaled - grad_surf.astype(np.float64), 0.0, 1.0).astype(np.float32)
    return out, {
        "scales": [round(float(s), 4) for s in scales],
        "matched_stars": matched_count,
        "gradient_rms": round(float(np.sqrt(np.mean(grad_surf * grad_surf))), 6),
    }


def drizzle_integrate_drop_shrink(
    frames: Sequence[FrameSource],
    shifts: list[tuple[float, float]] | None = None,
    scale: int = 2,
    drop_size: float = 0.7,
    weights: list[float] | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """True Fruchterman-Hook sub-pixel Drizzle integration with configurable drop shrink."""
    if not frames:
        raise ValueError("Drop-Shrink Drizzle 至少需要 1 帧")
    frame_weights = np.ones(len(frames)) if weights is None else np.asarray(weights, dtype=np.float64)
    if len(frame_weights) != len(frames) or not np.isfinite(frame_weights).all() or np.any(frame_weights < 0):
        raise ValueError("Drop-Shrink Drizzle 需要每帧一个有限、非负的权重")
    max_weight = float(frame_weights.max())
    frame_weights = frame_weights / max_weight if max_weight > 0 else np.ones(len(frames))

    sc = max(2, min(3, int(scale)))
    drop = float(np.clip(drop_size, 0.35, 1.0))
    from backend.engine.jobs import check_cancel

    reference = read_wbpp_frame(frames[0])
    h, w = reference.shape[:2]
    is_rgb = reference.ndim == 3
    out_h, out_w = h * sc, w * sc

    if shifts is None:
        ref_stars = detect_stars(reference, threshold_sigma=4.5, max_stars=60)
        est_shifts: list[tuple[float, float]] = [(0.0, 0.0)]
        for source in frames[1:]:
            arr = read_wbpp_frame(source)
            tgt_stars = detect_stars(arr, threshold_sigma=4.5, max_stars=60)
            if len(ref_stars) >= 4 and len(tgt_stars) >= 4:
                _, info = align_frame(arr, ref_stars, tgt_stars, (h, w))
                est_shifts.append((float(info.get("dx", 0.0)), float(info.get("dy", 0.0))))
            else:
                est_shifts.append((0.0, 0.0))
        shifts_list = est_shifts
    else:
        shifts_list = [(float(dx), float(dy)) for dx, dy in shifts]

    out_acc = np.zeros((out_h, out_w, reference.shape[2]) if is_rgb else (out_h, out_w), dtype=np.float64)
    w_acc = np.zeros((out_h, out_w), dtype=np.float64)

    drop_w = drop * sc
    half_d = 0.5 * drop_w

    for source, (dx, dy), weight in zip(frames, shifts_list, frame_weights):
        check_cancel()
        arr = read_wbpp_frame(source)
        f_arr = np.clip(arr.astype(np.float64, copy=False), 0.0, 1.0)
        # Drop interval center for input pixel idx=0 is (0.5 + dx)*sc; shift relative to grid scale*x
        cx0 = (0.5 + dx) * sc
        cy0 = (0.5 + dy) * sc
        ox_min_rel = int(math.floor(cx0 - half_d))
        ox_max_rel = int(math.floor(cx0 + half_d))
        oy_min_rel = int(math.floor(cy0 - half_d))
        oy_max_rel = int(math.floor(cy0 + half_d))

        for k_y in range(oy_min_rel, oy_max_rel + 1):
            ov_y = min(float(k_y + 1), cy0 + half_d) - max(float(k_y), cy0 - half_d)
            if ov_y <= 1e-6:
                continue
            iy_s = max(0, int(math.ceil(-k_y / sc)))
            iy_e = min(h, int(math.floor((out_h - 1 - k_y) / sc)) + 1)
            if iy_s >= iy_e:
                continue
            oys = np.arange(iy_s, iy_e) * sc + k_y

            for k_x in range(ox_min_rel, ox_max_rel + 1):
                ov_x = min(float(k_x + 1), cx0 + half_d) - max(float(k_x), cx0 - half_d)
                if ov_x <= 1e-6:
                    continue
                area_w = ov_x * ov_y * weight
                ix_s = max(0, int(math.ceil(-k_x / sc)))
                ix_e = min(w, int(math.floor((out_w - 1 - k_x) / sc)) + 1)
                if ix_s >= ix_e:
                    continue
                oxs = np.arange(ix_s, ix_e) * sc + k_x

                patch = f_arr[iy_s:iy_e, ix_s:ix_e]
                w_acc[oys[:, None], oxs[None, :]] += area_w
                if is_rgb:
                    out_acc[oys[:, None], oxs[None, :], :] += patch * area_w
                else:
                    out_acc[oys[:, None], oxs[None, :]] += patch * area_w

    cov_pct = float(np.mean(w_acc > 1e-6) * 100.0)
    # Fallback fill any uncovered subpixel gaps using smooth bicubic reference of frame 0
    if is_rgb:
        fb = cv2.resize(reference.astype(np.float32), (out_w, out_h), interpolation=cv2.INTER_CUBIC)
        out = np.where(w_acc[..., None] > 1e-6, out_acc / np.maximum(w_acc[..., None], 1e-8), fb)
    else:
        fb = cv2.resize(reference.astype(np.float32), (out_w, out_h), interpolation=cv2.INTER_CUBIC)
        out = np.where(w_acc > 1e-6, out_acc / np.maximum(w_acc, 1e-8), fb)

    return np.clip(out, 0.0, 1.0).astype(np.float32), {
        "scale": sc,
        "drop_size": drop,
        "n_frames": len(frames),
        "coverage_pct": round(cov_pct, 2),
    }
