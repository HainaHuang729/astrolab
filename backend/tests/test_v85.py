"""Tests for AstroLab v8.5: BXT-Lite + 5 High-Frequency Tools + /favicon.ico + 38-Check Benchmark."""

from __future__ import annotations

import subprocess
from pathlib import Path

from astropy.io import fits
from fastapi.testclient import TestClient
import numpy as np

from backend.engine.ai_onnx import OPEN_SOURCE_MODEL_HUB, build_minimal_onnx_test_model, download_onnx_model
from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.bxt_lite import bxt_lite_deconvolution
from backend.engine.color import blend_images, continuum_subtract_blend
from backend.engine.diagnostics import probe_single_star_psf
from backend.engine.geometry import auto_crop_valid_rect
from backend.main import app


CLI_BIN = str(Path(__file__).resolve().parents[2] / "astrolab")


def _make_fits_bytes(arr: np.ndarray) -> bytes:
    import io

    if arr.ndim == 3:
        fits_data = np.transpose(arr.astype(np.float32), (2, 0, 1))
    else:
        fits_data = arr.astype(np.float32)
    buf = io.BytesIO()
    hdu = fits.PrimaryHDU(fits_data)
    hdu.header["CRVAL1"] = 83.8221
    hdu.header["CRVAL2"] = -5.3911
    hdu.header["CRPIX1"] = arr.shape[1] / 2.0
    hdu.header["CRPIX2"] = arr.shape[0] / 2.0
    hdu.header["CDELT1"] = -0.00055
    hdu.header["CDELT2"] = 0.00055
    hdu.header["CTYPE1"] = "RA---TAN"
    hdu.header["CTYPE2"] = "DEC--TAN"
    hdu.writeto(buf)
    return buf.getvalue()


def test_v85_bxt_lite_and_engines():
    # 1. BXT-Lite recovers trailed elliptical stars toward circular sharp PSF
    yy, xx = np.mgrid[0:96, 0:96].astype(np.float32)
    trailed = np.full((96, 96, 3), 0.03, dtype=np.float32)
    th = np.deg2rad(30.0)
    ct, st = np.cos(th), np.sin(th)
    for cx, cy in [(22, 22), (48, 22), (74, 24), (24, 48), (50, 50), (74, 50), (22, 74), (50, 74), (74, 72)]:
        xr = ct * (xx - cx) + st * (yy - cy)
        yr = -st * (xx - cx) + ct * (yy - cy)
        sp = 0.72 * np.exp(-0.5 * ((xr / 2.5) ** 2 + (yr / 1.1) ** 2))
        trailed += sp[..., None]
    trailed = np.clip(trailed + np.random.default_rng(85).normal(0.0, 0.0015, trailed.shape).astype(np.float32), 0.0, 1.0)
    out_bxt, info_bxt = bxt_lite_deconvolution(
        trailed, correct_only=False, sharpen_stars=0.45, sharpen_nonstellar=0.35, grid_n=3, iterations=12
    )
    assert out_bxt.shape == trailed.shape
    assert info_bxt["ecc_after"] < info_bxt["ecc_before"] * 0.88
    assert info_bxt["fwhm_after"] < info_bxt["fwhm_before"] * 0.85

    # 2. Continuum subtraction + ImageBlend
    ha = np.clip(0.45 * trailed[..., 0] + 0.25 * np.exp(-((xx - 36) ** 2 + (yy - 60) ** 2) / (2 * 6.0**2)), 0, 1)
    blended_cs, clean_ha, cs_stats = continuum_subtract_blend(
        trailed, ha, k_scale=0.0, ha_boost=0.9, hb_ratio=0.15, bg_threshold_sigma=0.8
    )
    assert abs(cs_stats["k_used"] - 0.45) < 0.15
    assert float(np.mean(blended_cs[56:64, 32:40, 0])) > float(np.mean(trailed[56:64, 32:40, 0])) + 0.08
    assert clean_ha.shape == (96, 96)

    scr = blend_images(trailed, np.full_like(trailed, 0.2), mode="screen", opacity=1.0)
    expected_scr = 1.0 - (1.0 - trailed) * 0.8
    assert float(np.max(np.abs(scr - expected_scr))) < 1e-5

    # 3. AutoCrop maximal valid rectangle
    rag = np.full((60, 80, 3), 0.2, dtype=np.float32)
    rag[:5, :, :] = 0.0
    rag[-6:, :, :] = 0.0
    rag[:, :7, :] = 0.0
    rag[:, -5:, :] = 0.0
    cropped, crop_info = auto_crop_valid_rect(rag, threshold=1e-4, margin_px=1)
    assert crop_info["crop_shape"] != crop_info["orig_shape"]
    assert float(np.min(cropped)) > 0.1
    assert cropped.shape[0] <= 49 and cropped.shape[1] <= 68

    # 4. Single-Star PSF probe
    probe = probe_single_star_psf(trailed, 50.0, 50.0, box_radius=13)
    assert 2.0 <= probe["fwhm"] <= 8.0 and probe["snr"] > 5.0
    assert len(probe["radial_profile"]) >= 15


