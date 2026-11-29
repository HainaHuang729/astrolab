"""Comprehensive tests for AstroLab v5.0: Full Catalogs, Quad-Hash Blind Solve, TAN-SIP, WCS Reproject, Moffat 2D PSF, Spatially-Variant Deconv, ESD/LinearFit, TPS Registration, Poisson Mosaic, and 16-Check Benchmark."""

from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from backend.engine.astrometry import (
    blind_solve_quad_hash,
    build_tan_wcs_header,
    compute_annotations,
    fit_sip_distortion,
    parse_wcs,
    render_annotated_png,
    wcs_reproject_image,
)
from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.catalogs import PHOTOMETRIC_STARS, catalog_summary, get_dso_catalog
from backend.engine.denoise_sharpen import (
    fit_moffat_2d,
    measure_psf_moffat,
    spatially_variant_deconvolution,
)
from backend.engine.io_handler import export_image_bytes, generate_synthetic_nebula
from backend.engine.mosaic import generate_synthetic_mosaic_panels, stitch_mosaic
from backend.engine.preprocess import (
    align_frame_tps,
    detect_stars,
    integrate_frames,
    measure_subframe_quality,
)
from backend.main import app
from backend.state import workspace

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLI_BIN = str(PROJECT_ROOT / "astrolab")


def test_full_multi_catalog_database_and_burnin_export():
    summary = catalog_summary()
    assert summary["messier"] == 110
    assert summary["caldwell_ngc"] >= 60
    assert summary["sharpless"] >= 35
    assert summary["barnard"] >= 25
    assert summary["photometric_stars"] >= 160

    sh2_only = get_dso_catalog(["sharpless"])
    assert len(sh2_only) == summary["sharpless"]
    assert all(o["catalog"] == "sharpless" for o in sh2_only)

    neb, hdr = generate_synthetic_nebula(320, 240, seed=17)
    ann = compute_annotations(hdr, 320, 240, catalogs=["messier", "caldwell_ngc", "sharpless", "barnard"])
    assert ann["has_wcs"] is True
    assert ann["compass"] is not None
    assert any("major_px" in o and "pa_deg" in o for o in ann["objects"])

    png_bytes = render_annotated_png(neb, hdr)
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(png_bytes) > 5000


def test_blind_quad_hash_sip_and_wcs_reproject():
    true_ra, true_dec, true_scale, true_rot = 83.82, -5.39, 14.0, 18.0
    truth_hdr = build_tan_wcs_header(400, 320, true_ra, true_dec, true_scale, true_rot)
    w_true = parse_wcs(truth_hdr, 400, 320)
    assert w_true is not None

    rng = np.random.default_rng(42)
    synth_stars: list[dict[str, float]] = []
    matched_px = []
    matched_sky = []
    for _, sra, sdec, smag, _, _ in PHOTOMETRIC_STARS:
        if abs(sra - true_ra) < 2.0 and abs(sdec - true_dec) < 2.0:
            px, py = w_true.world_to_pixel_values(sra, sdec)
            fx, fy = float(px), float(py)
            if 10.0 <= fx <= 390.0 and 10.0 <= fy <= 310.0:
                nx = fx + float(rng.normal(0.0, 0.18))
                ny = fy + float(rng.normal(0.0, 0.18))
                synth_stars.append({"x": nx, "y": ny, "flux": float(10.0 ** (0.4 * (10.0 - smag)))})
                matched_px.append([nx, ny])
                matched_sky.append([sra, sdec])
    synth_stars.sort(key=lambda s: -s["flux"])

    bres = blind_solve_quad_hash(synth_stars, 400, 320)
    assert bres is not None
    cand_hdr, binfo = bres
    ang_err = float(np.hypot((binfo["ra_deg"] - true_ra) * np.cos(np.radians(true_dec)), binfo["dec_deg"] - true_dec))
    assert ang_err < 0.25
    assert binfo["inliers"] >= 5

    # TAN-SIP 2nd-order polynomial fit
    sip_hdr, rms = fit_sip_distortion(cand_hdr, 400, 320, np.asarray(matched_px), np.asarray(matched_sky))
    assert sip_hdr["CTYPE1"] == "RA---TAN-SIP"
    assert "A_2_0" in sip_hdr and rms < 5.0

    # WCS Reproject across rotated FOV
    neb, src_hdr = generate_synthetic_nebula(160, 120, seed=19)
    dst_hdr = build_tan_wcs_header(160, 120, 83.8221, -5.3911, 2.4, rotation_deg=15.0)
    reproj = wcs_reproject_image(neb, src_hdr, dst_hdr, (120, 160))
    assert reproj.shape == neb.shape
    assert np.all(np.isfinite(reproj))


