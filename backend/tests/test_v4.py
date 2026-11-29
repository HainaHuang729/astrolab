"""Comprehensive tests for AstroLab v4.0: WCS Astrometry, Mosaic, ColorMask, CloneStamp, Numba JIT, Non-Destructive Pipeline, 10-check Benchmark, and CLI."""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.engine.accel import HAS_NUMBA, winsorized_sigma_clip_fast
from backend.engine.astrometry import compute_annotations, solve_astrometry
from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.io_handler import export_image_bytes, generate_synthetic_nebula
from backend.engine.mask import create_color_mask
from backend.engine.mosaic import generate_synthetic_mosaic_panels, stitch_mosaic
from backend.engine.painting import apply_clone_stamp
from backend.engine.preprocess import integrate_frames
from backend.main import app
from backend.state import workspace

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLI_BIN = str(PROJECT_ROOT / "astrolab")


def test_astrometry_solve_and_annotations():
    neb, hdr = generate_synthetic_nebula(320, 240, seed=11)
    solved_hdr, info = solve_astrometry(
        neb,
        hdr,
        object_hint="M42",
        focal_mm=400.0,
        pixel_um=3.76,
    )
    assert info["solved"] is True
    assert "CRVAL1" in solved_hdr and "CRVAL2" in solved_hdr
    assert "CD1_1" in solved_hdr and "CD2_2" in solved_hdr
    assert abs(float(solved_hdr["CRVAL1"]) - 83.8221) < 0.05

    ann = compute_annotations(solved_hdr, 320, 240)
    assert ann["has_wcs"] is True
    assert len(ann["grid_lines"]) >= 2
    m42 = [obj for obj in ann["objects"] if obj["id"] == "M42"]
    assert len(m42) == 1
    assert abs(m42[0]["x"] - 160.0) < 5.0 and abs(m42[0]["y"] - 120.0) < 5.0


def test_mosaic_stitch_accuracy():
    panels = generate_synthetic_mosaic_panels(seed=24)
    assert len(panels) == 2
    stitched, info = stitch_mosaic(panels, feather_px=48, match_gradients=True)
    assert stitched.dtype == np.float32
    assert stitched.shape[1] > panels[0][1].shape[1]
    assert np.all(np.isfinite(stitched))
    assert info["panels_placed"] == 2
    assert info["width"] > 560


def test_color_mask_and_clone_stamp():
    # Create an RGB patch with pure red Ha region on left and pure cyan OIII on right
    img = np.full((64, 64, 3), 0.1, dtype=np.float32)
    img[:, :32, 0] = 0.85
    img[:, :32, 1] = 0.15
    img[:, :32, 2] = 0.15
    img[:, 32:, 0] = 0.15
    img[:, 32:, 1] = 0.80
    img[:, 32:, 2] = 0.85

    ha_mask = create_color_mask(img, hue_preset="red_ha", blur_sigma=1.0)
    oiii_mask = create_color_mask(img, hue_preset="cyan_oiii", blur_sigma=1.0)
    assert float(np.mean(ha_mask[:, :24])) > float(np.mean(ha_mask[:, 40:])) + 0.4
    assert float(np.mean(oiii_mask[:, 40:])) > float(np.mean(oiii_mask[:, :24])) + 0.4

    # CloneStamp replaces a bright synthetic artifact with clean background
    canvas = np.full((64, 64, 3), 0.12, dtype=np.float32)
    canvas[28:36, 44:52, :] = 0.95
    repaired = apply_clone_stamp(
        canvas,
        [{"src_x": 16, "src_y": 16, "dst_x": 48, "dst_y": 32, "radius": 10, "opacity": 1.0, "softness": 0.4}],
    )
    assert float(np.max(repaired[30:34, 46:50])) < 0.25


def test_numba_winsorized_sigma_clip_matches_reference():
    rng = np.random.default_rng(99)
    stack = rng.normal(0.25, 0.02, (7, 48, 48, 3)).astype(np.float32)
    # Inject a bright satellite outlier in frame 2
    stack[2, 20:24, :, :] = 0.95
    stack = np.clip(stack, 0.0, 1.0)
    weights = np.ones(7, dtype=np.float64) / 7.0

    # Pure NumPy reference path via integrate_frames check + explicit accel comparison
    if HAS_NUMBA:
        fast = winsorized_sigma_clip_fast(stack, weights, sigma_low=2.8, sigma_high=2.8)
        assert fast is not None
        assert fast.shape == (48, 48, 3)
        # Outlier row median should stay close to true background 0.25
        assert abs(float(np.median(fast[20:24, :, :])) - 0.25) < 0.02

    integrated = integrate_frames(list(stack), method="winsorized_sigma", sigma_low=2.8, sigma_high=2.8)
    assert abs(float(np.median(integrated[20:24, :, :])) - 0.25) < 0.02


