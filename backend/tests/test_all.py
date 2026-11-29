"""Comprehensive unit and API integration tests for AstroLab."""

from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.engine.background import abe, auto_background_samples, dbe
from backend.engine.color import (
    background_neutralization,
    color_calibration,
    combine_channels,
    extract_channels,
    scnr,
)
from backend.engine.denoise_sharpen import mlt_denoise, rl_deconvolution, star_reduction
from backend.engine.io_handler import (
    export_image_bytes,
    generate_synthetic_nebula,
    generate_synthetic_stack_dataset,
    load_image_bytes,
)
from backend.engine.mask import create_luminance_mask, create_range_mask, create_star_mask
from backend.engine.pixelmath import evaluate_pixelmath
from backend.engine.preprocess import (
    align_frame,
    debayer,
    detect_stars,
    integrate_frames,
    run_wbpp_pipeline,
)
from backend.engine.stf import apply_stf_params, compute_auto_stf, mtf
from backend.engine.stretch import (
    arcsinh_stretch,
    curves_transform,
    ghs_stretch,
    hdrmt,
    histogram_transform,
    local_histogram_equalization,
)
from backend.main import app
from backend.state import workspace


def test_io_roundtrips():
    img, hdr = generate_synthetic_nebula(160, 120, seed=1)
    for fmt, fname in [
        ("fits", "test.fits"),
        ("xisf", "test.xisf"),
        ("tiff32", "test.tiff"),
        ("tiff16", "test16.tiff"),
        ("png", "test.png"),
    ]:
        raw, _, _ = export_image_bytes(img, hdr, fmt)
        loaded, _ = load_image_bytes(fname, raw)
        assert loaded.shape == img.shape
        assert loaded.dtype == np.float32
        tol = 1e-4 if fmt in ("fits", "xisf", "tiff32") else 0.01
        assert np.max(np.abs(loaded - img)) < tol


def test_mtf_and_auto_stf():
    x = np.linspace(0.0, 1.0, 256, dtype=np.float32)
    # Involution identity: MTF(1 - m, MTF(m, x)) == x
    for m in (0.15, 0.35, 0.72):
        y = mtf(1.0 - m, mtf(m, x))
        assert np.allclose(y, x, atol=1e-4)

    neb, _ = generate_synthetic_nebula(240, 180, seed=2)
    params = compute_auto_stf(neb, linked=True, target_bg=0.25)
    stretched = apply_stf_params(neb, params)
    med_after = float(np.median(stretched))
    assert 0.18 <= med_after <= 0.35


def test_abe_and_dbe_reduce_gradient():
    yy, xx = np.mgrid[0:180, 0:240].astype(np.float32)
    grad = 0.04 + 0.18 * (xx / 240.0) + 0.12 * (yy / 180.0)
    rng = np.random.default_rng(10)
    img = np.stack([grad, grad * 1.1, grad * 0.9], axis=-1) + rng.normal(0, 0.002, (180, 240, 3))
    img = np.clip(img, 0, 1).astype(np.float32)

    orig_ch0_std = float(np.std(img[..., 0]))
    corr_abe, _ = abe(img, degree=2)
    assert float(np.std(corr_abe[..., 0])) < orig_ch0_std * 0.1

    samples = auto_background_samples(img, grid_x=6, grid_y=5)
    corr_dbe, _ = dbe(img, samples, method="tps")
    assert float(np.std(corr_dbe[..., 0])) < orig_ch0_std * 0.1


def test_color_tools_and_channels():
    neb, _ = generate_synthetic_nebula(200, 150, seed=3)
    bn = background_neutralization(neb)
    meds = [float(np.median(bn[..., c])) for c in range(3)]
    assert max(meds) - min(meds) < 0.01

    cc = color_calibration(neb)
    assert cc.shape == neb.shape

    # SCNR should decrease excess green
    green_heavy = neb.copy()
    green_heavy[..., 1] = np.clip(green_heavy[..., 1] + 0.25, 0, 1)
    cleaned = scnr(green_heavy, channel="G", amount=1.0)
    assert float(np.mean(cleaned[..., 1])) < float(np.mean(green_heavy[..., 1]))

    ch = extract_channels(neb, "RGB")
    assert set(ch.keys()) == {"R", "G", "B"}
    lum = extract_channels(neb, "L")["L"]
    recomb = combine_channels(ch["R"], ch["G"], ch["B"], lum, l_weight=0.5)
    assert recomb.shape == neb.shape


def test_stretches():
    neb, _ = generate_synthetic_nebula(160, 120, seed=4)
    ht = histogram_transform(neb, shadows=0.01, midtones=0.15, highlights=1.0)
    assert float(np.median(ht)) > float(np.median(neb))

    crv = curves_transform(ht, [[0, 0], [0.25, 0.45], [1, 1]], channel="RGB")
    assert float(np.mean(crv)) > float(np.mean(ht))

    as_out = arcsinh_stretch(neb, stretch_factor=30.0)
    assert float(np.median(as_out)) > float(np.median(neb))

    ghs_out = ghs_stretch(neb, D=3.0, b=1.5, SP=0.05)
    assert ghs_out.shape == neb.shape and 0.0 <= float(np.min(ghs_out)) and float(np.max(ghs_out)) <= 1.0

    hdr_out = hdrmt(as_out, n_layers=5)
    assert hdr_out.shape == as_out.shape

    lhe_out = local_histogram_equalization(as_out, kernel_radius=32, amount=0.5)
    assert lhe_out.shape == as_out.shape


