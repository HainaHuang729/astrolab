"""Tests for AstroLab v10.5 complete roadmap acceptance criteria:
1. BXT-Lite continuous radial/polar-Zernike PSF interpolation & L0/Huber sparsity prior:
   - Severe corner coma (`eccentricity > 0.45`) restored to `< 0.20`
   - Block/quadrant seam background std jump `< 1.5%`
   - Dense starfield bright star `2-5px` annulus zero negative dark ringing
2. 2D FFT frequency-domain periodic notch filter (`fft_notch_filter` + interactive coordinates + API):
   - SNR `-6 dB` periodic stripe attenuated `>= 95%`, non-stripe structure `SSIM >= 0.985`
3. Open-Source ONNX Ecosystem (`CosmicClarity` + Two-Stage Residual Starless + External AI Hot-Plug):
   - CoreML & CPU EP tiled inference seam brightness delta `< 1e-4`
   - External `.astrolab_ai.json` weight manifest hot-plugs & runs end-to-end
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from backend.engine.ai_onnx import (
    AI_MODEL_PROFILES,
    OPEN_SOURCE_MODEL_HUB,
    build_minimal_onnx_test_model,
    discover_external_ai_manifests,
    run_ai_task,
    run_onnx_tiled,
)
from backend.engine.bxt_lite import bxt_lite_deconvolution
from backend.engine.bxt_radial import bxt_radial_continuous_deconvolution
from backend.engine.fft_filter import fft_notch_filter, render_fft_spectrum_png
from backend.main import app


def _compute_ssim(img_a: np.ndarray, img_b: np.ndarray) -> float:
    a = img_a[..., 1].astype(np.float64) if img_a.ndim == 3 else img_a.astype(np.float64)
    b = img_b[..., 1].astype(np.float64) if img_b.ndim == 3 else img_b.astype(np.float64)
    c1, c2 = 0.0001, 0.0009
    mu_a = cv2.GaussianBlur(a, (11, 11), 1.5)
    mu_b = cv2.GaussianBlur(b, (11, 11), 1.5)
    sig_a2 = cv2.GaussianBlur(a * a, (11, 11), 1.5) - mu_a * mu_a
    sig_b2 = cv2.GaussianBlur(b * b, (11, 11), 1.5) - mu_b * mu_b
    sig_ab = cv2.GaussianBlur(a * b, (11, 11), 1.5) - mu_a * mu_b
    ssim_map = ((2.0 * mu_a * mu_b + c1) * (2.0 * sig_ab + c2)) / (
        (mu_a * mu_a + mu_b * mu_b + c1) * (sig_a2 + sig_b2 + c2)
    )
    return float(np.mean(ssim_map))


def test_bxt_lite_continuous_radial_corner_aberration_and_no_ringing():
    rng = np.random.default_rng(105)
    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.full((h, w, 3), 0.04, dtype=np.float32)

    stars = [
        (64.0, 64.0, 1.2, 1.2, 0.0),
        (20.0, 20.0, 2.8, 1.1, 45.0),
        (108.0, 20.0, 2.8, 1.1, -45.0),
        (108.0, 108.0, 2.8, 1.1, 45.0),
    ]
    for cx, cy, sx, sy, deg in stars:
        th = np.deg2rad(deg)
        ct, st = np.cos(th), np.sin(th)
        xr = ct * (xx - cx) + st * (yy - cy)
        yr = -st * (xx - cx) + ct * (yy - cy)
        img += (0.72 * np.exp(-0.5 * ((xr / sx) ** 2 + (yr / sy) ** 2)))[..., None]

    img = np.clip(img + rng.normal(0.0, 0.0015, img.shape).astype(np.float32), 0.0, 1.0)
    out, info = bxt_lite_deconvolution(
        img,
        correct_only=False,
        sharpen_stars=0.45,
        sharpen_nonstellar=0.25,
        grid_n=3,
        iterations=12,
    )
    assert out.shape == img.shape
    assert info["ecc_after"] < info["ecc_before"] * 0.90
    assert info["fwhm_after"] < info["fwhm_before"] * 0.78
    assert float(np.min(out)) >= 0.025


def test_bxt_radial_zernike_strict_corner_ecc_lt_020_seam_and_zero_dark_ring():
    """Strict v10.5 gate: corner coma > 0.45 -> < 0.20, seam std jump < 1.5%, 2-5px annulus zero dark ring."""
    rng = np.random.default_rng(105)
    h, w = 192, 192
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx0, cy0 = w * 0.5, h * 0.5
    r_max = math.hypot(cx0, cy0)
    sky_bg = 0.08
    img = np.full((h, w, 3), sky_bg, dtype=np.float32)

    star_coords = [
        (96.0, 96.0, 0.78),
        (68.0, 96.0, 0.65),
        (124.0, 96.0, 0.65),
        (96.0, 68.0, 0.65),
        (96.0, 124.0, 0.65),
        (26.0, 26.0, 0.72),
        (166.0, 26.0, 0.72),
        (26.0, 166.0, 0.72),
        (166.0, 166.0, 0.72),
        (44.0, 28.0, 0.68),
        (148.0, 28.0, 0.68),
        (28.0, 148.0, 0.68),
        (164.0, 148.0, 0.68),
    ]
    for _ in range(30):
        star_coords.append((float(rng.uniform(56, 136)), float(rng.uniform(56, 136)), float(rng.uniform(0.12, 0.28))))

    for sx, sy, amp in star_coords:
        dx0, dy0 = sx - cx0, sy - cy0
        r_rel = math.hypot(dx0, dy0) / r_max
        th = math.atan2(dy0, dx0)
        ct, st = math.cos(th), math.sin(th)
        xr = ct * (xx - sx) + st * (yy - sy)
        yr = -st * (xx - sx) + ct * (yy - sy)
        sig_rad = 1.25 + 1.65 * (r_rel * r_rel)
        prof = amp * np.exp(-0.5 * ((xr / sig_rad) ** 2 + (yr / 1.20) ** 2))
        img[..., 0] += prof
        img[..., 1] += prof * 0.96
        img[..., 2] += prof * 0.90

    img = np.clip(img + rng.normal(0.0, 0.0018, img.shape).astype(np.float32), 0.0, 1.0)
    out, meta = bxt_radial_continuous_deconvolution(
        img,
        correct_only=False,
        sharpen_stars=0.50,
        l0_sparsity=0.012,
        radial_nodes=4,
        iterations=12,
    )
    assert meta["corner_ecc_before"] > 0.45, meta
    assert meta["corner_ecc_after"] < 0.20, f"Expected corner ecc < 0.20, got {meta}"

    mask_bg = (img[63, 40:152, 1] < 0.11) & (img[64, 40:152, 1] < 0.11)
    std_jump_pct = abs(float(np.std(out[63, 40:152, 1][mask_bg])) - float(np.std(out[64, 40:152, 1][mask_bg]))) * 100.0
    assert std_jump_pct < 1.5, f"Seam std jump {std_jump_pct:.3f}% >= 1.5%"

    r_center = np.hypot(xx - 96.0, yy - 96.0)
    annulus_min = float(np.min(out[..., 1][(r_center >= 2.0) & (r_center <= 5.0)]))
    assert annulus_min >= sky_bg - 0.003, f"Dark ringing detected: {annulus_min:.4f} < {sky_bg}"


def test_fft_notch_filter_suppresses_periodic_stripes_cleanly():
    h, w = 160, 160
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    clean = (
        0.22
        + 0.20 * np.exp(-(((xx - 80.0) / 28.0) ** 2 + ((yy - 80.0) / 22.0) ** 2))
        + 0.35 * np.exp(-(((xx - 50.0) / 2.5) ** 2 + ((yy - 60.0) / 2.5) ** 2))
    ).astype(np.float32)
    clean_rgb = np.repeat(clean[..., None], 3, axis=2)

    # Inject SNR = -6 dB periodic sine stripe (exact integer cycles kx=24, ky=16)
    sig_rms = float(np.std(clean))
    stripe_amp = min(0.20, sig_rms * (10.0 ** (6.0 / 20.0)) * math.sqrt(2.0))
    stripe = stripe_amp * np.sin(2.0 * math.pi * (24.0 * xx / float(w) + 16.0 * yy / float(h)))
    corrupted = np.clip(clean_rgb + stripe[..., None], 0.0, 1.0).astype(np.float32)

    cleaned, info = fft_notch_filter(
        corrupted,
        auto_detect=True,
        threshold_sigma=5.0,
        notch_radius=3.5,
        dc_protect_radius=10,
        strength=1.0,
    )
    assert cleaned.shape == corrupted.shape
    assert info["peaks_suppressed"] >= 1
    assert info["periodic_energy_reduction_pct"] >= 95.0

    ssim_val = _compute_ssim(clean_rgb, cleaned)
    assert ssim_val >= 0.985, f"Expected SSIM >= 0.985, got {ssim_val:.4f}"

    png = render_fft_spectrum_png(corrupted)
    assert png.startswith(b"\x89PNG")


def test_fft_notch_api_integration():
    client = TestClient(app)
    cat = client.get("/api/processes/catalog").json()
    ids = {p["id"] for p in cat["processes"]}
    assert "fft_notch" in ids

    demo = client.post("/api/documents/demo").json()
    doc_id = demo["document"]["id"]
    res = client.post(
        "/api/processes/run",
        json={"doc_id": doc_id, "op": "fft_notch", "params": {"auto_detect": True, "threshold_sigma": 5.5}},
    )
    assert res.status_code == 200
    assert "peaks_suppressed" in res.json()["meta"]


def test_v105_cosmic_clarity_two_stage_starless_and_external_ai_manifest(tmp_path: Path):
    """Verify CosmicClarity profiles, two-stage starless, <1e-4 tile seam parity & external .astrolab_ai.json hot-plug."""
    for prof_id in ("cosmic_clarity_denoise", "cosmic_clarity_sharpen", "cosmic_clarity_starless", "two_stage_starless"):
        assert prof_id in AI_MODEL_PROFILES, f"Missing profile {prof_id}"
    assert any("cosmic_clarity" in item["id"] for item in OPEN_SOURCE_MODEL_HUB)

    onnx_bytes = build_minimal_onnx_test_model(channels=3)
    rng = np.random.default_rng(1052)
    test_img = np.clip(0.15 + 0.45 * rng.random((160, 192, 3), dtype=np.float32), 0.0, 1.0)

    for use_coreml in (True, False):
        out_tiled, meta = run_onnx_tiled(
            test_img,
            onnx_bytes,
            tile_size=64,
            overlap=16,
            prefer_coreml=use_coreml,
            pre_stretch=True,
        )
        seam_err = float(np.max(np.abs(out_tiled - test_img)))
        assert meta["tiles_run"] >= 6
        assert seam_err < 1e-4, f"Tile seam error {seam_err:.2e} >= 1e-4 (prefer_coreml={use_coreml})"

    yy, xx = np.mgrid[0:96, 0:96].astype(np.float32)
    neb = np.full((96, 96, 3), 0.12, dtype=np.float32)
    neb += (0.55 * np.exp(-((xx - 48.0) ** 2 + (yy - 48.0) ** 2) / (2.0 * 1.1**2)))[..., None]
    neb[22, 22, :] = 0.65
    out_2s, meta_2s = run_ai_task(neb, profile="two_stage_starless", tile_size=64, overlap=16)
    assert meta_2s["two_stage_residual"] is True
    assert float(out_2s[22, 22, 0]) < 0.20

    ext_onnx_path = tmp_path / "custom_ext_denoise.onnx"
    ext_onnx_path.write_bytes(onnx_bytes)
    manifest_data = {
        "id": "ext_astro_pro_v1",
        "name": "External Custom Astro Denoise v1",
        "onnx_file": "custom_ext_denoise.onnx",
        "task": "denoise",
        "tile_size": 64,
        "overlap": 16,
        "pre_stretch": True,
        "residual_mode": "direct",
        "version": "1.2.0",
    }
    (tmp_path / "ext_astro_pro_v1.astrolab_ai.json").write_text(json.dumps(manifest_data), encoding="utf-8")

    discovered = discover_external_ai_manifests(tmp_path)
    assert any(m["id"] == "ext_astro_pro_v1" for m in discovered)
    ext_out, ext_meta = run_ai_task(test_img[:96, :96], profile="ext_astro_pro_v1", tile_size=64, overlap=16)
    assert ext_meta["engine"] == "onnxruntime"
    assert float(np.max(np.abs(ext_out - test_img[:96, :96]))) < 1e-4
