"""Optical Aberration Inspector (3x3), FWHM/Tilt Heatmap, and Smart Processing Advisor for AstroLab v6.0."""

from __future__ import annotations

import io
import math
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import RBFInterpolator

from backend.engine.denoise_sharpen import fit_moffat_2d, noise_evaluation
from backend.engine.preprocess import detect_stars


def _lum2d(data: np.ndarray) -> np.ndarray:
    if data.ndim == 2:
        return data.astype(np.float32, copy=False)
    return (0.2126 * data[..., 0] + 0.7152 * data[..., 1] + 0.0722 * data[..., 2]).astype(np.float32)


def _measure_zone_stars(zone_lum: np.ndarray, zone_cx: float, zone_cy: float, img_cx: float, img_cy: float) -> dict[str, Any]:
    stars = detect_stars(zone_lum, threshold_sigma=4.0, max_stars=20)
    fwhms: list[float] = []
    betas: list[float] = []
    eccs: list[float] = []
    radial_scores: list[float] = []

    h, w = zone_lum.shape
    for st in stars[:10]:
        px, py = int(round(st["x"])), int(round(st["y"]))
        fwhm_v = float(st["fwhm"])
        ecc_v = float(st["eccentricity"])
        if 9 <= px < w - 9 and 9 <= py < h - 9:
            fit = fit_moffat_2d(zone_lum[py - 9 : py + 10, px - 9 : px + 10])
            if fit is not None:
                fwhm_v = float(fit["fwhm"])
                ecc_v = float(fit["eccentricity"])
                betas.append(float(fit["beta"]))
                maj_deg = float(fit["theta_deg"]) if fit["ax"] >= fit["ay"] else float(fit["theta_deg"]) + 90.0
                rad_deg = math.degrees(math.atan2(zone_cy - img_cy, zone_cx - img_cx))
                d_ang = math.radians(maj_deg - rad_deg)
                radial_scores.append(abs(math.cos(d_ang)))
        fwhms.append(fwhm_v)
        eccs.append(ecc_v)

    return {
        "star_count": len(stars),
        "fwhm": round(float(np.median(fwhms)), 3) if fwhms else None,
        "eccentricity": round(float(np.median(eccs)), 3) if eccs else None,
        "beta": round(float(np.median(betas)), 2) if betas else None,
        "radial_align": float(np.mean(radial_scores)) if radial_scores else 0.5,
    }