def test_moffat_psf_esd_linearfit_tps_and_poisson_mosaic():
    # 1. Moffat 2D + Spatially-Variant Deconvolution
    yy, xx = np.mgrid[0:19, 0:19].astype(np.float64)
    ct, st = np.cos(0.3), np.sin(0.3)
    xr = (xx - 9.0) * ct + (yy - 9.0) * st
    yr = -(xx - 9.0) * st + (yy - 9.0) * ct
    ax_t, ay_t, beta_t = 2.6, 2.0, 3.0
    true_fwhm = 2.0 * float(np.sqrt(ax_t * ay_t)) * float(np.sqrt(2.0 ** (1.0 / beta_t) - 1.0))
    star = (0.04 + 0.75 * np.power(1.0 + (xr / ax_t) ** 2 + (yr / ay_t) ** 2, -beta_t)).astype(np.float32)
    m = fit_moffat_2d(star)
    assert m is not None and abs(m["fwhm"] - true_fwhm) < 0.20

    neb, _ = generate_synthetic_nebula(240, 180, seed=71)
    moff_stats = measure_psf_moffat(neb, max_stars=15)
    assert "median_beta" in moff_stats and "corner_tilt_pct" in moff_stats
    sv_out, sv_meta = spatially_variant_deconvolution(neb, grid_n=2, iterations=4)
    assert sv_out.shape == neb.shape and len(sv_meta["tile_sigmas"]) == 4

    # 2. ESD + LinearFit Clipping + PSFSignalWeight
    rng = np.random.default_rng(33)
    st_arr = rng.normal(0.18, 0.01, (14, 32, 32, 3)).astype(np.float32)
    st_arr[2, 12:16, :, :] = 0.90
    st_arr[6, 12:16, :, :] = 0.85
    st_arr[12, 12:16, :, :] = 0.94
    st_arr = np.clip(st_arr, 0.0, 1.0)
    assert abs(float(np.median(integrate_frames(list(st_arr), method="esd")[12:16])) - 0.18) < 0.025
    assert abs(float(np.median(integrate_frames(list(st_arr), method="linear_fit")[12:16])) - 0.18) < 0.025
    qual = measure_subframe_quality(neb)
    assert qual["psf_signal_weight"] > 0.0

    # 3. 2D TPS non-rigid alignment
    h, w = neb.shape[:2]
    yy_t, xx_t = np.mgrid[0:h, 0:w].astype(np.float32)
    nx_t = (xx_t - w * 0.5) / (w * 0.5)
    ny_t = (yy_t - h * 0.5) / (h * 0.5)
    r2_t = nx_t * nx_t + ny_t * ny_t
    distorted = cv2.remap(
        neb,
        (xx_t + nx_t * r2_t * 2.2).astype(np.float32),
        (yy_t + ny_t * r2_t * 2.2).astype(np.float32),
        interpolation=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REFLECT,
    )
    tps_img, tps_info = align_frame_tps(distorted, detect_stars(neb), detect_stars(distorted), (h, w))
    assert tps_info.get("tps_applied") is True
    assert float(np.mean(np.abs(tps_img[10:-10, 10:-10] - neb[10:-10, 10:-10]))) < 0.03

    # 4. Poisson gradient-domain Mosaic
    panels = generate_synthetic_mosaic_panels(seed=18)
    pmos, pinfo = stitch_mosaic(panels, feather_px=36, match_gradients=True, blend_mode="poisson")
    assert pmos.dtype == np.float32 and np.all(np.isfinite(pmos))
    assert pinfo["blend_mode"] == "poisson" and pinfo["width"] > 560


def test_v5_api_endpoints_and_16_check_benchmark(tmp_path: Path):
    workspace.documents.clear()
    client = TestClient(app)

    cat = client.get("/api/astrometry/catalog")
    assert cat.status_code == 200
    assert cat.json()["summary"]["messier"] == 110

    doc = client.post("/api/documents/demo").json()["document"]
    doc_id = doc["id"]

    # Layer filtering on annotations
    ann = client.get(f"/api/astrometry/annotations/{doc_id}?catalogs=messier,barnard&compass=true")
    assert ann.status_code == 200
    assert ann.json()["compass"] is not None
    assert all(o["catalog"] in ("messier", "barnard") for o in ann.json()["objects"])

    # Export burn-in annotated PNG
    exp = client.get(f"/api/documents/{doc_id}/export-annotated?catalogs=messier")
    assert exp.status_code == 200
    assert exp.headers["content-type"] == "image/png"
    assert exp.content[:8] == b"\x89PNG\r\n\x1a\n"

    # Generic run spatially_variant_deconv
    svd = client.post("/api/processes/run", json={"doc_id": doc_id, "op": "spatially_variant_deconv", "params": {"grid_n": 2, "iterations": 3}})
    assert svd.status_code == 200

    # Poisson mosaic demo endpoint
    pm = client.post("/api/mosaic/demo?blend_mode=poisson")
    assert pm.status_code == 200
    assert pm.json()["mosaic_info"]["blend_mode"] == "poisson"

    # 16+ check Benchmark API & Direct + CLI
    bm = client.post("/api/benchmark/run")
    assert bm.status_code == 200
    assert bm.json()["total"] >= 16 and bm.json()["passed"] == bm.json()["total"]

    direct = run_calibration_benchmark()
    assert direct["total"] >= 16 and direct["passed"] == direct["total"]

    res_bm = subprocess.run([CLI_BIN, "benchmark"], capture_output=True, text=True, check=True)
    assert f"{direct['passed']}/{direct['total']}" in res_bm.stdout

    # CLI mosaic --blend poisson smoke test
    panels = generate_synthetic_mosaic_panels(seed=5)
    p1 = tmp_path / "p1.fits"
    p2 = tmp_path / "p2.fits"
    p1.write_bytes(export_image_bytes(panels[0][1], {}, "fits")[0])
    p2.write_bytes(export_image_bytes(panels[1][1], {}, "fits")[0])
    mout = tmp_path / "m_poisson.fits"
    subprocess.run([CLI_BIN, "mosaic", str(p1), str(p2), "--blend", "poisson", "-o", str(mout)], check=True, capture_output=True, text=True)
    assert mout.exists()
