"""Tests for AstroLab v8.0 (PixInsight 1.9.6 Lockhart Parity):
SelectiveColorCorrection, MultiscaleTGVDenoise, SPFC Flux Calibration & Scatter,
MultiscaleGradientCorrection (MGC) + Mocked HiPS Reference, and 34-Check Benchmark.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.engine.astrometry import build_tan_wcs_header, parse_wcs
from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.catalogs import PHOTOMETRIC_STARS
from backend.engine.color import (
    _bv_to_blackbody_rgb,
    selective_color_correction,
    spfc_calibrate,
)
from backend.engine.denoise_sharpen import multiscale_tgv_denoise
from backend.engine.io_handler import export_image_bytes
from backend.engine.mgc import multiscale_gradient_correction
from backend.main import app
from backend.registry import list_catalog
from backend.state import workspace

CLI_BIN = str(Path(__file__).resolve().parents[2] / "astrolab")


def _synthetic_wcs_orion_plate(distort: tuple[float, float, float] = (0.7, 1.0, 1.3)) -> tuple[np.ndarray, dict[str, str]]:
    w, h = 320, 240
    hdr = build_tan_wcs_header(w, h, 83.82, -5.39, pixel_scale_arcsec=60.0)
    wcs = parse_wcs(hdr, w, h)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    plate = np.full((h, w, 3), 0.025, dtype=np.float32)
    sig = 1.35
    psf_norm = 2.0 * np.pi * sig * sig
    for _nm, ra_s, dec_s, mag_s, bv_s, _sp in PHOTOMETRIC_STARS:
        if not (4.2 <= mag_s <= 8.8):
            continue
        px_s, py_s = wcs.world_to_pixel_values(ra_s, dec_s)
        fx_s, fy_s = float(px_s), float(py_s)
        if 14 <= fx_s <= w - 14 and 14 <= fy_s <= h - 14:
            f_bol = 10.0 ** (-0.4 * (mag_s - 8.0))
            bb = _bv_to_blackbody_rgb(bv_s)
            prof = np.exp(-((xx - fx_s) ** 2 + (yy - fy_s) ** 2) / (2.0 * sig * sig))
            for c in range(3):
                amp = min(0.75, (f_bol * bb[c] * distort[c] * 0.45) / psf_norm)
                plate[..., c] += (amp * prof).astype(np.float32)
    return np.clip(plate, 0.0, 1.0).astype(np.float32), hdr


def test_selective_color_and_multiscale_tgv():
    # Hue & background isolation
    img = np.full((80, 80, 3), 0.05, dtype=np.float32)
    img[10:34, 10:34] = [0.70, 0.15, 0.12]
    img[46:70, 46:70] = [0.12, 0.18, 0.72]
    out_r = selective_color_correction(img, target="reds", cyan=0.5, saturation=0.35, protect_background=True)
    assert float(np.max(np.abs(out_r[2:8, 2:8] - img[2:8, 2:8]))) < 1e-5
    assert float(np.max(np.abs(out_r[48:68, 48:68] - img[48:68, 48:68]))) < 1e-4
    assert float(img[20, 20, 0] - out_r[20, 20, 0]) > 0.08

    # Tonal range (highlights)
    out_h = selective_color_correction(img, target="highlights", luminance=0.1, protect_background=True)
    assert float(np.max(np.abs(out_h[2:8, 2:8] - img[2:8, 2:8]))) < 1e-5

    # MultiscaleTGVDenoise noise drop & star core retention (RGB + Mono)
    rng = np.random.default_rng(12)
    yy, xx = np.mgrid[0:120, 0:120].astype(np.float32)
    clean = np.full((120, 120, 3), 0.08, dtype=np.float32)
    clean += (0.85 * np.exp(-((xx - 60.0) ** 2 + (yy - 60.0) ** 2) / (2.0 * 2.0 * 2.0)))[..., np.newaxis]
    clean = np.clip(clean, 0.0, 1.0).astype(np.float32)
    noisy = np.clip(clean + rng.normal(0.0, 0.04, clean.shape), 0.0, 1.0).astype(np.float32)
    den_rgb = multiscale_tgv_denoise(noisy, n_scales=4, strength=0.055, edge_protection=0.75)
    assert float(np.std(den_rgb[:40, :40, 0])) < float(np.std(noisy[:40, :40, 0])) * 0.35
    assert float(den_rgb[60, 60, 0]) > float(noisy[60, 60, 0]) * 0.75
    den_mono = multiscale_tgv_denoise(noisy[..., 0], n_scales=3, strength=0.055)
    assert den_mono.shape == (120, 120)

    ids = {p["id"] for p in list_catalog()}
    assert {"selective_color", "multiscale_tgv", "spfc"}.issubset(ids)


def test_spfc_and_mgc_scientific_accuracy():
    plate, hdr = _synthetic_wcs_orion_plate(distort=(0.65, 1.00, 1.35))
    out, info = spfc_calibrate(plate, header=hdr)
    assert out.shape == plate.shape
    assert info["calibration_mode"] == "wcs_photometric_flux"
    assert min(info["r2_per_channel"]) > 0.96
    assert abs((info["gains"][0] / info["gains"][1]) - (1.0 / 0.65)) < 0.12
    assert len(info["scatter_points"]) >= 6
    assert "SPFC_R2" in info["header_updates"]

    # Fallback mode on unsolved plate
    out_fb, info_fb = spfc_calibrate(plate[..., 0], header={})
    assert out_fb.shape == plate[..., 0].shape
    assert info_fb["calibration_mode"] == "relative_flux_ensemble"

    # MGC with mosaic zero border & extended faint IFN
    ym, xm = np.mgrid[0:160, 0:200].astype(np.float32)
    ifn = (
        0.05
        + 0.15 * np.exp(-((xm - 100.0) ** 2 / (2.0 * 55.0 ** 2) + (ym - 80.0) ** 2 / (2.0 * 45.0 ** 2)))
        + 0.04 * np.exp(-((xm - 85.0) ** 2 + (ym - 70.0) ** 2) / (2.0 * 4.5 ** 2))
    )
    ref = np.repeat(ifn[..., np.newaxis], 3, axis=2)
    ramp = (0.22 * (xm / 200.0) + 0.10 * (ym / 160.0))[..., np.newaxis]
    tgt = np.clip(ref * 0.85 + ramp, 0.0, 1.0).astype(np.float32)
    # Add zero-padded mosaic borders to verify edge_protect
    tgt[:, :8, :] = 0.0
    ref[:, :8, :] = 0.0
    out_mgc, grad_vis, minfo = multiscale_gradient_correction(tgt, ref, gradient_scale=0.35, amount=1.0, edge_protect=True)
    assert out_mgc.shape == tgt.shape and grad_vis.shape == tgt.shape
    assert abs(minfo["scale_factors"][0] - 0.85) < 0.05
    ifn_true = (float(np.mean(ref[60:100, 80:120])) - float(np.mean(ref[10:25, 12:27]))) * 0.85
    ifn_out = float(np.mean(out_mgc[60:100, 80:120])) - float(np.mean(out_mgc[10:25, 12:27]))
    assert 0.92 <= (ifn_out / max(ifn_true, 1e-6)) <= 1.08


def test_v8_api_routes_34_benchmark_and_cli(tmp_path: Path, monkeypatch):
    workspace.documents.clear()
    client = TestClient(app)

    plate, hdr = _synthetic_wcs_orion_plate(distort=(0.75, 1.0, 1.25))
    fits_raw, _, _ = export_image_bytes(plate, hdr, fmt="fits")
    up = client.post("/api/documents/upload", files={"file": ("orion_wcs.fits", fits_raw, "application/fits")})
    assert up.status_code == 200
    doc_id = up.json()["document"]["id"]
    dup_id = client.post(f"/api/documents/{doc_id}/duplicate").json()["document"]["id"]

    # Registered v8 processes (SelectiveColor + MultiscaleTGV)
    r_sc = client.post("/api/processes/run", json={"doc_id": dup_id, "op": "selective_color", "params": {"target": "reds", "cyan": 0.3}})
    assert r_sc.status_code == 200
    r_ms = client.post("/api/processes/run", json={"doc_id": dup_id, "op": "multiscale_tgv", "params": {"n_scales": 3}})
    assert r_ms.status_code == 200

    # SPFC endpoint
    r_spfc = client.post("/api/processes/spfc", json={"doc_id": doc_id, "white_ref": "G2V"})
    assert r_spfc.status_code == 200 and r_spfc.json()["spfc"]["calibration_mode"] == "wcs_photometric_flux"

    # MGC endpoints (local doc + mocked HiPS survey)
    assert client.get("/api/mgc/surveys").status_code == 200
    r_mgc_doc = client.post(
        "/api/processes/mgc",
        json={"doc_id": dup_id, "reference_doc_id": doc_id, "create_gradient_doc": True},
    )
    assert r_mgc_doc.status_code == 200 and r_mgc_doc.json()["gradient_doc"] is not None

    monkeypatch.setattr(
        "backend.api.tools.fetch_hips_reference_survey",
        lambda h, w, ht, survey="dss2_color": (plate, hdr),
    )
    r_mgc_hips = client.post(
        "/api/processes/mgc",
        json={"doc_id": dup_id, "reference_doc_id": None, "survey": "dss2_color"},
    )
    assert r_mgc_hips.status_code == 200 and r_mgc_hips.json()["mgc_info"]["reference_source"] == "hips:dss2_color"

    # Benchmark API + Direct + CLI (>= 34 checks)
    bm = client.post("/api/benchmark/run")
    assert bm.status_code == 200 and bm.json()["total"] >= 34 and bm.json()["passed"] == bm.json()["total"]

    direct = run_calibration_benchmark()
    assert direct["total"] >= 34 and direct["passed"] == direct["total"]

    res_bm = subprocess.run([CLI_BIN, "benchmark"], capture_output=True, text=True, check=True)
    assert "PASS" in res_bm.stdout and "100" in res_bm.stdout

    # CLI spfc, mgc, selective_color, multiscale_tgv
    p_in = tmp_path / "orion.fits"
    p_in.write_bytes(fits_raw)
    p_spfc = tmp_path / "orion_spfc.fits"
    p_mgc = tmp_path / "orion_mgc.fits"
    p_sc = tmp_path / "orion_sc.fits"
    p_tgv = tmp_path / "orion_mstgv.fits"
    subprocess.run([CLI_BIN, "spfc", str(p_in), "-o", str(p_spfc)], check=True, capture_output=True, text=True)
    subprocess.run([CLI_BIN, "mgc", str(p_in), "--ref", str(p_in), "-o", str(p_mgc)], check=True, capture_output=True, text=True)
    subprocess.run([CLI_BIN, "run", "selective_color", str(p_in), "-p", "target=reds", "-p", "cyan=0.3", "-o", str(p_sc)], check=True, capture_output=True, text=True)
    subprocess.run([CLI_BIN, "run", "multiscale_tgv", str(p_in), "-p", "n_scales=3", "-o", str(p_tgv)], check=True, capture_output=True, text=True)
    assert p_spfc.exists() and p_mgc.exists() and p_sc.exists() and p_tgv.exists()
