"""Ground-truth scientific calibration benchmark suite for AstroLab."""

from __future__ import annotations

import time
from typing import Any

import cv2
import numpy as np

from backend.engine.background import gradient_correction
from backend.engine.color import spcc_calibrate
from backend.engine.denoise_sharpen import (
    dynamic_psf_deconvolution,
    mmt_denoise,
    recombine_stars,
    separate_stars,
    tgv_denoise,
)
from backend.engine.io_handler import generate_synthetic_nebula, generate_synthetic_stack_dataset
from backend.engine.preprocess import (
    _optimize_dark_scale,
    align_frame,
    align_frame_tps,
    calibrate_light,
    detect_stars,
    integrate_frames,
    measure_subframe_quality,
    run_wbpp_pipeline,
)


def _check_entry(
    cid: str,
    name: str,
    passed: bool,
    measured: str,
    threshold: str,
    detail: str,
    t0: float,
) -> dict[str, Any]:
    return {
        "id": cid,
        "name": name,
        "passed": bool(passed),
        "measured": measured,
        "threshold": threshold,
        "detail": detail,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
    }


def run_calibration_benchmark() -> dict[str, Any]:
    """Run 8 quantitative ground-truth inversion & physics-conservation checks."""
    t_all = time.perf_counter()
    checks: list[dict[str, Any]] = []

    # 1. Instrumental Calibration Inversion (Bias + 1.35x Dark + 30% Flat Vignette)
    t0 = time.perf_counter()
    h, w = 160, 200
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / (w * 0.5)
    ny = (yy - h * 0.5) / (h * 0.5)
    true_sky = np.full((h, w, 3), 0.18, dtype=np.float32)
    true_sky += 0.25 * np.exp(-((nx * 2.2) ** 2 + (ny * 2.2) ** 2))[..., np.newaxis]
    bias = np.full((h, w, 3), 0.02, dtype=np.float32)
    rng_cal = np.random.default_rng(101)
    dark_sig = np.full((h, w, 3), 0.02, dtype=np.float32)
    # Realistic hot pixels & amp glow gradient so Dark Optimization locks onto thermal pattern
    hy = rng_cal.integers(4, h - 4, 80)
    hx = rng_cal.integers(4, w - 4, 80)
    dark_sig[hy, hx, :] += rng_cal.uniform(0.15, 0.35, (80, 1)).astype(np.float32)
    dark_sig += 0.03 * np.exp(-((nx - 0.9) ** 2 + (ny - 0.9) ** 2) * 3.0)[..., np.newaxis]

    raw_flat = np.clip(1.0 - 0.30 * (nx * nx + ny * ny), 0.5, 1.0)[..., np.newaxis].astype(np.float32)
    flat_norm = raw_flat / float(np.median(raw_flat))
    raw_light = np.clip(true_sky * flat_norm + bias + 1.35 * dark_sig, 0.0, 1.0).astype(np.float32)
    k_est = _optimize_dark_scale(raw_light - bias, dark_sig)
    cal = calibrate_light(
        raw_light,
        master_bias=bias,
        master_dark=bias + dark_sig,
        master_flat=bias + 0.6 * raw_flat,
        master_flat_dark=bias,
        dark_optimization=True,
    )
    mae = float(np.mean(np.abs(cal - true_sky)))
    checks.append(
        _check_entry(
            "calibration_inversion",
            "仪器物理校准反演 (DarkOpt + Flat)",
            mae < 0.005 and abs(k_est - 1.35) < 0.12,
            f"MAE={mae:.5f}, k={k_est:.3f}",
            "MAE < 0.005, k ∈ [1.23, 1.47]",
            "验证 Bias/热缩放 Dark/FlatDark/Flat 逆向物理还原精度",
            t0,
        )
    )

    # 2. Subpixel Star Alignment Accuracy
    t0 = time.perf_counter()
    neb_ref, _ = generate_synthetic_nebula(320, 240, seed=42)
    dx_true, dy_true, ang_true = 8.4, -5.6, 1.2
    m_fwd = cv2.getRotationMatrix2D((160.0, 120.0), ang_true, 1.0)
    m_fwd[0, 2] += dx_true
    m_fwd[1, 2] += dy_true
    shifted = cv2.warpAffine(neb_ref, m_fwd, (320, 240), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    ref_stars = detect_stars(neb_ref)
    tgt_stars = detect_stars(shifted)
    _, a_info = align_frame(shifted, ref_stars, tgt_stars, (240, 320))
    # Inverse transform brings shifted back by (-dx_true, -dy_true, -ang_true)
    err_dx = abs(a_info["dx"] + dx_true)
    err_dy = abs(a_info["dy"] + dy_true)
    err_ang = abs(a_info["angle_deg"] - ang_true)
    checks.append(
        _check_entry(
            "subpixel_star_alignment",
            "亚像素星点三角配准精度",
            a_info["success"] and err_dx < 0.5 and err_dy < 0.5 and err_ang < 0.25,
            f"Δerr=({err_dx:.2f}, {err_dy:.2f})px, Δθ={err_ang:.2f}°",
            "位置误差 < 0.5 px, 角度 < 0.25°",
            "注入已知位移 (+8.4, -5.6)px 与 1.2° 旋转，校验 RANSAC 几何求解精度",
            t0,
        )
    )

    # 3. Satellite Trail Rejection & SNR Boost in WBPP
    t0 = time.perf_counter()
    ds = generate_synthetic_stack_dataset(width=256, height=192, n_lights=5, seed=7)
    light_items = [(n, arr) for n, arr, _ in ds["lights"]]
    master, diag = run_wbpp_pipeline(
        light_items=light_items,
        darks=ds["darks"],
        flats=ds["flats"],
        biases=ds["biases"],
        integration_method="winsorized_sigma",
        sigma_low=2.5,
        sigma_high=2.5,
    )
    sat_peak = float(np.max(ds["lights"][2][1][38:44, 18:24]))
    master_patch = float(np.max(master[38:44, 18:24]))
    raw_mad = measure_subframe_quality(ds["lights"][0][1])["noise_mad"]
    stk_mad = measure_subframe_quality(master)["noise_mad"]
    snr_gain = raw_mad / max(stk_mad, 1e-6)
    checks.append(
        _check_entry(
            "satellite_rejection_snr",
            "多帧异常剔除与信噪比提升",
            all(d["status"] == "OK" for d in diag) and master_patch < sat_peak * 0.4 and snr_gain > 1.3,
            f"卫星残留={master_patch:.3f} (原{sat_peak:.3f}), 噪声降为1/{snr_gain:.2f}",
            "残留 < 原40%, 噪声降 > 1.3x",
            "5帧合成数据集注入卫星轨迹与暗角，验证 Winsorized Sigma 剔除与 SNR 提升",
            t0,
        )
    )

    # 4. Gradient Suppression & Nebula Flux Conservation
    t0 = time.perf_counter()
    clean_neb, _ = generate_synthetic_nebula(240, 180, seed=55)
    gy, gx = np.mgrid[0:180, 0:240].astype(np.float32)
    inj_grad = (0.14 * (gx / 240.0) + 0.10 * (gy / 180.0))[..., np.newaxis]
    polluted = np.clip(clean_neb + inj_grad, 0.0, 1.0).astype(np.float32)
    gc_out, _ = gradient_correction(polluted, scale=4.0, smoothness=0.6, structure_protection=0.8)
    # Measure corner dark-sky std before vs after
    bg_before_std = float(np.std(polluted[:30, :30, 0] - polluted[-30:, -30:, 0]))
    corner_diff_before = abs(float(np.median(polluted[-30:, -30:, 0])) - float(np.median(polluted[:30, :30, 0])))
    corner_diff_after = abs(float(np.median(gc_out[-30:, -30:, 0])) - float(np.median(gc_out[:30, :30, 0])))
    neb_peak_before = float(np.percentile(clean_neb[..., 0], 99.0) - np.median(clean_neb[..., 0]))
    neb_peak_after = float(np.percentile(gc_out[..., 0], 99.0) - np.median(gc_out[..., 0]))
    flux_keep = neb_peak_after / max(neb_peak_before, 1e-5)
    _ = bg_before_std
    checks.append(
        _check_entry(
            "gradient_suppression_flux",
            "光害梯度抑制与星云通量守恒",
            corner_diff_after < corner_diff_before * 0.25 and 0.80 <= flux_keep <= 1.20,
            f"对角梯度差 {corner_diff_before:.3f}→{corner_diff_after:.3f}, 通量保留 {flux_keep*100:.1f}%",
            "梯度差降 > 75%, 通量保留 80–120%",
            "验证 GC 去光害消除斜坡梯度同时不误扣中心星云亮度",
            t0,
        )
    )

    # 5. SPCC Color Balance & Stellar Flux Linearity
    t0 = time.perf_counter()
    skewed = neb_ref.copy()
    skewed[..., 0] = np.clip(skewed[..., 0] * 1.28 + 0.015, 0.0, 1.0)
    skewed[..., 2] = np.clip(skewed[..., 2] * 0.78, 0.0, 1.0)
    spcc_out, sp_info = spcc_calibrate(skewed, white_ref="G2V", sensor_profile="generic_osc")
    # Background channels must be neutralized
    bg_spread = max(float(np.median(spcc_out[..., c])) for c in range(3)) - min(
        float(np.median(spcc_out[..., c])) for c in range(3)
    )
    # Check linearity correlation across channels vs reference
    corr_g = float(np.corrcoef(neb_ref[..., 1].ravel()[::16], spcc_out[..., 1].ravel()[::16])[0, 1])
    checks.append(
        _check_entry(
            "spcc_color_linearity",
            "SPCC 恒星色彩平衡与线性度",
            sp_info["stars_used"] >= 10 and bg_spread < 0.008 and corr_g > 0.995,
            f"参考星={sp_info['stars_used']}, 背景色差={bg_spread:.4f}, R²={corr_g**2:.4f}",
            "背景色差 < 0.008, R² > 0.99",
            "人为施加强烈 R/B 偏色与底噪偏移，验证 SPCC 中和还原与线性保真",
            t0,
        )
    )

    # 6. 32-bit Star/Nebula Separation Energy Conservation
    t0 = time.perf_counter()
    starless, stars = separate_stars(neb_ref, sensitivity=3.5, halo_radius=3)
    recomb = recombine_stars(starless, stars, star_strength=1.0)
    max_recon_err = float(np.max(np.abs(recomb - neb_ref)))
    checks.append(
        _check_entry(
            "star_separation_conservation",
            "32-bit 星点/星云分离无损守恒",
            max_recon_err < 3e-3,
            f"最大重建误差={max_recon_err:.5f}",
            "误差 < 0.003",
            "验证 Screen 互补方程 1 - (1 - Starless)(1 - Stars) == 原图",
            t0,
        )
    )

    # 7. Multiscale Denoise (MMT + TGV) SNR vs Star Preservation
    t0 = time.perf_counter()
    rng = np.random.default_rng(77)
    noisy = np.clip(neb_ref + rng.normal(0, 0.025, neb_ref.shape), 0.0, 1.0).astype(np.float32)
    mmt_out = mmt_denoise(noisy, n_layers=4, sigma_scale=2.5, amount=0.75)
    tgv_out = tgv_denoise(mmt_out, strength=0.025, chrominance_boost=1.5)
    noisy_mad = measure_subframe_quality(noisy)["noise_mad"]
    clean_mad = measure_subframe_quality(tgv_out)["noise_mad"]
    noise_drop = 1.0 - (clean_mad / max(noisy_mad, 1e-6))
    peak_keep = float(np.max(tgv_out)) / max(float(np.max(neb_ref)), 1e-5)
    checks.append(
        _check_entry(
            "multiscale_denoise_snr",
            "MMT + TGV 降噪与星点峰值保留",
            noise_drop > 0.45 and peak_keep > 0.70,
            f"背景噪声降低 {noise_drop*100:.1f}%, 亮星峰值保留 {peak_keep*100:.1f}%",
            "降噪 > 45%, 峰值保留 > 70%",
            "验证多尺度中值与 TGV 在强降噪同时不抹平锐利星点",
            t0,
        )
    )

    # 8. DynamicPSF Deconvolution Sharpening
    t0 = time.perf_counter()
    blurred = cv2.GaussianBlur(neb_ref, (0, 0), sigmaX=1.6, sigmaY=1.6)
    fwhm_before = measure_subframe_quality(blurred)["median_fwhm"]
    sharp_out, psf_info = dynamic_psf_deconvolution(blurred, iterations=10, deringing=0.01)
    fwhm_after = measure_subframe_quality(sharp_out)["median_fwhm"]
    checks.append(
        _check_entry(
            "dynamic_psf_deconvolution",
            "DynamicPSF 实测点扩散函数反卷积",
            1.0 <= psf_info["effective_sigma"] <= 3.5 and fwhm_after < fwhm_before,
            f"测得σ={psf_info['effective_sigma']}, FWHM {fwhm_before:.2f}→{fwhm_after:.2f}px",
            "FWHM 显著收敛减小",
            "对模糊星场自动拟合星点 PSF 并验证 RL 反卷积锐化收敛",
            t0,
        )
    )

    # 9. Multi-Panel Mosaic Stitching & Seam Matching
    t0 = time.perf_counter()
    from backend.engine.mosaic import generate_synthetic_mosaic_panels, stitch_mosaic

    panels = generate_synthetic_mosaic_panels(seed=24)
    mosaic_out, mos_info = stitch_mosaic(panels, feather_px=36, match_gradients=True)
    # Check seam continuity along overlap x=220..440 vs panel 1
    p1_ref = panels[0][1]
    seam_err = float(np.mean(np.abs(mosaic_out[40:320, 230:410] - p1_ref[40:320, 230:410])))
    checks.append(
        _check_entry(
            "mosaic_stitch_accuracy",
            "多面板马赛克配准与无缝梯度匹配",
            mos_info["width"] > 560 and seam_err < 0.03,
            f"输出 {mos_info['width']}×{mos_info['height']}, 重叠接缝误差={seam_err:.4f}",
            "宽度 > 560px, 接缝误差 < 0.03",
            "对含旋转与亮度偏移的两幅重叠星野面板进行配准羽化拼接",
            t0,
        )
    )

    # 10. Non-Destructive Pipeline Replay Determinism
    t0 = time.perf_counter()
    from backend.engine.pipeline import apply_single_step
    from backend.state import Document

    doc = Document(id="bm_doc", name="bm.fits", data=neb_ref.copy())
    s1, _ = apply_single_step(doc.data, "gradient_correction", {"scale": 4.0})
    doc.push_history("GC", {"scale": 4.0}, s1, op="gradient_correction")
    s2, _ = apply_single_step(doc.data, "scnr", {"channel": "G", "amount": 0.9})
    doc.push_history("SCNR", {"channel": "G", "amount": 0.9}, s2, op="scnr")
    s3, _ = apply_single_step(doc.data, "mas", {"target_bg": 0.20})
    doc.push_history("MAS", {"target_bg": 0.20}, s3, op="mas")

    # Edit step 1 and mute step 2
    doc.edit_step(1, {"scale": 3.0, "smoothness": 0.5, "structure_protection": 0.8, "correction": "subtract"})
    doc.toggle_step(2)
    ref_1, _ = apply_single_step(neb_ref, "gradient_correction", {"scale": 3.0, "smoothness": 0.5, "structure_protection": 0.8, "correction": "subtract"})
    ref_3, _ = apply_single_step(ref_1, "mas", {"target_bg": 0.20})
    replay_err = float(np.max(np.abs(doc.data - ref_3)))
    checks.append(
        _check_entry(
            "non_destructive_pipeline_replay",
            "非破坏式管线参数重编辑与确定性重算",
            replay_err < 1e-5,
            f"重算最大误差={replay_err:.2e}",
            "误差 < 1e-5",
            "修改前序步骤参数并屏蔽中间步骤，校验下游自动重算与从零执行完全一致",
            t0,
        )
    )

    # 11. True CFA Bayer Drizzle Color Fidelity
    t0 = time.perf_counter()
    from backend.engine.preprocess import cfa_drizzle_integrate

    patch_rgb = neb_ref[40:168, 40:168].copy()
    dither_shifts = [(0.0, 0.0), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5)]
    cfa_list: list[np.ndarray] = []
    mat_list: list[np.ndarray] = []
    for dx_s, dy_s in dither_shifts:
        m_back = np.array([[1.0, 0.0, -dx_s], [0.0, 1.0, -dy_s]], dtype=np.float32)
        shifted_rgb = cv2.warpAffine(patch_rgb, m_back, (128, 128), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        cfa = np.empty((128, 128), dtype=np.float32)
        cfa[0::2, 0::2] = shifted_rgb[0::2, 0::2, 0]
        cfa[0::2, 1::2] = shifted_rgb[0::2, 1::2, 1]
        cfa[1::2, 0::2] = shifted_rgb[1::2, 0::2, 1]
        cfa[1::2, 1::2] = shifted_rgb[1::2, 1::2, 2]
        cfa_list.append(cfa)
        mat_list.append(np.array([[1.0, 0.0, dx_s], [0.0, 1.0, dy_s]], dtype=np.float32))

    cfa_out = cfa_drizzle_integrate(cfa_list, mat_list, pattern="RGGB", scale=2)
    truth_2x = cv2.resize(patch_rgb, (256, 256), interpolation=cv2.INTER_CUBIC)
    cfa_mae = float(np.mean(np.abs(cfa_out[6:-6, 6:-6] - truth_2x[6:-6, 6:-6])))
    checks.append(
        _check_entry(
            "cfa_drizzle_color_fidelity",
            "CFA Bayer Drizzle 2x 真彩超采样还原",
            cfa_out.shape == (256, 256, 3) and cfa_mae < 0.03,
            f"输出 {cfa_out.shape[1]}×{cfa_out.shape[0]} RGB, MAE={cfa_mae:.4f}",
            "MAE < 0.030",
            "对 4 帧亚像素抖动 RGGB 拜耳原始帧直接超采样投影，无需预解拜耳插值损失",
            t0,
        )
    )

    # 12. ChannelMatch Sub-pixel Atmospheric Dispersion Alignment
    t0 = time.perf_counter()
    from backend.engine.color import channel_match

    h_n, w_n = neb_ref.shape[:2]
    misaligned = neb_ref.copy()
    misaligned[..., 0] = cv2.warpAffine(
        neb_ref[..., 0], np.array([[1.0, 0.0, 2.4], [0.0, 1.0, -1.6]], dtype=np.float32), (w_n, h_n), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT
    )
    misaligned[..., 2] = cv2.warpAffine(
        neb_ref[..., 2], np.array([[1.0, 0.0, -1.8], [0.0, 1.0, 2.2]], dtype=np.float32), (w_n, h_n), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT
    )
    err_before = float(np.mean(np.abs(misaligned[12:-12, 12:-12] - neb_ref[12:-12, 12:-12])))
    realigned, cm_info = channel_match(misaligned, auto_align=True)
    err_after = float(np.mean(np.abs(realigned[12:-12, 12:-12] - neb_ref[12:-12, 12:-12])))
    r_err = float(np.hypot(cm_info["r_shift"][0] + 2.4, cm_info["r_shift"][1] - 1.6))
    checks.append(
        _check_entry(
            "channel_match_subpixel_adc",
            "ChannelMatch 亚像素大气色散配准",
            err_after < err_before * 0.35 and r_err < 0.35,
            f"误差 {err_before:.4f}→{err_after:.4f}, R位移残差={r_err:.2f}px",
            "误差降 > 65%, 位移残差 < 0.35px",
            "对 R(+2.4,-1.6) / B(-1.8,+2.2) 错位帧执行高通相位相关亚像素自动对齐",
            t0,
        )
    )

    # 13. 2D Elliptical Moffat PSF Fitting Accuracy
    t0 = time.perf_counter()
    from backend.engine.denoise_sharpen import fit_moffat_2d

    yy, xx = np.mgrid[0:19, 0:19].astype(np.float64)
    ct, st = np.cos(0.4), np.sin(0.4)
    xr = (xx - 9.2) * ct + (yy - 8.8) * st
    yr = -(xx - 9.2) * st + (yy - 8.8) * ct
    ax_t, ay_t, beta_t = 2.8, 2.2, 3.2
    true_fwhm = 2.0 * float(np.sqrt(ax_t * ay_t)) * float(np.sqrt(2.0 ** (1.0 / beta_t) - 1.0))
    moffat_star = (0.04 + 0.72 * np.power(1.0 + (xr / ax_t) ** 2 + (yr / ay_t) ** 2, -beta_t)).astype(np.float32)
    mfit = fit_moffat_2d(moffat_star)
    fwhm_err = abs(mfit["fwhm"] - true_fwhm) if mfit else 99.0
    beta_err = abs(mfit["beta"] - beta_t) if mfit else 99.0
    checks.append(
        _check_entry(
            "moffat_psf_fit_accuracy",
            "2D 椭圆 Moffat PSF 参数反演",
            mfit is not None and fwhm_err < 0.20 and beta_err < 0.45,
            f"ΔFWHM={fwhm_err:.3f}px, Δβ={beta_err:.3f}",
            "ΔFWHM < 0.20px, Δβ < 0.45",
            "拟合已知真值 (ax=2.8, ay=2.2, β=3.2) 的椭圆 Moffat 星点轮廓",
            t0,
        )
    )

    # 14. ESD & LinearFit Multi-Outlier Clipping Rejection
    t0 = time.perf_counter()
    rng_esd = np.random.default_rng(2026)
    esd_stack = rng_esd.normal(0.15, 0.01, (14, 48, 48, 3)).astype(np.float32)
    esd_stack[1, 20:24, :, :] = 0.92
    esd_stack[5, 20:24, :, :] = 0.88
    esd_stack[11, 20:24, :, :] = 0.95
    esd_stack = np.clip(esd_stack, 0.0, 1.0)
    esd_out = integrate_frames(list(esd_stack), method="esd")
    lf_out = integrate_frames(list(esd_stack), method="linear_fit", sigma_low=2.5, sigma_high=2.5)
    esd_err = abs(float(np.median(esd_out[20:24, :, :])) - 0.15)
    lf_err = abs(float(np.median(lf_out[20:24, :, :])) - 0.15)
    checks.append(
        _check_entry(
            "esd_and_linearfit_rejection",
            "ESD 与 LinearFit 多帧强异常剔除",
            esd_err < 0.025 and lf_err < 0.025,
            f"ESD残余={esd_err:.4f}, LinearFit残余={lf_err:.4f}",
            "双方残余偏差均 < 0.025",
            "14 帧叠加中 3 帧混入强卫星划痕 (0.88–0.95)，校验 Rosner ESD 与斜率拟合剔除精度",
            t0,
        )
    )

    # 15. 2D TPS Non-Rigid Optical Distortion Correction
    t0 = time.perf_counter()

    h_t, w_t = neb_ref.shape[:2]
    yy_t, xx_t = np.mgrid[0:h_t, 0:w_t].astype(np.float32)
    nx_t = (xx_t - w_t * 0.5) / (w_t * 0.5)
    ny_t = (yy_t - h_t * 0.5) / (h_t * 0.5)
    r2_t = nx_t * nx_t + ny_t * ny_t
    # Apply smooth 2.5px barrel/pincushion radial distortion
    map_x_t = (xx_t + nx_t * r2_t * 2.4).astype(np.float32)
    map_y_t = (yy_t + ny_t * r2_t * 2.4).astype(np.float32)
    distorted = cv2.remap(neb_ref, map_x_t, map_y_t, interpolation=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    rs = detect_stars(neb_ref, threshold_sigma=5.0, max_stars=80)
    ts = detect_stars(distorted, threshold_sigma=5.0, max_stars=80)
    aff_img, _ = align_frame(distorted, rs, ts, (h_t, w_t))
    tps_img, tps_info = align_frame_tps(distorted, rs, ts, (h_t, w_t))
    mae_aff = float(np.mean(np.abs(aff_img[12:-12, 12:-12] - neb_ref[12:-12, 12:-12])))
    mae_tps = float(np.mean(np.abs(tps_img[12:-12, 12:-12] - neb_ref[12:-12, 12:-12])))
    checks.append(
        _check_entry(
            "tps_nonrigid_distortion_registration",
            "2D TPS 非刚性镜头畸变配准",
            bool(tps_info.get("tps_applied")) and mae_tps <= mae_aff,
            f"控制点={tps_info.get('tps_controls', 0)}, MAE {mae_aff:.5f}→{mae_tps:.5f}",
            "TPS 生效且全局残差低于纯刚性仿射",
            "对含径向边缘畸变的帧对比全局 RANSAC 仿射与 2D 薄板样条非刚性配准误差",
            t0,
        )
    )

    # 16. Blind Quad-Hash Plate Solving (Zero Hints)
    t0 = time.perf_counter()
    from backend.engine.astrometry import (
        PHOTOMETRIC_STARS,
        blind_solve_quad_hash,
        build_tan_wcs_header,
        parse_wcs,
    )

    true_ra, true_dec, true_scale, true_rot = 83.82, -5.39, 14.0, 25.0
    truth_hdr = build_tan_wcs_header(400, 320, true_ra, true_dec, true_scale, true_rot)
    w_true = parse_wcs(truth_hdr, 400, 320)
    synth_stars: list[dict[str, float]] = []
    if w_true is not None:
        rng_q = np.random.default_rng(77)
        for sname, sra, sdec, smag, _, _ in PHOTOMETRIC_STARS:
            if abs(sra - true_ra) < 2.0 and abs(sdec - true_dec) < 2.0:
                px, py = w_true.world_to_pixel_values(sra, sdec)
                fx, fy = float(px), float(py)
                if 10.0 <= fx <= 390.0 and 10.0 <= fy <= 310.0:
                    synth_stars.append(
                        {
                            "x": fx + float(rng_q.normal(0.0, 0.2)),
                            "y": fy + float(rng_q.normal(0.0, 0.2)),
                            "flux": float(10.0 ** (0.4 * (10.0 - smag))),
                        }
                    )
        synth_stars.sort(key=lambda s: -s["flux"])
    bres = blind_solve_quad_hash(synth_stars, 400, 320)
    if bres is not None:
        _, binfo = bres
        ang_err = float(np.hypot((binfo["ra_deg"] - true_ra) * np.cos(np.radians(true_dec)), binfo["dec_deg"] - true_dec))
        sc_err = abs(float(binfo["pixel_scale_arcsec"]) - true_scale)
    else:
        ang_err, sc_err = 99.0, 99.0
    checks.append(
        _check_entry(
            "blind_quad_hash_plate_solve",
            "Quad-Hash 无提示四星盲解星精度",
            bres is not None and ang_err < 0.25 and sc_err < 0.6,
            f"中心误差={ang_err:.3f}°, 尺度误差={sc_err:.2f}\"/px",
            "中心误差 < 0.25°, 尺度误差 < 0.6\"/px",
            "零天体名/零坐标提示，仅凭四星几何哈希反演天球坐标与旋转角",
            t0,
        )
    )

    # 17. HDRComposition Linear Multi-Exposure Fusion
    t0 = time.perf_counter()
    from backend.engine.advanced import (
        apply_defect_map,
        comet_alignment,
        debanding_reduction,
        detect_linear_defects,
        dynamic_alignment,
        generate_synthetic_comet_sequence,
        generate_synthetic_hdr_pair,
        hdr_composition,
    )

    long_hdr, short_hdr, true_hdr_norm = generate_synthetic_hdr_pair()
    hdr_out, hdr_info = hdr_composition([long_hdr, short_hdr], exposures=[300.0, 75.0])
    hdr_mae = float(np.mean(np.abs(hdr_out - true_hdr_norm)))
    checks.append(
        _check_entry(
            "hdr_composition_linearity",
            "HDRComposition 线性多曝光融合与核心还原",
            hdr_mae < 0.025 and hdr_info["dynamic_range_gain"] > 2.0,
            f"MAE={hdr_mae:.4f}, 动态增益={hdr_info['dynamic_range_gain']:.2f}x",
            "MAE < 0.025, 增益 > 2.0x",
            "对比长曝光过曝核心与短曝光线性标定合并结果，验证 Trapezium 核心细节物理还原",
            t0,
        )
    )

    # 18. CometAlignment Moving Comet vs Static Starfield Separation
    t0 = time.perf_counter()
    c_frames, c_pos, static_truth = generate_synthetic_comet_sequence()
    c_res = comet_alignment(c_frames, start_xy=c_pos[0], end_xy=c_pos[-1], star_subtract=True)
    comet_residual = float(np.percentile(np.abs(c_res["stars_only"] - static_truth), 99.8))
    c0x, c0y = int(round(c_pos[0][0])), int(round(c_pos[0][1]))
    comet_patch = c_res["comet_only"][max(0, c0y - 3) : c0y + 4, max(0, c0x - 3) : c0x + 4]
    comet_peak = float(np.max(comet_patch) - np.median(c_res["comet_only"]))
    checks.append(
        _check_entry(
            "comet_alignment_separation",
            "CometAlignment 移动彗星与静止星场分离",
            comet_residual < 0.12 and comet_peak > 0.35,
            f"静止星场残差={comet_residual:.4f}, 彗核峰值={comet_peak:.3f}",
            "残差 < 0.12, 彗核峰值 > 0.35",
            "5 帧以 (+16,-9)px/帧 移动彗星序列，验证仅星点 Sigma 剔除与仅彗星扣除静止星重叠精度",
            t0,
        )
    )

    # 19. DeBanding & LinearDefect Column Repair
    t0 = time.perf_counter()
    rng_db = np.random.default_rng(303)
    clean_db, _ = generate_synthetic_nebula(180, 140, seed=19)
    banded = clean_db.copy()
    row_noise = rng_db.uniform(-0.028, 0.028, (140, 1, 1)).astype(np.float32)
    banded = np.clip(banded + row_noise, 0.0, 1.0).astype(np.float32)
    debanded, db_info = debanding_reduction(banded, amount=0.95, direction="horizontal")
    bad_cols = [35, 88, 132]
    defected = debanded.copy()
    for bc in bad_cols:
        defected[:, bc, :] = 0.85
    col_err_before = float(np.mean(np.abs(defected[:, bad_cols, :] - clean_db[:, bad_cols, :])))
    dmap = detect_linear_defects(defected, sigma_threshold=4.0, orientation="columns")
    repaired = apply_defect_map(defected, dmap["defect_cols"], dmap["defect_rows"])
    col_err_after = float(np.mean(np.abs(repaired[:, bad_cols, :] - clean_db[:, bad_cols, :])))
    rms_drop = 1.0 - (db_info["banding_rms_after"] / max(db_info["banding_rms_before"], 1e-6))
    checks.append(
        _check_entry(
            "debanding_and_linear_defect_repair",
            "DeBanding 条纹抑制与 LinearDefect 坏列修复",
            rms_drop > 0.65 and col_err_after < col_err_before * 0.20,
            f"条纹RMS降 {rms_drop*100:.1f}%, 坏列误差 {col_err_before:.4f}→{col_err_after:.4f}",
            "条纹降 > 65%, 坏列误差降 > 80%",
            "注入 CMOS 横向固定条纹噪声与 3 条传感器坏列，验证高光保护去条纹与坏列中值定位修复",
            t0,
        )
    )

    # 20. DynamicAlignment Control Points & Disk-Backed mmap History Cache
    t0 = time.perf_counter()
    from backend.state import Document

    m_dyn = cv2.getRotationMatrix2D((160.0, 120.0), 14.0, 1.03)
    m_dyn[0, 2] += 11.5
    m_dyn[1, 2] -= 7.2
    src_dyn_pts = np.array([[60.0, 50.0], [260.0, 55.0], [70.0, 195.0], [250.0, 190.0]], dtype=np.float64)
    dst_dyn_pts = src_dyn_pts @ m_dyn[:, :2].T + m_dyn[:, 2]
    inv_m_dyn = cv2.invertAffineTransform(m_dyn)
    warped_dyn = cv2.warpAffine(neb_ref, inv_m_dyn, (320, 240), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    _, dyn_info = dynamic_alignment(warped_dyn, neb_ref, dst_dyn_pts.tolist(), src_dyn_pts.tolist(), mode="similarity")

    ref_copy = neb_ref.copy()
    mmap_doc = Document(id="bm_mmap", name="mmap_test.fits", data=ref_copy, mmap_threshold_bytes=1024)
    mmap_doc.push_history("step1", {}, np.clip(ref_copy * 0.9, 0.0, 1.0), op="scnr")
    is_mmapped = mmap_doc.history[0].is_mmapped
    mmap_err = float(np.max(np.abs(mmap_doc.history[0].data - ref_copy)))
    for ent in mmap_doc.history:
        ent.cleanup()

    checks.append(
        _check_entry(
            "dynamic_align_and_mmap_cache",
            "DynamicAlignment 控制点配准与 mmap 磁盘历史缓存",
            dyn_info["rms_px"] < 0.35 and is_mmapped and mmap_err == 0.0,
            f"配准RMS={dyn_info['rms_px']:.4f}px, mmap落盘={is_mmapped}, 还原误差={mmap_err:.1e}",
            "RMS < 0.35px, 历史快照无损落盘 mmap",
            "4 组控制点相似变换配准 + 历史帧卸载至磁盘 np.memmap 零拷贝无损读取验证",
            t0,
        )
    )

    # 21. Optical Aberration Tilt Detection & Smart Advisor
    t0 = time.perf_counter()
    from backend.engine.diagnostics import aberration_inspector, smart_advisor_diagnose

    # Build controlled uniform starfield + deliberate TR quadrant optical defocus
    ab_test = np.full((240, 320, 3), 0.04, dtype=np.float32)
    ayy, axx = np.mgrid[0:240, 0:320].astype(np.float32)
    for (sx, sy, sig) in [
        (36, 36, 1.3), (52, 52, 1.3), (160, 120, 1.3), (36, 204, 1.3), (56, 190, 1.3),
        (270, 204, 1.3), (288, 186, 1.3),
        (272, 36, 3.2), (290, 52, 3.2),
    ]:
        g = 0.65 * np.exp(-((axx - sx) ** 2 + (ayy - sy) ** 2) / (2.0 * sig * sig))
        ab_test += g[..., np.newaxis]
    ab_test = np.clip(ab_test, 0.0, 1.0)
    _, ab_info = aberration_inspector(ab_test, tile_size=80)
    adv_info = smart_advisor_diagnose(ab_test)
    checks.append(
        _check_entry(
            "aberration_tilt_and_advisor",
            "光学像场 3×3 倾斜诊断与智能顾问",
            ab_info["corner_tilt_pct"] > 15.0
            and ab_info["worst_corner"] == "TR"
            and 0 <= adv_info["overall_score"] <= 100
            and len(adv_info["findings"]) >= 3,
            f"倾斜={ab_info['corner_tilt_pct']:.1f}%, 最差角={ab_info['worst_corner']}, 评分={adv_info['overall_score']}",
            "准确检出 TR 角像场倾斜 > 15% 并生成推荐管线",
            "右上象限注入离焦散斑 (σ=3.2)，验证 3×3 AberrationInspector 与智能顾问诊断一致",
            t0,
        )
    )

    # 22. Local ONNX Runtime / CoreML Tiled Blending Inference
    t0 = time.perf_counter()
    from backend.engine.ai_onnx import build_minimal_onnx_test_model, run_onnx_tiled

    onnx_bytes = build_minimal_onnx_test_model(channels=3)
    sub_img = neb_ref[:120, :160].copy()
    onnx_out, onnx_meta = run_onnx_tiled(sub_img, onnx_bytes, tile_size=64, overlap=16, prefer_coreml=True)
    onnx_err = float(np.max(np.abs(onnx_out - sub_img)))
    checks.append(
        _check_entry(
            "onnx_coreml_tiled_inference",
            "本地 ONNX / CoreML 分块滑窗无缝推理",
            onnx_meta["tiles_run"] >= 6 and onnx_err < 1e-5,
            f"引擎={onnx_meta['provider']}, 分块={onnx_meta['tiles_run']}, 接缝误差={onnx_err:.1e}",
            "分块 >= 6 且无缝拼接误差 < 1e-5",
            "使用 ONNX Identity 计算图执行多块 Hann 羽化融合，验证 CoreML/CPU 分块推理数值无损",
            t0,
        )
    )

    # 23. Standalone StarAlignment & NSG Photometric Normalization
    t0 = time.perf_counter()
    from backend.engine.preprocess import (
        drizzle_integrate_drop_shrink,
        normalized_scale_gradient,
        star_align_standalone,
    )

    sa_out, sa_info = star_align_standalone(shifted, neb_ref, distortion_correction=False)
    sa_err = float(np.mean(np.abs(sa_out[16:-16, 16:-16] - neb_ref[16:-16, 16:-16])))
    yy_n, xx_n = np.mgrid[0:240, 0:320].astype(np.float32)
    cloud_grad = (0.04 * (xx_n / 320.0) + 0.03 * (yy_n / 240.0))[..., np.newaxis]
    nsg_tgt = np.clip(neb_ref * 0.68 + cloud_grad, 0.0, 1.0).astype(np.float32)
    nsg_out, nsg_info = normalized_scale_gradient(nsg_tgt, neb_ref, grid_n=3)
    nsg_mae = float(np.mean(np.abs(nsg_out[12:-12, 12:-12] - neb_ref[12:-12, 12:-12])))
    scale_expected = 1.0 / 0.68
    checks.append(
        _check_entry(
            "star_alignment_standalone_and_nsg",
            "独立 StarAlignment 与 NSG 恒星测光梯度对齐",
            sa_info["matched_stars"] >= 6
            and sa_err < 0.015
            and abs(float(nsg_info["scales"][0]) - scale_expected) < 0.08
            and nsg_mae < 0.015,
            f"SA误差={sa_err:.5f}, NSG增益={nsg_info['scales'][0]:.3f} (真值{scale_expected:.3f}), 残差={nsg_mae:.4f}",
            "SA误差 < 0.015, NSG透射定标偏差 < 0.08 且残差 < 0.015",
            "检验跨通道星点独立对齐及 0.68× 薄云透射衰减 + 斜坡光害帧的孔径测光还原度",
            t0,
        )
    )

    # 24. True Drop-Shrink Sub-Pixel Drizzle Super-Resolution
    t0 = time.perf_counter()
    dh, dw = 64, 64
    dy_g, dx_g = np.mgrid[0:dh, 0:dw].astype(np.float64)
    dither_shifts = [(0.0, 0.0), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5), (-0.25, 0.25), (0.25, -0.25)]
    d_frames = []
    for sx_d, sy_d in dither_shifts:
        cx_s = 32.0 - sx_d
        cy_s = 32.0 - sy_d
        star_f = (0.03 + 0.80 * np.exp(-((dx_g - cx_s) ** 2 + (dy_g - cy_s) ** 2) / (2.0 * 0.95 * 0.95))).astype(np.float32)
        d_frames.append(star_f)
    driz_img, driz_info = drizzle_integrate_drop_shrink(d_frames, shifts=dither_shifts, scale=2, drop_size=0.65)
    bilin_up = cv2.resize(d_frames[0], (dw * 2, dh * 2), interpolation=cv2.INTER_LINEAR)

    def _half_width_px(im2d: np.ndarray) -> float:
        pk = float(np.max(im2d))
        bg = float(np.median(im2d))
        half = bg + 0.5 * (pk - bg)
        return float(np.sqrt(float(np.sum(im2d >= half)) * 4.0 / np.pi))

    fwhm_driz = _half_width_px(driz_img)
    fwhm_bilin = _half_width_px(bilin_up)
    checks.append(
        _check_entry(
            "true_drop_shrink_drizzle",
            "水滴收缩 Sub-Pixel Drizzle 超采样",
            driz_img.shape == (dh * 2, dw * 2)
            and driz_info["coverage_pct"] > 95.0
            and fwhm_driz <= fwhm_bilin + 0.05,
            f"覆盖率={driz_info['coverage_pct']:.1f}%, FWHM {fwhm_bilin:.2f}→{fwhm_driz:.2f}px (2x网格)",
            "覆盖率 > 95% 且水滴收缩峰锐度优于/不劣于线性插值",
            "6 帧亚像素抖动对尖锐星点执行 drop=0.65 2× Drizzle 投影累加验证",
            t0,
        )
    )

    # 25. CIE Lab / HSV Roundtrip & Basic PixInsight Operators
    t0 = time.perf_counter()
    from backend.engine.color import combine_color_space, extract_channels
    from backend.engine.geometry import binarize_image, convolution_blur, invert_image, rescale_image

    lab_ch = extract_channels(neb_ref, mode="LAB")
    lab_rec = combine_color_space(lab_ch["CIE_L"], lab_ch["CIE_a"], lab_ch["CIE_b"], space="LAB")
    lab_err = float(np.mean(np.abs(lab_rec - neb_ref)))
    hsv_ch = extract_channels(neb_ref, mode="HSV")
    hsv_rec = combine_color_space(hsv_ch["HSV_H"], hsv_ch["HSV_S"], hsv_ch["HSV_V"], space="HSV")
    hsv_err = float(np.mean(np.abs(hsv_rec - neb_ref)))
    inv_err = float(np.max(np.abs(invert_image(invert_image(neb_ref)) - neb_ref)))
    resc = rescale_image(np.clip(neb_ref * 0.5 + 0.1, 0.0, 1.0))
    conv_out = convolution_blur(neb_ref, sigma_x=2.0, sigma_y=2.0)
    bin_out = binarize_image(neb_ref, threshold=0.2)
    checks.append(
        _check_entry(
            "cie_lab_roundtrip_and_basic_ops",
            "CIE Lab/HSV 空间往返与基础算子群",
            lab_err < 0.006
            and hsv_err < 0.005
            and inv_err < 1e-6
            and abs(float(np.min(resc))) < 1e-4
            and abs(float(np.max(resc)) - 1.0) < 1e-4
            and float(np.std(conv_out)) < float(np.std(neb_ref))
            and set(np.unique(bin_out).tolist()).issubset({0.0, 1.0}),
            f"Lab误差={lab_err:.4f}, HSV误差={hsv_err:.4f}, Invert误差={inv_err:.1e}",
            "Lab < 0.006, HSV < 0.005, Invert/Rescale/Convolution/Binarize 精确无误",
            "验证 CIE L*a*b* 与 HSV 拆分重组以及 Invert/Rescale/Convolution/Binarize 基础功能",
            t0,
        )
    )

    # 26. ColorSync ICC Profile Export & FITS Header Keyword Roundtrip
    t0 = time.perf_counter()
    import io
    from PIL import Image as PILImage, ImageCms
    from backend.engine.io_handler import export_image_bytes, get_icc_profile_bytes, load_image_bytes

    try:
        get_icc_profile_bytes("display_p3")
        profile, expected_profile_name = "display_p3", "Display P3"
    except ValueError:
        profile, expected_profile_name = "srgb", "sRGB"
    png, _, _ = export_image_bytes(neb_ref[:64, :64], {"OBJECT": "M42", "FILTER": "Ha"}, fmt="png", icc_profile=profile)
    pil_im = PILImage.open(io.BytesIO(png))
    icc = pil_im.info.get("icc_profile")
    icc_name = ImageCms.getProfileDescription(ImageCms.getOpenProfile(io.BytesIO(icc))).strip() if icc else ""
    fits_b, _, _ = export_image_bytes(neb_ref[:64, :64], {"OBJECT": "M42_P3", "FILTER": "OIII"}, fmt="fits")
    _, fits_hdr = load_image_bytes("hdr_rt.fits", fits_b)
    checks.append(
        _check_entry(
            "icc_profile_and_fits_header_edit",
            "ColorSync ICC 广色域嵌入与 FITS 头读写",
            icc_name.startswith(expected_profile_name) and fits_hdr.get("FILTER") == "OIII" and fits_hdr.get("OBJECT") == "M42_P3",
            f"ICC={icc_name}, FILTER={fits_hdr.get('FILTER')}",
            f"ICC 为 {expected_profile_name} 且 FITS 关键字回环严格一致",
            "PNG 嵌入 ICC 配置验证 + FITS 自定义关键字导出回读校验",
            t0,
        )
    )

    # 27. Offline SQLite Spatial Catalog & Custom CSV Import
    t0 = time.perf_counter()
    import tempfile
    from pathlib import Path
    from backend.engine.catalog_db import (
        clear_custom_catalog,
        get_catalog_db_stats,
        import_custom_csv,
        query_dso_cone,
        query_stars_cone,
    )

    with tempfile.TemporaryDirectory() as td_cat:
        db_p = Path(td_cat) / "bench_catalog.sqlite"
        csv_stars = "name,ra_deg,dec_deg,mag,bv\nCustom_Ori_A,83.8200,-5.3900,8.50,0.42\nCustom_Ori_B,83.8500,-5.4100,9.10,0.85\n"
        csv_dso = "id,cn_name,ra_deg,dec_deg,major_arcmin,type\nCUS1,测试反射星云,83.8300,-5.4000,15.0,反射星云\n"
        res_s = import_custom_csv(csv_stars, catalog_name="custom_bench", kind="stars", db_path=db_p)
        res_d = import_custom_csv(csv_dso, catalog_name="custom_bench", kind="dso", db_path=db_p)
        cone_s = query_stars_cone(83.82, -5.39, radius_deg=0.5, db_path=db_p)
        cone_d = query_dso_cone(83.83, -5.40, radius_deg=0.5, catalogs=["custom_bench"], db_path=db_p)
        st_b = get_catalog_db_stats(db_p)
        clear_custom_catalog("custom_bench", db_path=db_p)
        st_after = get_catalog_db_stats(db_p)
        cat_ok = (
            res_s["imported"] == 2
            and res_d["imported"] == 1
            and any(s["name"] == "Custom_Ori_A" and s["sep_deg"] < 0.001 for s in cone_s)
            and len(cone_d) == 1
            and st_b["total_stars"] > st_after["total_stars"]
        )
    checks.append(
        _check_entry(
            "sqlite_catalog_and_csv_import",
            "离线 SQLite 空间星表索引与 CSV 扩容",
            cat_ok,
            f"SQLite 星数={st_b['total_stars']}, 锥形检索命中={len(cone_s)}星/{len(cone_d)}DSO",
            "自定义 CSV 导入 + B-Tree 空间锥形检索偏差 < 0.001° 且可安全清空",
            "在独立 SQLite 空间索引库验证 Messier/光度星表播种、自定义 CSV 恒星与 DSO 导入及锥形检索",
            t0,
        )
    )

    # 28. Apple Silicon Numba Parallel Kernels Parity
    t0 = time.perf_counter()
    from scipy.ndimage import convolve1d
    from scipy.stats import t as student_t
    from skimage.restoration import denoise_tv_chambolle
    from backend.engine.accel import (
        atrous_b3_smooth_fast,
        esd_clip_fast,
        linear_fit_clip_fast,
        tv_chambolle_numba_fast,
    )

    rng_nb = np.random.default_rng(707)
    plane_b = rng_nb.uniform(0.05, 0.85, (96, 128)).astype(np.float32)
    b3 = np.array([1.0 / 16.0, 1.0 / 4.0, 3.0 / 8.0, 1.0 / 4.0, 1.0 / 16.0], dtype=np.float32)
    nb_sm = atrous_b3_smooth_fast(plane_b, 1)
    k1 = np.zeros(9, dtype=np.float32)
    k1[::2] = b3
    ref_sm = convolve1d(convolve1d(plane_b, k1, axis=1, mode="reflect"), k1, axis=0, mode="reflect")
    b3_err = float(np.max(np.abs(nb_sm - ref_sm))) if nb_sm is not None else 1.0

    st_frames = rng_nb.normal(0.25, 0.015, (6, 48, 64)).astype(np.float32)
    st_frames[2, 10:30, 10:30] = 0.88  # inject outlier block
    st_frames = np.clip(st_frames, 0.0, 1.0)
    wts = np.full(6, 1.0 / 6.0, dtype=np.float64)
    lams = np.array(
        [((6 - k - 1.0) * float(student_t.ppf(1.0 - 0.05 / (2.0 * (6 - k)), max(1, 6 - k - 2))))
         / np.sqrt((6 - k - 2.0 + float(student_t.ppf(1.0 - 0.05 / (2.0 * (6 - k)), max(1, 6 - k - 2))) ** 2) * (6 - k))
         for k in range(2)],
        dtype=np.float64,
    )
    esd_nb = esd_clip_fast(st_frames, wts, 2, lams)
    lf_nb = linear_fit_clip_fast(st_frames, wts, 2.8, 2.8)
    esd_err = float(np.max(np.abs(esd_nb - 0.25))) if esd_nb is not None else 1.0
    lf_err = float(np.max(np.abs(lf_nb - 0.25))) if lf_nb is not None else 1.0

    tv_nb = tv_chambolle_numba_fast(plane_b, weight=0.04, max_iter=35)
    tv_ref = denoise_tv_chambolle(plane_b, weight=0.04, max_num_iter=35).astype(np.float32)
    tv_mae = float(np.mean(np.abs(tv_nb - tv_ref))) if tv_nb is not None else 1.0
    checks.append(
        _check_entry(
            "numba_parallel_kernels_parity",
            "Apple Silicon Numba 并行加速核数值一致性",
            b3_err < 1e-5 and esd_err < 0.08 and lf_err < 0.08 and tv_mae < 8e-3,
            f"B3误差={b3_err:.1e}, ESD误差={esd_err:.3f}, LF误差={lf_err:.3f}, TV差异={tv_mae:.4f}",
            "B3 < 1e-5, ESD/LinearFit 剔除后误差 < 0.08 且 TV MAE < 8e-3",
            "定量校验 @njit(parallel=True) 加速的 a trous B3、ESD、LinearFit 与 Chambolle TV 数值精度",
            t0,
        )
    )

    # 29. Invertible MTF Pre-Stretch + AI ONNX Tiled Pipeline Roundtrip
    t0 = time.perf_counter()
    from backend.engine.ai_onnx import run_onnx_tiled as _run_onnx_tiled_v7

    lin_sub = np.clip(neb_ref[:96, :128] * 0.35, 0.0, 1.0).astype(np.float32)
    rt_out, rt_meta = _run_onnx_tiled_v7(
        lin_sub,
        onnx_bytes,
        tile_size=64,
        overlap=16,
        prefer_coreml=True,
        pre_stretch=True,
        target_bg=0.22,
    )
    rt_err = float(np.max(np.abs(rt_out - lin_sub)))
    checks.append(
        _check_entry(
            "ai_invertible_mtf_prestretch_pipeline",
            "AI 模型可逆 MTF 预拉伸线性无损管线",
            bool(rt_meta.get("pre_stretch")) and rt_err < 1e-4,
            f"最大线性往返误差={rt_err:.2e}, MTF中灰={rt_meta.get('pre_stretch_midtones', [0])[0]:.4f}",
            "pre_stretch=True 且线性空间 MTF→ONNX→InvMTF 误差 < 1e-4",
            "对弱线性数据先 Auto-MTF 拉伸再分块 ONNX 推理并解析逆变换还原，检验通量严格守恒",
            t0,
        )
    )

    # 30. macOS AstroLab.app Bundle, Formula Evaluator, Blink Timelapse GIF & Nameplate Export
    t0 = time.perf_counter()
    from backend.engine.astrometry import render_annotated_png as _render_ann_v7
    from backend.engine.diagnostics import render_timelapse_gif
    from backend.engine.macos_native import build_macos_app
    from backend.engine.preprocess import evaluate_subframe_formula

    with tempfile.TemporaryDirectory() as td_app:
        app_res = build_macos_app(output_dir=td_app, app_name="AstroLabTest")
        plist_ok = Path(app_res["plist_path"]).exists() and "CFBundleIdentifier" in Path(app_res["plist_path"]).read_text(encoding="utf-8")
        exec_ok = Path(app_res["executable_path"]).exists()

    w_eval = evaluate_subframe_formula("10.0 / (FWHM * (1.0 + ECC))", {"median_fwhm": 2.0, "median_eccentricity": 0.25})
    gif_bytes = render_timelapse_gif([neb_ref[:64, :64], np.clip(neb_ref[:64, :64] * 0.9, 0.0, 1.0)], duration_ms=250, max_dim=64)
    np_png = _render_ann_v7(neb_ref[:80, :100], {"OBJECT": "M42 Bench"}, nameplate=True)
    np_im = PILImage.open(io.BytesIO(np_png))
    checks.append(
        _check_entry(
            "macos_app_bundle_timelapse_and_formula",
            "macOS App 打包、公式加权、延时 GIF 与铭牌导出",
            plist_ok
            and exec_ok
            and abs(w_eval - 4.0) < 1e-6
            and gif_bytes.startswith(b"GIF8")
            and np_im.size == (148, 176),
            f".app就绪={plist_ok and exec_ok}, 公式权重={w_eval:.2f}, GIF={len(gif_bytes)}B, 铭牌尺寸={np_im.size}",
            ".app Plist 完整, 公式计算==4.00, 合法 GIF8 序列, 铭牌扩边 148x176",
            "验证 AstroLab.app Plist/启动器生成、安全 AST 权重公式、Blink 延时 GIF 编码与天文馆铭牌出图",
            t0,
        )
    )

    # 31. SelectiveColorCorrection Hue/Tonal Isolation
    t0 = time.perf_counter()
    from backend.engine.color import selective_color_correction, spfc_calibrate

    sc_test = np.full((80, 80, 3), 0.05, dtype=np.float32)
    sc_test[10:34, 10:34] = [0.70, 0.15, 0.12]  # red/Ha
    sc_test[46:70, 46:70] = [0.12, 0.18, 0.72]  # blue/OIII
    sc_out = selective_color_correction(sc_test, target="reds", cyan=0.5, saturation=0.35, protect_background=True)
    sc_bg_err = float(np.max(np.abs(sc_out[2:8, 2:8] - sc_test[2:8, 2:8])))
    sc_blue_err = float(np.max(np.abs(sc_out[48:68, 48:68] - sc_test[48:68, 48:68])))
    sc_red_shift = float(sc_test[20, 20, 0] - sc_out[20, 20, 0])
    checks.append(
        _check_entry(
            "selective_color_correction_isolation",
            "SelectiveColor 分色选区独立调控与隔离度",
            sc_bg_err < 1e-5 and sc_blue_err < 1e-4 and sc_red_shift > 0.08,
            f"红色减青={sc_red_shift:.3f}, 蓝色误伤={sc_blue_err:.1e}, 暗空漂移={sc_bg_err:.1e}",
            "目标红区下降 > 0.08 且非目标蓝区/暗空串扰 < 1e-4",
            "测试 reds 目标 cyan=+0.5 时仅调节红色 Ha 区而完全隔离蓝色 OIII 区与中性暗空背景",
            t0,
        )
    )

    # 32. MultiscaleTGVDenoise Fidelity (Noise Suppression vs Star Core Retention)
    t0 = time.perf_counter()
    from backend.engine.denoise_sharpen import multiscale_tgv_denoise

    rng_ms = np.random.default_rng(808)
    ms_clean = np.full((120, 120, 3), 0.08, dtype=np.float32)
    ym, xm = np.mgrid[0:120, 0:120].astype(np.float32)
    ms_clean += (0.85 * np.exp(-((xm - 60.0) ** 2 + (ym - 60.0) ** 2) / (2.0 * 2.0 * 2.0)))[..., np.newaxis]
    ms_clean = np.clip(ms_clean, 0.0, 1.0).astype(np.float32)
    ms_noisy = np.clip(ms_clean + rng_ms.normal(0.0, 0.04, ms_clean.shape), 0.0, 1.0).astype(np.float32)
    ms_den = multiscale_tgv_denoise(ms_noisy, n_scales=4, strength=0.055, edge_protection=0.75)
    ms_drop = (1.0 - float(np.std(ms_den[:40, :40, 0])) / max(float(np.std(ms_noisy[:40, :40, 0])), 1e-6)) * 100.0
    ms_star_keep = float(ms_den[60, 60, 0]) / max(float(ms_noisy[60, 60, 0]), 1e-6) * 100.0
    checks.append(
        _check_entry(
            "multiscale_tgv_denoise_fidelity",
            "MultiscaleTGV 多尺度保边降噪信噪比与星核保留",
            ms_drop > 65.0 and ms_star_keep > 75.0,
            f"背景噪声降低={ms_drop:.1f}%, 星核峰值保留={ms_star_keep:.1f}%",
            "背景降噪 > 65% 且星核峰值保留 > 75%",
            "在小波 4 尺度分解域运行 Numba Chambolle TV + Sobel 边缘保护遮罩验证降噪保锐能力",
            t0,
        )
    )

    # 33. SPFC Photometric Flux Calibration Linearity
    t0 = time.perf_counter()
    from backend.engine.astrometry import build_tan_wcs_header, parse_wcs
    from backend.engine.catalogs import PHOTOMETRIC_STARS
    from backend.engine.color import _bv_to_blackbody_rgb

    sp_w, sp_h = 320, 240
    sp_hdr = build_tan_wcs_header(sp_w, sp_h, 83.82, -5.39, pixel_scale_arcsec=60.0)
    sp_wcs = parse_wcs(sp_hdr, sp_w, sp_h)
    ys_f, xs_f = np.mgrid[0:sp_h, 0:sp_w].astype(np.float32)
    sp_plate = np.full((sp_h, sp_w, 3), 0.025, dtype=np.float32)
    true_gains_distort = (0.65, 1.00, 1.35)
    sig_psf = 1.35
    psf_norm = 2.0 * np.pi * sig_psf * sig_psf
    for _nm, ra_s, dec_s, mag_s, bv_s, _sp_t in PHOTOMETRIC_STARS:
        if not (4.2 <= mag_s <= 8.8):
            continue
        px_s, py_s = sp_wcs.world_to_pixel_values(ra_s, dec_s)
        fx_s, fy_s = float(px_s), float(py_s)
        if 14 <= fx_s <= sp_w - 14 and 14 <= fy_s <= sp_h - 14:
            f_bol = 10.0 ** (-0.4 * (mag_s - 8.0))
            bb = _bv_to_blackbody_rgb(bv_s)
            g_prof = np.exp(-((xs_f - fx_s) ** 2 + (ys_f - fy_s) ** 2) / (2.0 * sig_psf * sig_psf))
            for ch_i in range(3):
                flux_ch = f_bol * bb[ch_i] * true_gains_distort[ch_i] * 0.45
                amp = min(0.75, flux_ch / psf_norm)
                sp_plate[..., ch_i] += (amp * g_prof).astype(np.float32)
    sp_plate = np.clip(sp_plate, 0.0, 1.0).astype(np.float32)
    spfc_out, spfc_info = spfc_calibrate(sp_plate, header=sp_hdr)
    r_vs_g_recovered = spfc_info["gains"][0] / max(spfc_info["gains"][1], 1e-6)
    b_vs_g_recovered = spfc_info["gains"][2] / max(spfc_info["gains"][1], 1e-6)
    r_expected_g = true_gains_distort[1] / true_gains_distort[0]
    b_expected_g = true_gains_distort[1] / true_gains_distort[2]
    checks.append(
        _check_entry(
            "spfc_flux_calibration_linearity",
            "SPFC 光谱通量定标 R² 与通量比率反演精度",
            spfc_info["calibration_mode"] == "wcs_photometric_flux"
            and min(spfc_info["r2_per_channel"]) > 0.96
            and abs(r_vs_g_recovered - r_expected_g) < 0.12
            and abs(b_vs_g_recovered - b_expected_g) < 0.08,
            f"模式={spfc_info['calibration_mode']}, min_R²={min(spfc_info['r2_per_channel']):.4f}, R/G增益={r_vs_g_recovered:.3f}(真{r_expected_g:.3f})",
            "WCS 星表通量模式, min(R²) > 0.96 且 R/B 相对增益误差 < 0.12",
            "利用全天光度星表真星等与 B-V 色指数渲染带通量畸变的猎户座星场，验证 SPFC 线性回归与 FITS 写入",
            t0,
        )
    )

    # 34. MultiscaleGradientCorrection (MGC) Reference-Based IFN Preservation
    t0 = time.perf_counter()
    from backend.engine.mgc import multiscale_gradient_correction

    ym_g, xm_g = np.mgrid[0:160, 0:200].astype(np.float32)
    ifn_field = (
        0.05
        + 0.15 * np.exp(-((xm_g - 100.0) ** 2 / (2.0 * 55.0 ** 2) + (ym_g - 80.0) ** 2 / (2.0 * 45.0 ** 2)))
        + 0.04 * np.exp(-((xm_g - 85.0) ** 2 + (ym_g - 70.0) ** 2) / (2.0 * 4.5 ** 2))
        + 0.03 * np.exp(-((xm_g - 125.0) ** 2 + (ym_g - 95.0) ** 2) / (2.0 * 5.5 ** 2))
    )
    mgc_ref = np.repeat(ifn_field[..., np.newaxis], 3, axis=2)
    lp_ramp = (0.22 * (xm_g / 200.0) + 0.10 * (ym_g / 160.0))[..., np.newaxis]
    mgc_tgt = np.clip(mgc_ref * 0.85 + lp_ramp, 0.0, 1.0).astype(np.float32)
    mgc_out, _, mgc_info = multiscale_gradient_correction(mgc_tgt, mgc_ref, gradient_scale=0.35, amount=1.0)
    corner_diff_before_m = abs(float(np.mean(mgc_tgt[-20:, -20:])) - float(np.mean(mgc_tgt[:20, :20])))
    corner_diff_after_m = abs(float(np.mean(mgc_out[-20:, -20:])) - float(np.mean(mgc_out[:20, :20])))
    ifn_c_true = (float(np.mean(mgc_ref[60:100, 80:120])) - float(np.mean(mgc_ref[10:25, 10:25]))) * 0.85
    ifn_c_out = float(np.mean(mgc_out[60:100, 80:120])) - float(np.mean(mgc_out[10:25, 10:25]))
    ifn_keep_pct = (ifn_c_out / max(ifn_c_true, 1e-6)) * 100.0
    mgc_drop_pct = (1.0 - corner_diff_after_m / max(corner_diff_before_m, 1e-6)) * 100.0
    checks.append(
        _check_entry(
            "mgc_reference_survey_ifn_preservation",
            "MGC 参考巡天去光害与广域 IFN 暗星云保留",
            mgc_drop_pct > 90.0 and 92.0 <= ifn_keep_pct <= 108.0 and abs(mgc_info["scale_factors"][0] - 0.85) < 0.05,
            f"角梯度降={mgc_drop_pct:.1f}%, IFN保留={ifn_keep_pct:.1f}%, 匹配尺度={mgc_info['scale_factors'][0]:.3f}",
            "角光害梯度降 > 90%, IFN 通量保留 92–108% 且参考尺度=0.85±0.05",
            "在满幅广域微弱 IFN 星云叠加 0.22 斜坡光害，验证 MGC 对齐巡天参考帧消除光害且零误伤真 IFN",
            t0,
        )
    )

    # 35. BXT-Lite Physical Empirical Non-Symmetric PSF Aberration Correction
    t0 = time.perf_counter()
    from backend.engine.bxt_lite import bxt_lite_deconvolution

    rng_bxt = np.random.default_rng(8501)
    by_g, bx_g = np.mgrid[0:128, 0:128].astype(np.float32)
    bxt_img = np.full((128, 128, 3), 0.04, dtype=np.float32)
    theta_rad = np.deg2rad(25.0)
    c_th, s_th = np.cos(theta_rad), np.sin(theta_rad)
    for sx, sy, amp in [
        (24.0, 26.0, 0.72), (62.0, 24.0, 0.68), (102.0, 28.0, 0.70),
        (26.0, 68.0, 0.74), (66.0, 64.0, 0.80), (104.0, 66.0, 0.65),
        (28.0, 104.0, 0.66), (68.0, 102.0, 0.71), (102.0, 100.0, 0.73),
    ]:
        dx_s = bx_g - sx
        dy_s = by_g - sy
        xr = c_th * dx_s + s_th * dy_s
        yr = -s_th * dx_s + c_th * dy_s
        star_p = amp * np.exp(-0.5 * ((xr / 2.6) ** 2 + (yr / 1.1) ** 2))
        bxt_img[..., 0] += star_p * 1.0
        bxt_img[..., 1] += star_p * 0.95
        bxt_img[..., 2] += star_p * 0.88
    # Faint diffuse nebula blob away from stars
    bxt_img[..., 0] += 0.14 * np.exp(-((bx_g - 46.0) ** 2 + (by_g - 84.0) ** 2) / (2.0 * 11.0 ** 2))
    bxt_img = np.clip(bxt_img + rng_bxt.normal(0.0, 0.0015, bxt_img.shape).astype(np.float32), 0.0, 1.0)
    bxt_out, bxt_info = bxt_lite_deconvolution(
        bxt_img, correct_only=False, sharpen_stars=0.45, adjust_halos=0.20, sharpen_nonstellar=0.35, grid_n=3, iterations=12
    )
    ecc_ratio = bxt_info["ecc_after"] / max(bxt_info["ecc_before"], 1e-5)
    fwhm_ratio = bxt_info["fwhm_after"] / max(bxt_info["fwhm_before"], 1e-5)
    checks.append(
        _check_entry(
            "bxt_lite_empirical_aberration_correction",
            "BXT-Lite 物理非对称 PSF 像差复原与减拖影锐化",
            ecc_ratio < 0.90 and fwhm_ratio < 0.85 and float(np.max(bxt_out)) > 0.3,
            f"偏心率 {bxt_info['ecc_before']:.3f}->{bxt_info['ecc_after']:.3f}, FWHM {bxt_info['fwhm_before']:.2f}->{bxt_info['fwhm_after']:.2f}px",
            "偏心率下降 >= 10% 且 FWHM 收缩 >= 15%",
            "构造 25° 导星拖影椭圆星场与弥散星云，验证 BXT-Lite 自动提取局部 2D PSF 将拖影星复原为更圆锐利星点",
            t0,
        )
    )

    # 36. Ha Continuum Subtraction + ImageBlend Analytic Screen Fidelity
    t0 = time.perf_counter()
    from backend.engine.color import blend_images, continuum_subtract_blend

    hy_g, hx_g = np.mgrid[0:64, 0:64].astype(np.float32)
    cs_rgb = np.full((64, 64, 3), 0.04, dtype=np.float32)
    # Broadband stars across RGB
    for cx_s, cy_s in [(14, 16), (48, 18), (18, 48)]:
        sp = 0.55 * np.exp(-((hx_g - cx_s) ** 2 + (hy_g - cy_s) ** 2) / (2.0 * 2.0 ** 2))
        cs_rgb[..., 0] += sp
        cs_rgb[..., 1] += sp * 0.92
        cs_rgb[..., 2] += sp * 0.85
    pure_ha = 0.28 * np.exp(-((hx_g - 34.0) ** 2 / (2.0 * 8.0 ** 2) + (hy_g - 34.0) ** 2 / (2.0 * 4.0 ** 2)))
    ha_frame = np.clip(0.42 * cs_rgb[..., 0] + pure_ha, 0.0, 1.0).astype(np.float32)
    cs_blended, clean_ha, cs_info = continuum_subtract_blend(
        cs_rgb, ha_frame, k_scale=0.0, ha_boost=0.85, hb_ratio=0.15, bg_threshold_sigma=0.8, protect_stars=True
    )
    ha_fil_gain = float(np.mean(cs_blended[30:38, 30:38, 0])) - float(np.mean(cs_rgb[30:38, 30:38, 0]))
    star_red_delta = abs(float(cs_blended[16, 14, 0]) - float(cs_rgb[16, 14, 0]))
    screen_test = blend_images(cs_rgb, cs_rgb * 0.5, mode="screen", opacity=1.0)
    screen_exact = 1.0 - (1.0 - cs_rgb) * (1.0 - cs_rgb * 0.5)
    screen_err = float(np.max(np.abs(screen_test - screen_exact)))
    checks.append(
        _check_entry(
            "continuum_subtraction_and_image_blend",
            "Ha 连续谱回归扣除净注入与 ImageBlend 解析混合",
            abs(cs_info["k_used"] - 0.42) < 0.14 and ha_fil_gain > 0.10 and star_red_delta < 0.04 and screen_err < 1e-4,
            f"k={cs_info['k_used']:.3f}(真0.420), Ha纤维增亮=+{ha_fil_gain:.3f}, 星核漂移={star_red_delta:.4f}, Screen误差={screen_err:.1e}",
            "|k - 0.42| < 0.14, 发射线增强 > 0.10, 星点漂移 < 0.04, Screen误差 < 1e-4",
            "构造含 0.42×R 连续谱星点的窄带 Ha 帧与 Screen 混合基准，验证纯发射线剥离、星点零泛红与解析精度",
            t0,
        )
    )

    # 37. AutoCrop Maximal Inscribed Valid Rectangle
    t0 = time.perf_counter()
    from backend.engine.geometry import auto_crop_valid_rect

    rag = np.full((80, 100, 3), 0.18, dtype=np.float32)
    rag[:7, :, :] = 0.0
    rag[-9:, :, :] = 0.0
    rag[:, :11, :] = 0.0
    rag[:, -8:, :] = 0.0
    # Corner diagonal wedge zero
    rag[:12, :15, :] = 0.0
    cropped_img, crop_info = auto_crop_valid_rect(rag, threshold=1e-4, margin_px=1)
    expected_inner_area = (80 - 16) * (100 - 19)
    crop_area = cropped_img.shape[0] * cropped_img.shape[1]
    area_keep_pct = 100.0 * crop_area / max(1, expected_inner_area)
    checks.append(
        _check_entry(
            "auto_crop_maximal_valid_rect",
            "AutoCrop 叠片黑边最大内接有效矩形裁剪",
            crop_info["crop_shape"] != crop_info["orig_shape"] and float(np.min(cropped_img)) > 0.10 and area_keep_pct >= 88.0,
            f"{crop_info['orig_shape']} -> {crop_info['crop_shape']}, 最低有效值={float(np.min(cropped_img)):.2f}, 有效保留={area_keep_pct:.1f}%",
            "零黑边残留(min > 0.10) 且有效区保留率 >= 88%",
            "构造带不规则四边黑边与缺角楔形暗区的叠片画幅，验证 O(HW) 单调栈最大内接矩形全自动干净裁切",
            t0,
        )
    )

    # 38. Single-Star Moffat PSF Probe & Open-Source AI Model Hub Registry
    t0 = time.perf_counter()
    from backend.engine.ai_onnx import OPEN_SOURCE_MODEL_HUB
    from backend.engine.diagnostics import probe_single_star_psf

    py_g, px_g = np.mgrid[0:64, 0:64].astype(np.float32)
    probe_star = (0.03 + 0.78 * np.exp(-0.5 * (((px_g - 32.3) / 1.9) ** 2 + ((py_g - 30.7) / 1.5) ** 2))).astype(np.float32)
    probe_res = probe_single_star_psf(probe_star, 32.0, 31.0, box_radius=15)
    centroid_err = float(np.hypot(probe_res["x"] - 32.3, probe_res["y"] - 30.7))
    checks.append(
        _check_entry(
            "single_star_psf_probe_and_ai_hub",
            "交互式单星 Moffat PSF 测光探针与开源 AI 模型仓",
            centroid_err < 0.6 and 2.5 <= probe_res["fwhm"] <= 6.0 and len(probe_res["radial_profile"]) >= 15 and len(OPEN_SOURCE_MODEL_HUB) >= 2,
            f"质心误差={centroid_err:.2f}px, FWHM={probe_res['fwhm']}px, 偏心率={probe_res['eccentricity']}, AI仓={len(OPEN_SOURCE_MODEL_HUB)}模型",
            "质心误差 < 0.6px, FWHM 2.5–6.0px, 径向剖面 >= 15点, Hub >= 2 模型",
            "点击真值椭圆单星坐标，验证局域 Moffat 2D PSF 拟合法质心/FWHM/径向亮度剖面反演精度与开源 Hub 注册表",
            t0,
        )
    )

    from backend.engine.v115_benchmarks import run_v105_to_v115_benchmarks
    from backend.engine.v95_benchmarks import run_v95_benchmark_checks

    checks.extend(run_v95_benchmark_checks())
    checks.extend(run_v105_to_v115_benchmarks())

    passed = sum(1 for c in checks if c["passed"])
    total = len(checks)
    return {
        "overall_pass": passed == total,
        "passed": passed,
        "total": total,
        "score_pct": round(100.0 * passed / total, 1),
        "total_ms": round((time.perf_counter() - t_all) * 1000.0, 1),
        "checks": checks,
    }