def test_v85_api_routes_hub_benchmark_and_cli(tmp_path: Path, monkeypatch):
    client = TestClient(app)

    # /favicon.ico returns 200 and non-empty ICO bytes
    fav = client.get("/favicon.ico")
    assert fav.status_code == 200 and len(fav.content) > 64

    health = client.get("/api/health")
    assert health.status_code == 200
    ver_parts = tuple(int(x) for x in str(health.json()["version"]).split(".")[:2])
    assert ver_parts >= (8, 5)

    cat_res = client.get("/api/processes/catalog")
    assert cat_res.status_code == 200
    procs = cat_res.json()["processes"]
    assert all(p.get("tier") in ("basic", "pro") for p in procs)
    assert sum(1 for p in procs if p["tier"] == "basic") >= 10
    assert sum(1 for p in procs if p["tier"] == "pro") >= 10
    assert not any(("新" in p.get("tag", "")) or ("1.9.6" in p.get("tag", "")) for p in procs)

    # Build doc + Ha doc
    yy, xx = np.mgrid[0:72, 0:72].astype(np.float32)
    rgb = np.full((72, 72, 3), 0.04, dtype=np.float32)
    rgb += 0.65 * np.exp(-(((xx - 36.0) / 2.2) ** 2 + ((yy - 36.0) / 1.1) ** 2) * 0.5)[..., None]
    rgb[:, :4, :] = 0.0
    rgb[:3, :, :] = 0.0
    ha = np.clip(0.4 * rgb[..., 0] + 0.25 * np.exp(-((xx - 20.0) ** 2 + (yy - 50.0) ** 2) / 32.0), 0, 1).astype(np.float32)

    r_up1 = client.post("/api/documents/upload", files={"file": ("rgb.fits", _make_fits_bytes(rgb), "application/octet-stream")})
    assert r_up1.status_code == 200
    doc_id = r_up1.json()["document"]["id"]

    r_up2 = client.post("/api/documents/upload", files={"file": ("ha.fits", _make_fits_bytes(ha), "application/octet-stream")})
    assert r_up2.status_code == 200
    ha_id = r_up2.json()["document"]["id"]

    # BXT-Lite process API (standardized /api/processes/run)
    r_bxt = client.post(
        "/api/processes/run",
        json={"doc_id": doc_id, "op": "bxt_lite", "params": {"sharpen_stars": 0.45, "iterations": 8}},
    )
    assert r_bxt.status_code == 200 and "ecc_after" in r_bxt.json()["meta"]

    # AutoCrop process API (standardized /api/processes/run)
    r_crop = client.post(
        "/api/processes/run",
        json={"doc_id": doc_id, "op": "auto_crop", "params": {"threshold": 1e-4, "margin_px": 1}},
    )
    assert r_crop.status_code == 200 and r_crop.json()["meta"]["crop_shape"] != r_crop.json()["meta"]["orig_shape"]

    # Star probe endpoint
    r_probe = client.post("/api/diagnostics/star-probe", json={"doc_id": doc_id, "x": 36.0, "y": 36.0, "box_radius": 13})
    assert r_probe.status_code == 200 and r_probe.json()["fwhm"] > 0 and len(r_probe.json()["radial_profile"]) >= 15

    # Upload a matched non-cropped doc for continuum/image-blend
    r_up3 = client.post("/api/documents/upload", files={"file": ("rgb_full.fits", _make_fits_bytes(np.clip(rgb + 0.05, 0.05, 1.0)), "application/octet-stream")})
    full_id = r_up3.json()["document"]["id"]

    r_cs = client.post("/api/processes/continuum-blend", json={"rgb_doc_id": full_id, "ha_doc_id": ha_id, "create_ha_pure_doc": True})
    assert r_cs.status_code == 200 and r_cs.json()["ha_pure_doc"] is not None

    r_ib = client.post("/api/processes/image-blend", json={"base_doc_id": full_id, "blend_doc_id": ha_id, "mode": "screen", "opacity": 0.6})
    assert r_ib.status_code == 200

    # AI Hub + mocked downloader using minimal valid ONNX binary
    r_hub = client.get("/api/ai/hub")
    assert r_hub.status_code == 200 and len(r_hub.json()["hub"]) >= len(OPEN_SOURCE_MODEL_HUB)

    import backend.engine.ai_onnx as ai_mod

    fake_onnx = build_minimal_onnx_test_model(3)
    monkeypatch.setattr(ai_mod, "MODEL_DIR", tmp_path)
    downloaded = download_onnx_model(
        model_id=OPEN_SOURCE_MODEL_HUB[0]["id"],
        fetcher=lambda _url: fake_onnx,
    )
    assert downloaded["model"]["size_kb"] > 0 and (tmp_path / downloaded["model"]["name"]).exists()

    import backend.api.tools as tools_mod

    monkeypatch.setattr(tools_mod, "download_onnx_model", lambda **kw: download_onnx_model(**{**kw, "fetcher": lambda _u: fake_onnx}))
    r_dl = client.post("/api/ai/models/download", json={"model_id": OPEN_SOURCE_MODEL_HUB[1]["id"]})
    assert r_dl.status_code == 200 and r_dl.json()["model"]["size_kb"] > 0

    # >=38-check (v9.5+ 44-check) Benchmark API + Direct + CLI
    bm = client.post("/api/benchmark/run")
    assert bm.status_code == 200 and bm.json()["total"] >= 38 and bm.json()["passed"] == bm.json()["total"]

    direct = run_calibration_benchmark()
    assert direct["total"] >= 38 and direct["passed"] == direct["total"]

    res_bm = subprocess.run([CLI_BIN, "benchmark"], capture_output=True, text=True, check=True)
    assert f"{direct['passed']}/{direct['total']}" in res_bm.stdout and "100.0%" in res_bm.stdout

    # CLI bxt-lite, continuum, blend
    p_in = tmp_path / "rgb_cli.fits"
    p_ha = tmp_path / "ha_cli.fits"
    p_in.write_bytes(_make_fits_bytes(np.clip(rgb + 0.05, 0.05, 1.0)))
    p_ha.write_bytes(_make_fits_bytes(ha))
    p_bxt = tmp_path / "out_bxt.fits"
    p_cs = tmp_path / "out_cs.fits"
    p_bl = tmp_path / "out_bl.fits"

    subprocess.run([CLI_BIN, "bxt-lite", str(p_in), "-o", str(p_bxt)], check=True, capture_output=True, text=True)
    subprocess.run([CLI_BIN, "continuum", str(p_in), "--ha", str(p_ha), "-o", str(p_cs)], check=True, capture_output=True, text=True)
    subprocess.run([CLI_BIN, "blend", str(p_in), "--top", str(p_ha), "-o", str(p_bl), "--mode", "screen"], check=True, capture_output=True, text=True)
    assert p_bxt.exists() and p_cs.exists() and p_bl.exists()