def test_pixelmath_security_and_ops():
    a = np.full((32, 32, 3), 0.2, dtype=np.float32)
    b = np.full((32, 32, 3), 0.5, dtype=np.float32)
    out = evaluate_pixelmath(a, {"imgB": b}, use_single=True, expr_rgb="~(~$T * ~imgB)")
    expected = 1.0 - (1.0 - 0.2) * (1.0 - 0.5)  # 0.6
    assert np.allclose(out, expected, atol=1e-5)

    cond = evaluate_pixelmath(a, {}, use_single=True, expr_rgb="iif($T < 0.3, 0.8, 0.1)")
    assert np.allclose(cond, 0.8, atol=1e-5)

    for bad_expr in [
        "__import__('os').system('echo pwn')",
        "$T.__class__",
        "open('/etc/passwd')",
    ]:
        with pytest.raises(ValueError):
            evaluate_pixelmath(a, {}, use_single=True, expr_rgb=bad_expr)


def test_masks_denoise_sharpen_and_star_reduce():
    neb, _ = generate_synthetic_nebula(200, 150, seed=5)
    lm = create_luminance_mask(neb)
    sm = create_star_mask(neb, threshold_sigma=4.0)
    rm = create_range_mask(neb, low=0.1, high=0.9)
    assert lm.shape == sm.shape == rm.shape == (150, 200)
    assert float(np.max(sm)) > 0.5

    # MLT should reduce background MAD on a noisy constant patch
    rng = np.random.default_rng(11)
    noisy = np.clip(0.3 + rng.normal(0, 0.03, (128, 128, 3)), 0, 1).astype(np.float32)
    denoised = mlt_denoise(noisy)
    assert float(np.std(denoised)) < float(np.std(noisy)) * 0.6

    sharp = rl_deconvolution(neb, psf_sigma=1.2, iterations=6)
    assert sharp.shape == neb.shape

    reduced = star_reduction(neb, strength=0.6, radius=2)
    assert float(np.sum(reduced)) < float(np.sum(neb))


def test_wbpp_alignment_and_satellite_rejection():
    ds = generate_synthetic_stack_dataset(width=320, height=240, n_lights=5, seed=7)
    light_items = [(n, arr) for n, arr, _ in ds["lights"]]
    master, diag = run_wbpp_pipeline(
        light_items=light_items,
        darks=ds["darks"],
        flats=ds["flats"],
        biases=ds["biases"],
        do_cosmetic=True,
        do_align=True,
        integration_method="winsorized_sigma",
        sigma_low=2.5,
        sigma_high=2.5,
    )
    assert master.shape == (240, 320, 3)
    assert all(d["status"] == "OK" for d in diag)

    # Verify satellite trail on frame #3 was rejected in master
    # Line was drawn from (20, 40) to (295, 205), check midpoint (157, 122) vs frame #3
    sat_patch = ds["lights"][2][1][38:44, 18:24]
    master_patch = master[38:44, 18:24]
    assert float(np.max(master_patch)) < float(np.max(sat_patch)) * 0.5

    # Debayer smoke test
    bayer = np.zeros((32, 32), dtype=np.float32)
    bayer[0::2, 0::2] = 0.8
    rgb = debayer(bayer, "RGGB")
    assert rgb.shape == (32, 32, 3)


def test_fastapi_end_to_end():
    workspace.documents.clear()
    client = TestClient(app)

    assert client.get("/api/health").json() == {"status": "ok"}

    # Create demo document
    r_demo = client.post("/api/documents/demo")
    assert r_demo.status_code == 200
    doc_id = r_demo.json()["document"]["id"]

    # Preview, histogram, probe
    assert client.get(f"/api/documents/{doc_id}/preview").headers["content-type"] == "image/png"
    assert "channels" in client.get(f"/api/documents/{doc_id}/histogram").json()
    assert client.get(f"/api/documents/{doc_id}/probe?x=10&y=10").json()["in_bounds"] is True

    # Run ABE -> SCNR -> Arcsinh -> Undo
    assert client.post("/api/processes/abe", json={"doc_id": doc_id, "degree": 2}).status_code == 200
    assert client.post("/api/processes/scnr", json={"doc_id": doc_id}).status_code == 200
    assert client.post("/api/processes/arcsinh", json={"doc_id": doc_id, "stretch_factor": 20}).status_code == 200
    undo_res = client.post(f"/api/documents/{doc_id}/undo").json()
    assert undo_res["changed"] is True

    # Stacking demo endpoint
    st_res = client.post("/api/stacking/demo")
    assert st_res.status_code == 200
    assert len(st_res.json()["diagnostics"]) == 5

    # Export FITS & XISF
    assert client.get(f"/api/documents/{doc_id}/export?fmt=fits").status_code == 200
    assert client.get(f"/api/documents/{doc_id}/export?fmt=xisf").status_code == 200