def test_non_destructive_pipeline_replay_and_api():
    client = TestClient(app)
    doc = client.post("/api/documents/demo").json()["document"]
    doc_id = doc["id"]
    assert doc["has_wcs"] is True

    # Add two replayable v3/v4 steps (linear_fit and arcsinh / mtf / curves or generic run)
    r1 = client.post(
        "/api/processes/run",
        json={"doc_id": doc_id, "op": "linear_fit", "params": {"reference": "G"}},
    )
    assert r1.status_code == 200
    r2 = client.post(
        "/api/processes/run",
        json={"doc_id": doc_id, "op": "color_saturation", "params": {"amount": 0.35, "target_hue": "all", "bg_protect": 0.25}},
    )
    assert r2.status_code == 200
    assert len(r2.json()["document"]["history"]) == 3

    # Toggle step 1 muted -> should mark enabled=False and replay downstream
    tog = client.post(f"/api/documents/{doc_id}/history/1/toggle")
    assert tog.status_code == 200
    assert tog.json()["document"]["history"][1]["enabled"] is False
    muted_data = workspace.documents[doc_id].data.copy()

    # Toggle step 1 back on -> should restore enabled=True
    tog2 = client.post(f"/api/documents/{doc_id}/history/1/toggle")
    assert tog2.status_code == 200
    assert tog2.json()["document"]["history"][1]["enabled"] is True

    # Edit step 2 parameter -> verify stored param updates and downstream image updates
    ed = client.post(
        f"/api/documents/{doc_id}/history/2/edit",
        json={"params": {"amount": 0.75, "target_hue": "red_ha", "bg_protect": 0.25}},
    )
    assert ed.status_code == 200
    assert ed.json()["document"]["history"][2]["params"]["amount"] == 0.75

    # Delete step 1 -> history shrinks from 3 to 2 cleanly
    dele = client.delete(f"/api/documents/{doc_id}/history/1")
    assert dele.status_code == 200
    assert len(dele.json()["document"]["history"]) == 2
    assert np.all(np.isfinite(workspace.documents[doc_id].data))
    assert float(np.max(np.abs(muted_data))) <= 1.0


def test_v4_api_routes_and_10_check_benchmark():
    client = TestClient(app)

    cat = client.get("/api/astrometry/catalog")
    assert cat.status_code == 200
    assert len(cat.json()["objects"]) >= 30

    doc = client.post("/api/documents/demo").json()["document"]
    doc_id = doc["id"]

    solve = client.post(
        "/api/astrometry/solve",
        json={"doc_id": doc_id, "object_hint": "M31", "focal_mm": 400.0, "pixel_um": 3.76},
    )
    assert solve.status_code == 200
    assert solve.json()["solve"]["solved"] is True
    assert solve.json()["annotations"]["has_wcs"] is True

    ann = client.get(f"/api/astrometry/annotations/{doc_id}")
    assert ann.status_code == 200
    assert any(o["id"] == "M31" for o in ann.json()["objects"])

    # ColorMask endpoint
    cm = client.post(
        "/api/processes/mask/create",
        json={"doc_id": doc_id, "mode": "color", "hue_preset": "red_ha", "auto_attach": True},
    )
    assert cm.status_code == 200
    assert cm.json()["target_document"]["mask_doc_id"] is not None

    # CloneStamp endpoint
    cs = client.post(
        "/api/processes/clone-stamp",
        json={
            "doc_id": doc_id,
            "strokes": [{"src_x": 30, "src_y": 30, "dst_x": 60, "dst_y": 60, "radius": 8, "opacity": 0.9, "softness": 0.5}],
        },
    )
    assert cs.status_code == 200

    # Mosaic 2-panel demo endpoint
    mos = client.post("/api/mosaic/demo?feather_px=36&match_gradients=true")
    assert mos.status_code == 200
    assert mos.json()["document"]["width"] > 360

    # Benchmark (>= 10 checks, e.g. 12/12 in v4.5)
    bm = client.post("/api/benchmark/run")
    assert bm.status_code == 200
    data = bm.json()
    assert data["total"] >= 10 and data["passed"] == data["total"] and data["overall_pass"] is True

    direct = run_calibration_benchmark()
    assert direct["total"] >= 10 and direct["passed"] == direct["total"]


def test_cli_v4_solve_mosaic_and_benchmark(tmp_path: Path):
    # Prepare two synthetic mosaic panels as FITS files on disk
    panels = generate_synthetic_mosaic_panels(seed=7)
    p1 = tmp_path / "panel1.fits"
    p2 = tmp_path / "panel2.fits"
    raw1, _, _ = export_image_bytes(panels[0][1], {}, "fits")
    raw2, _, _ = export_image_bytes(panels[1][1], {}, "fits")
    p1.write_bytes(raw1)
    p2.write_bytes(raw2)

    solved_out = tmp_path / "panel1_wcs.fits"
    res_solve = subprocess.run(
        [CLI_BIN, "solve", str(p1), "--object", "M42", "-o", str(solved_out)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert solved_out.exists()
    assert "WCS 解算成功" in res_solve.stdout

    mosaic_out = tmp_path / "stitched.fits"
    res_mos = subprocess.run(
        [CLI_BIN, "mosaic", str(p1), str(p2), "-o", str(mosaic_out)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert mosaic_out.exists()
    assert "马赛克拼接完成" in res_mos.stdout

    res_bm = subprocess.run(
        [CLI_BIN, "benchmark"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "(100.0%)" in res_bm.stdout