def aberration_inspector(
    data: np.ndarray,
    tile_size: int = 128,
    border_px: int = 3,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Build 3x3 100% pixel mosaic (TL/TC/TR/ML/C/MR/BL/BC/BR) and diagnose field curvature / tilt."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    h, w = work.shape[:2]
    t = max(32, min(int(tile_size), h // 3, w // 3))
    b = max(1, min(8, int(border_px)))

    ys = [0, max(0, (h - t) // 2), max(0, h - t)]
    xs = [0, max(0, (w - t) // 2), max(0, w - t)]
    labels = [
        ["TL", "TC", "TR"],
        ["ML", "C", "MR"],
        ["BL", "BC", "BR"],
    ]

    out_h = 3 * t + 2 * b
    out_w = 3 * t + 2 * b
    if work.ndim == 2:
        mosaic = np.full((out_h, out_w), 0.08, dtype=np.float32)
    else:
        mosaic = np.full((out_h, out_w, work.shape[2]), 0.08, dtype=np.float32)

    lum = _lum2d(work)
    img_cx, img_cy = w * 0.5, h * 0.5
    zone_metrics: dict[str, dict[str, Any]] = {}

    for row_i, y0 in enumerate(ys):
        for col_i, x0 in enumerate(xs):
            lbl = labels[row_i][col_i]
            tile = work[y0 : y0 + t, x0 : x0 + t]
            oy = row_i * (t + b)
            ox = col_i * (t + b)
            mosaic[oy : oy + t, ox : ox + t] = tile

            z_lum = lum[y0 : y0 + t, x0 : x0 + t]
            zm = _measure_zone_stars(z_lum, x0 + t * 0.5, y0 + t * 0.5, img_cx, img_cy)
            zm["label"] = lbl
            zone_metrics[lbl] = zm

    fallback_fwhm = float(
        np.median([z["fwhm"] for z in zone_metrics.values() if z["fwhm"] is not None] or [2.5])
    )
    for z in zone_metrics.values():
        if z["fwhm"] is None:
            z["fwhm"] = round(fallback_fwhm, 3)

    corners = ("TL", "TR", "BL", "BR")
    corner_fwhms = {c: float(zone_metrics[c]["fwhm"]) for c in corners}
    center_fwhm = float(zone_metrics["C"]["fwhm"])
    corner_mean = float(np.mean(list(corner_fwhms.values())))
    max_c_lbl = max(corners, key=lambda c: corner_fwhms[c])
    min_c_lbl = min(corners, key=lambda c: corner_fwhms[c])
    max_c = corner_fwhms[max_c_lbl]
    min_c = corner_fwhms[min_c_lbl]
    corner_tilt_pct = round(100.0 * (max_c - min_c) / max(min_c, 0.5), 1)
    radial_avg = float(np.mean([zone_metrics[c]["radial_align"] for c in corners]))

    if corner_tilt_pct >= 15.0:
        diagnosis = f"检测到显著像场倾斜 ({max_c_lbl} 角 FWHM={max_c:.2f}px 偏大 {corner_tilt_pct:.1f}%)"
    elif corner_mean > center_fwhm * 1.20:
        if radial_avg >= 0.55:
            diagnosis = f"后截距疑似偏短 (四角均值 {corner_mean:.2f}px > 中心 {center_fwhm:.2f}px，星点呈径向拉伸)"
        else:
            diagnosis = f"后截距疑似偏长 (四角均值 {corner_mean:.2f}px > 中心 {center_fwhm:.2f}px，星点呈切向拉伸)"
    else:
        diagnosis = "像场平坦良好，中心与四角星点 PSF 一致性优秀"

    return np.clip(mosaic, 0.0, 1.0).astype(np.float32), {
        "tile_size": t,
        "center_fwhm": round(center_fwhm, 3),
        "corner_fwhms": {k: round(v, 3) for k, v in corner_fwhms.items()},
        "corner_mean_fwhm": round(corner_mean, 3),
        "worst_corner": max_c_lbl,
        "best_corner": min_c_lbl,
        "corner_tilt_pct": corner_tilt_pct,
        "backfocus_diagnosis": diagnosis,
        "zones": zone_metrics,
    }


def render_tilt_heatmap_png(
    data: np.ndarray,
    width_px: int = 480,
    height_px: int = 340,
) -> tuple[bytes, dict[str, Any]]:
    """Render 2D spatial FWHM & sensor tilt contour heatmap PNG with star overlays."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    lum = _lum2d(work)
    h, w = lum.shape
    stars = detect_stars(lum, threshold_sigma=4.0, max_stars=120)

    pts: list[tuple[float, float]] = []
    vals: list[float] = []
    for st in stars:
        sx, sy = float(st["x"]), float(st["y"])
        f_val = float(st["fwhm"])
        px, py = int(round(sx)), int(round(sy))
        if 8 <= px < w - 8 and 8 <= py < h - 8:
            fit = fit_moffat_2d(lum[py - 8 : py + 9, px - 8 : px + 9])
            if fit is not None and 0.8 <= fit["fwhm"] <= 14.0:
                f_val = float(fit["fwhm"])
        pts.append((sx / max(w - 1, 1), sy / max(h - 1, 1)))
        vals.append(f_val)

    gh, gw = 120, 160
    gy, gx = np.mgrid[0:gh, 0:gw]
    nx = (gx / max(gw - 1, 1)).ravel()
    ny = (gy / max(gh - 1, 1)).ravel()
    grid_pts = np.column_stack([nx, ny])

    if len(pts) >= 6:
        pts_arr = np.asarray(pts, dtype=np.float64)
        vals_arr = np.asarray(vals, dtype=np.float64)
        try:
            rbf = RBFInterpolator(pts_arr, vals_arr, kernel="thin_plate_spline", smoothing=1.5)
            field = rbf(grid_pts).reshape(gh, gw)
        except Exception:
            field = np.full((gh, gw), float(np.median(vals_arr)), dtype=np.float64)
    elif pts:
        pts_arr = np.asarray(pts, dtype=np.float64)
        vals_arr = np.asarray(vals, dtype=np.float64)
        d2 = (grid_pts[:, 0:1] - pts_arr[:, 0]) ** 2 + (grid_pts[:, 1:2] - pts_arr[:, 1]) ** 2
        wt = 1.0 / (d2 + 0.02)
        field = ((wt @ vals_arr) / np.sum(wt, axis=1)).reshape(gh, gw)
    else:
        field = np.full((gh, gw), 2.5, dtype=np.float64)
        vals = [2.5]

    v_min = float(np.min(field))
    v_max = max(v_min + 0.2, float(np.max(field)))
    norm = np.clip((field - v_min) / (v_max - v_min), 0.0, 1.0)
    gray_u8 = (norm * 255.0).astype(np.uint8)
    cmap_bgr = cv2.applyColorMap(gray_u8, cv2.COLORMAP_TURBO)
    cmap_rgb = cv2.cvtColor(cmap_bgr, cv2.COLOR_BGR2RGB)
    resized = cv2.resize(cmap_rgb, (width_px, height_px), interpolation=cv2.INTER_CUBIC)

    # Subtle contour lines across levels
    levels = np.linspace(v_min, v_max, 6)[1:-1]
    field_full = cv2.resize(field.astype(np.float32), (width_px, height_px), interpolation=cv2.INTER_CUBIC)
    for lvl in levels:
        band = np.abs(field_full - lvl) < (v_max - v_min) * 0.015
        resized[band] = np.clip(resized[band].astype(np.int16) + 55, 0, 255).astype(np.uint8)

    pil_img = Image.fromarray(resized, mode="RGB")
    draw = ImageDraw.Draw(pil_img)

    # Measured star positions
    for (sx_n, sy_n) in pts:
        ox, oy = int(round(sx_n * (width_px - 1))), int(round(sy_n * (height_px - 1)))
        draw.ellipse((ox - 3, oy - 3, ox + 3, oy + 3), outline=(255, 255, 255), width=1)

    # 5 sample badges
    sample_coords = [
        ("TL", 8, 8, int(field_full[12, 12])),
        ("TR", width_px - 76, 8, int(field_full[12, -12])),
        ("C", width_px // 2 - 34, height_px // 2 - 10, int(field_full[height_px // 2, width_px // 2])),
        ("BL", 8, height_px - 24, int(field_full[-12, 12])),
        ("BR", width_px - 76, height_px - 24, int(field_full[-12, -12])),
    ]
    badge_vals = {
        "TL": float(field_full[min(height_px - 1, 16), min(width_px - 1, 16)]),
        "TR": float(field_full[min(height_px - 1, 16), max(0, width_px - 17)]),
        "C": float(field_full[height_px // 2, width_px // 2]),
        "BL": float(field_full[max(0, height_px - 17), min(width_px - 1, 16)]),
        "BR": float(field_full[max(0, height_px - 17), max(0, width_px - 17)]),
    }
    for tag, bx, by, _ in sample_coords:
        txt = f"{tag}:{badge_vals[tag]:.2f}"
        draw.rectangle((bx, by, bx + 68, by + 16), fill=(16, 20, 26))
        draw.text((bx + 4, by + 3), txt, fill=(235, 242, 248))

    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    return buf.getvalue(), {
        "min_fwhm": round(v_min, 3),
        "max_fwhm": round(float(np.max(field)), 3),
        "median_fwhm": round(float(np.median(vals)), 3),
        "star_count": len(pts),
    }


def smart_advisor_diagnose(
    data: np.ndarray,
    header: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit optical tilt, background gradient, noise SNR, clipping, color cast, and recommend pipeline."""
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    lum = _lum2d(work)
    h, w = lum.shape

    med_lum = float(np.median(lum))
    mad_lum = max(1.4826 * float(np.median(np.abs(lum - med_lum))), 1e-5)
    is_linear = med_lum < 0.14
    clipped_hi = float(np.mean(lum >= 0.995) * 100.0)
    clipped_lo = float(np.mean(lum <= 1e-5) * 100.0)

    # Corner sky gradient severity
    ps = max(8, min(32, h // 8, w // 8))
    corners = [
        float(np.median(lum[:ps, :ps])),
        float(np.median(lum[:ps, -ps:])),
        float(np.median(lum[-ps:, :ps])),
        float(np.median(lum[-ps:, -ps:])),
    ]
    grad_span = max(corners) - min(corners)
    grad_ratio = grad_span / max(mad_lum, 1e-4)

    n_eval = noise_evaluation(work)
    _, ab_info = aberration_inspector(work, tile_size=max(32, min(96, h // 3, w // 3)))

    # Horizontal banding estimate
    row_meds = np.median(lum, axis=1)
    row_diff = np.diff(row_meds)
    band_ratio = float(np.std(row_diff) / max(mad_lum, 1e-4))

    green_cast = 0.0
    if work.ndim == 3 and work.shape[2] >= 3:
        mr = float(np.median(work[..., 0]))
        mg = float(np.median(work[..., 1]))
        mb = float(np.median(work[..., 2]))
        green_cast = (mg - 0.5 * (mr + mb)) / max(mad_lum, 1e-4)

    has_wcs = bool(header and "CRVAL1" in header and "CRVAL2" in header)

    findings: list[dict[str, str]] = []
    recs: list[dict[str, Any]] = []
    score = 92

    if grad_ratio > 2.2:
        findings.append(
            {
                "severity": "warn",
                "title": "存在明显背景光害梯度",
                "detail": f"四角亮度落差={grad_span:.4f} ({grad_ratio:.1f}×MAD)，建议先扣除梯度。",
            }
        )
        recs.append(
            {
                "op": "gradient_correction",
                "label": "GC 多尺度自动去光害",
                "reason": "消除视场边缘光害/暗角残留渐变",
                "params": {"scale": 4.0, "smoothness": 0.6, "structure_protection": 0.8},
            }
        )
        score -= 10
    else:
        findings.append(
            {
                "severity": "ok",
                "title": "背景光场平坦",
                "detail": f"四角亮度落差={grad_span:.4f}，背景梯度轻微。",
            }
        )

    if ab_info["corner_tilt_pct"] >= 15.0:
        findings.append(
            {
                "severity": "warn",
                "title": "检测到传感器/光学像场倾斜",
                "detail": ab_info["backfocus_diagnosis"],
            }
        )
        recs.append(
            {
                "op": "spatially_variant_deconv",
                "label": "3×3 Moffat 空间变化反卷积",
                "reason": "针对不同象限 PSF 分块收紧边缘星点",
                "params": {"grid_n": 3, "iterations": 6},
            }
        )
        score -= 10
    else:
        findings.append(
            {
                "severity": "ok",
                "title": "光学像场一致性",
                "detail": f"中心 FWHM={ab_info['center_fwhm']:.2f}px · 四角差异 {ab_info['corner_tilt_pct']:.1f}%",
            }
        )

    if n_eval["snr_db"] < 18.0:
        findings.append(
            {
                "severity": "warn",
                "title": "线性背景信噪比偏低",
                "detail": f"SNR={n_eval['snr_db']:.1f} dB (σ={n_eval['sigma_lum']:.5f})，建议保边小波降噪。",
            }
        )
        recs.append(
            {
                "op": "mmt",
                "label": "MMT 无振铃多尺度降噪",
                "reason": "抑制高频底噪同时不损伤星点边缘",
                "params": {"n_layers": 3, "amount": 0.55},
            }
        )
        score -= 8
    else:
        findings.append(
            {
                "severity": "ok",
                "title": "背景信噪比状态",
                "detail": f"SNR={n_eval['snr_db']:.1f} dB (σ={n_eval['sigma_lum']:.5f})",
            }
        )

    if green_cast > 0.65:
        findings.append(
            {
                "severity": "warn",
                "title": "拜耳绿色通道轻微偏高",
                "detail": f"绿道背景偏移 {green_cast:.2f}×MAD，建议执行色彩平衡或 SCNR。",
            }
        )
        recs.append(
            {
                "op": "spcc",
                "label": "SPCC 光谱色彩校准",
                "reason": "基于星点黑体模型还原真实天体白平衡",
                "params": {"white_ref": "G2V", "sensor_profile": "generic_osc"},
            }
        )
        score -= 6

    if band_ratio > 0.35:
        findings.append(
            {
                "severity": "warn",
                "title": "存在传感器行/列固定条纹",
                "detail": f"条纹抖动比={band_ratio:.2f}，建议使用 CMOS DeBanding 消除。",
            }
        )
        recs.append(
            {
                "op": "debanding",
                "label": "Canon/CMOS 条纹去噪",
                "reason": "抑制背景横向/纵向固定条纹底噪",
                "params": {"amount": 0.75, "direction": "horizontal"},
            }
        )
        score -= 6

    if is_linear:
        findings.append(
            {
                "severity": "ok",
                "title": "图像处于未拉伸线性态",
                "detail": f"中位亮度={med_lum:.4f}，适合直接进入去光害 / SPCC / 反卷积，再做 MAS 拉伸。",
            }
        )
        recs.append(
            {
                "op": "mas",
                "label": "MAS 多尺度自适应拉伸",
                "reason": "线性处理完后温和展开星云层次与暗尘埃",
                "params": {"target_bg": 0.16, "aggressiveness": 0.65, "highlight_protection": 0.75},
            }
        )

    if clipped_hi > 1.5:
        findings.append(
            {
                "severity": "critical",
                "title": "高光星核/星云核心存在过曝截断",
                "detail": f"过曝像素比例={clipped_hi:.2f}%，建议加入短曝光底图执行 HDRComposition。",
            }
        )
        score -= 10

    if not recs:
        recs.append(
            {
                "op": "mmt",
                "label": "MMT 轻度精细降噪",
                "reason": "图像健康度优秀，可做轻度平滑后继续调色",
                "params": {"n_layers": 3, "amount": 0.35},
            }
        )

    return {
        "overall_score": int(max(30, min(100, score))),
        "is_linear": is_linear,
        "has_wcs": has_wcs,
        "metrics": {
            "median_lum": round(med_lum, 5),
            "clipped_high_pct": round(clipped_hi, 3),
            "clipped_low_pct": round(clipped_lo, 3),
            "gradient_span": round(grad_span, 5),
            "snr_db": n_eval["snr_db"],
            "sigma_lum": n_eval["sigma_lum"],
            "center_fwhm": ab_info["center_fwhm"],
            "corner_tilt_pct": ab_info["corner_tilt_pct"],
            "backfocus_diagnosis": ab_info["backfocus_diagnosis"],
        },
        "findings": findings,
        "recommended_pipeline": recs,
    }


def render_timelapse_gif(
    frames: list[np.ndarray],
    duration_ms: int = 350,
    max_dim: int = 720,
    apply_stf: bool = True,
) -> bytes:
    """Render a multi-frame Blink / Comet sequence into a lossless-preview animated GIF."""
    import io

    from PIL import Image

    from backend.engine.stf import render_preview_png

    if len(frames) < 2:
        raise ValueError("延时 GIF 导出至少需要 2 帧图像")

    pil_frames: list[Image.Image] = []
    target_size: tuple[int, int] | None = None
    for arr in frames:
        png = render_preview_png(arr, stf_enabled=apply_stf, max_dim=int(max_dim))
        im = Image.open(io.BytesIO(png)).convert("RGB")
        if target_size is None:
            target_size = im.size
        elif im.size != target_size:
            im = im.resize(target_size, Image.Resampling.BILINEAR)
        pil_frames.append(im.convert("P", palette=Image.Palette.ADAPTIVE, colors=256))

    buf = io.BytesIO()
    pil_frames[0].save(
        buf,
        format="GIF",
        save_all=True,
        append_images=pil_frames[1:],
        duration=max(80, min(3000, int(duration_ms))),
        loop=0,
    )
    return buf.getvalue()


def probe_single_star_psf(
    data: np.ndarray,
    x: float,
    y: float,
    header: dict[str, Any] | None = None,
    box_radius: int = 15,
) -> dict[str, Any]:
    """Interactive Single-Star Moffat PSF Inspector & Aperture Photometry Probe."""
    import math

    from backend.engine.denoise_sharpen import fit_moffat_2d

    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)
    lum = _lum2d(work)
    h, w = lum.shape
    r = max(9, min(24, int(box_radius)))

    ix0 = max(6, min(w - 7, int(round(float(x)))))
    iy0 = max(6, min(h - 7, int(round(float(y)))))
    snap_win = lum[max(0, iy0 - 6) : min(h, iy0 + 7), max(0, ix0 - 6) : min(w, ix0 + 7)]
    py_l, px_l = np.unravel_index(int(np.argmax(snap_win)), snap_win.shape)
    sx = max(0, ix0 - 6) + int(px_l)
    sy = max(0, iy0 - 6) + int(py_l)

    x0 = max(0, sx - r)
    x1 = min(w, sx + r + 1)
    y0 = max(0, sy - r)
    y1 = min(h, sy + r + 1)
    cut = lum[y0:y1, x0:x1].astype(np.float64)

    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float64)
    border = np.concatenate([cut[0, :], cut[-1, :], cut[1:-1, 0], cut[1:-1, -1]])
    sky_bg = float(np.median(border)) if border.size else float(np.percentile(cut, 15.0))
    sky_mad = max(1.4826 * float(np.median(np.abs(border - sky_bg))) if border.size else 1e-4, 1e-5)

    sig_cut = np.maximum(cut - sky_bg, 0.0)
    tot_sig = float(np.sum(sig_cut))
    if tot_sig > 1e-5:
        cx_cen = float(np.sum(xx * sig_cut) / tot_sig)
        cy_cen = float(np.sum(yy * sig_cut) / tot_sig)
    else:
        cx_cen, cy_cen = float(sx), float(sy)

    moff = fit_moffat_2d(cut)
    if moff is not None:
        fwhm = float(moff["fwhm"])
        ax = float(moff["ax"])
        ay = float(moff["ay"])
        beta = float(moff["beta"])
        ecc = float(moff["eccentricity"])
        theta_deg = float(moff["theta_deg"])
        fwhm_scale = 2.0 * math.sqrt(max(2.0 ** (1.0 / beta) - 1.0, 1e-5))
        fwhm_x = ax * fwhm_scale
        fwhm_y = ay * fwhm_scale
    else:
        # Moment fallback
        dx = xx - cx_cen
        dy = yy - cy_cen
        mxx = float(np.sum(sig_cut * dx * dx) / max(tot_sig, 1e-6))
        myy = float(np.sum(sig_cut * dy * dy) / max(tot_sig, 1e-6))
        fwhm_x = 2.355 * math.sqrt(max(mxx, 0.25))
        fwhm_y = 2.355 * math.sqrt(max(myy, 0.25))
        fwhm = math.sqrt(fwhm_x * fwhm_y)
        beta = 3.0
        ecc = math.sqrt(max(0.0, 1.0 - (min(fwhm_x, fwhm_y) / max(fwhm_x, fwhm_y, 1e-5)) ** 2))
        theta_deg = 0.0

    peak_val = float(np.max(cut))
    saturated = peak_val >= 0.97
    dist = np.hypot(xx - cx_cen, yy - cy_cen)
    ap_mask = dist <= max(3.5, fwhm * 1.4)
    ann_mask = (dist >= max(5.5, fwhm * 1.8)) & (dist <= float(r))
    sky_ann = float(np.median(cut[ann_mask])) if int(np.sum(ann_mask)) >= 8 else sky_bg
    net_flux = max(float(np.sum(cut[ap_mask] - sky_ann)), 1e-5)
    n_ap = max(1, int(np.sum(ap_mask)))
    snr = net_flux / (math.sqrt(n_ap) * sky_mad)

    zp = 14.0
    if header and "SPFC_ZP" in header:
        try:
            zp = float(header["SPFC_ZP"])
        except Exception:
            zp = 14.0
    est_mag = zp - 2.5 * math.log10(net_flux)

    # Radial observed & fitted Moffat 1D profile
    alpha_r = fwhm / (2.0 * math.sqrt(max(2.0 ** (1.0 / beta) - 1.0, 1e-5)))
    amp_obs = max(peak_val - sky_ann, 1e-5)
    profile: list[dict[str, float]] = []
    for rad_i in np.linspace(0.0, min(float(r), 10.0), 21):
        shell = (dist >= max(0.0, rad_i - 0.5)) & (dist <= rad_i + 0.5)
        obs_v = float(np.mean(cut[shell] - sky_ann) / amp_obs) if np.any(shell) else 0.0
        fit_v = float((1.0 + (rad_i / max(alpha_r, 0.25)) ** 2) ** (-beta))
        profile.append({"r": round(float(rad_i), 2), "obs": round(obs_v, 4), "fit": round(fit_v, 4)})

    return {
        "x": round(cx_cen, 2),
        "y": round(cy_cen, 2),
        "fwhm": round(fwhm, 3),
        "fwhm_x": round(fwhm_x, 3),
        "fwhm_y": round(fwhm_y, 3),
        "beta": round(beta, 2),
        "eccentricity": round(ecc, 3),
        "theta_deg": round(theta_deg, 1),
        "peak": round(peak_val, 4),
        "saturated": bool(saturated),
        "flux": round(net_flux, 4),
        "sky_bg": round(sky_ann, 5),
        "snr": round(float(snr), 1),
        "est_mag": round(float(est_mag), 2),
        "radial_profile": profile,
    }
