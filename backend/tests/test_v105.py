"""Tests for AstroLab v10.5 mainline non-AI upgrades:
1. BXT-Lite continuous radial PSF interpolation & L0/Huber sparsity prior
2. 2D FFT frequency-domain periodic notch filter (fft_notch_filter) + API
"""

from __future__ import annotations

import numpy as np
from fastapi.testclient import TestClient

from backend.engine.bxt_lite import bxt_lite_deconvolution
from backend.engine.fft_filter import fft_notch_filter, render_fft_spectrum_png
from backend.main import app


def test_bxt_lite_continuous_radial_corner_aberration_and_no_ringing():
    rng = np.random.default_rng(105)
    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.full((h, w, 3), 0.04, dtype=np.float32)

    # Center round star + 3 corner radially-elongated coma stars (leaving 1 corner sparse to test radial interpolation)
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
    # Verify no severe negative dark ringing below background median around bright stars
    assert float(np.min(out)) >= 0.025


def test_fft_notch_filter_suppresses_periodic_stripes_cleanly():
    h, w = 160, 160
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Smooth nebula + bright star (non-periodic structure)
    clean = (
        0.08
        + 0.28 * np.exp(-(((xx - 80.0) / 28.0) ** 2 + ((yy - 80.0) / 22.0) ** 2))
        + 0.55 * np.exp(-(((xx - 50.0) / 2.5) ** 2 + ((yy - 60.0) / 2.5) ** 2))
    ).astype(np.float32)
    clean_rgb = np.repeat(clean[..., None], 3, axis=2)

    # Inject strong diagonal periodic sine-wave interference (SNR ~ -6dB relative to nebula)
    stripe = 0.09 * np.sin(2.0 * np.pi * (0.15 * xx + 0.10 * yy))
    corrupted = np.clip(clean_rgb + stripe[..., None], 0.0, 1.0).astype(np.float32)

    cleaned, info = fft_notch_filter(
        corrupted,
        auto_detect=True,
        threshold_sigma=5.0,
        notch_radius=4.5,
        dc_protect_radius=10,
        strength=1.0,
    )
    assert cleaned.shape == corrupted.shape
    assert info["peaks_suppressed"] >= 1
    assert info["periodic_energy_reduction_pct"] >= 95.0

    # Non-stripe structure correlation & RMSE should be tightly preserved
    corr = float(np.corrcoef(cleaned[..., 1].ravel(), clean_rgb[..., 1].ravel())[0, 1])
    assert corr >= 0.985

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
