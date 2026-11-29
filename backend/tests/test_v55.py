"""Tests for AstroLab v5.5: HDRComposition, CometAlignment, DynamicAlignment, DeBanding,
LinearDefectDetection, ExponentialTransformation, GAME mask, Zoom Histogram,
WCS Angular Ruler, Disk-Backed mmap History Cache, and 20-Check Benchmark.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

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
from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.io_handler import export_image_bytes, generate_synthetic_nebula
from backend.engine.mask import create_game_mask
from backend.engine.stretch import exponential_transformation
from backend.main import app
from backend.registry import list_catalog, run_registered_process
from backend.state import workspace

CLI_BIN = str(Path(__file__).resolve().parents[2] / "astrolab")


def test_hdr_composition_and_comet_alignment():
    long_exp, short_exp, true_norm = generate_synthetic_hdr_pair()
    assert float(np.mean(long_exp >= 0.999)) > 0.002
    hdr_out, hdr_info = hdr_composition([long_exp, short_exp], exposures=[300.0, 75.0])
    assert hdr_info["dynamic_range_gain"] > 2.0
    mae = float(np.mean(np.abs(hdr_out - true_norm)))
    assert mae < 0.025

    frames, pos, static_truth = generate_synthetic_comet_sequence()
    res = comet_alignment(frames, start_xy=pos[0], end_xy=pos[-1], star_subtract=True)
    assert res["n_frames"] == 5
    assert float(np.percentile(np.abs(res["stars_only"] - static_truth), 99.8)) < 0.12
    c0x, c0y = int(round(pos[0][0])), int(round(pos[0][1]))
    c_patch = res["comet_only"][c0y - 3 : c0y + 4, c0x - 3 : c0x + 4]
    assert float(np.max(c_patch) - np.median(res["comet_only"])) > 0.35
    assert res["combined"].shape == static_truth.shape


def test_dynamic_align_deband_linear_defect_exp_transform_and_game():
    neb, _ = generate_synthetic_nebula(220, 160, seed=17)

    # DynamicAlignment across similarity, affine, homography, tps
    m = cv2.getRotationMatrix2D((110.0, 80.0), 10.0, 1.04)
    m[0, 2] += 9.0
    m[1, 2] -= 6.0
    src_pts = np.array([[40.0, 35.0], [180.0, 35.0], [45.0, 125.0], [175.0, 125.0]], dtype=np.float64)
    dst_pts = src_pts @ m[:, :2].T + m[:, 2]
    warped = cv2.warpAffine(neb, cv2.invertAffineTransform(m), (220, 160), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    for mode in ("similarity", "affine", "homography", "tps"):
        al, info = dynamic_alignment(warped, neb, dst_pts.tolist(), src_pts.tolist(), mode=mode)
        assert al.shape == neb.shape
        assert info["rms_px"] < 0.35

    # DeBanding + LinearDefectDetection
    rng = np.random.default_rng(77)
    banded = np.clip(neb + rng.uniform(-0.03, 0.03, (160, 1, 1)).astype(np.float32), 0.0, 1.0)
    debanded, db_info = debanding_reduction(banded, amount=0.95, direction="horizontal")
    assert db_info["banding_rms_after"] < db_info["banding_rms_before"] * 0.35

    defected = debanded.copy()
    defected[:, [30, 95, 160], :] = 0.01
    defected[70, :, :] = 0.92
    dmap = detect_linear_defects(defected, sigma_threshold=4.0, orientation="both")
    assert 30 in dmap["defect_cols"] and 95 in dmap["defect_cols"] and 70 in dmap["defect_rows"]
    repaired = apply_defect_map(defected, dmap["defect_cols"], dmap["defect_rows"])
    assert float(np.mean(np.abs(repaired[:, [30, 95, 160], :] - debanded[:, [30, 95, 160], :]))) < 0.02

    # ExponentialTransformation PIP & SMI
    pip_out = exponential_transformation(neb, mode="pip", order=2.0, lightness_mask=True)
    smi_out = exponential_transformation(neb, mode="smi", order=2.0, lightness_mask=True)
    assert float(np.median(pip_out)) > float(np.median(neb))
    assert float(np.median(smi_out)) > float(np.median(neb))

    # GAME mask
    gm = create_game_mask(
        (160, 220),
        [{"cx": 0.5, "cy": 0.5, "rx": 0.25, "ry": 0.20, "angle_deg": 25.0, "feather": 0.3}],
        mode="gradient",
        data=neb,
    )
    assert gm.shape == (160, 220)
    assert float(gm[80, 110]) > 0.90
    assert float(gm[0, 0]) < 0.05

    # Registry entries
    ids = {item["id"] for item in list_catalog()}
    assert {"debanding", "linear_defect", "exp_transform"}.issubset(ids)
    out_reg, _ = run_registered_process("exp_transform", neb, {"mode": "smi", "order": 1.6})
    assert out_reg.shape == neb.shape


def test_disk_backed_mmap_history_cache_and_cleanup():
    workspace.documents.clear()
    orig_thr = workspace.mmap_threshold_bytes
    workspace.mmap_threshold_bytes = 1024  # force mmap offloading for small test arrays
    try:
        neb, _ = generate_synthetic_nebula(128, 96, seed=11)
        doc = workspace.create_document("mmap_unit.fits", neb.copy())
        doc.push_history("scnr_step", {}, np.clip(neb * 0.85, 0.0, 1.0), op="scnr")
        assert doc.history[0].is_mmapped is True
        mmap_path = doc.history[0]._mmap_path
        assert mmap_path is not None and mmap_path.exists()
        assert float(np.max(np.abs(doc.history[0].data - neb))) == 0.0

        stats = workspace.cache_stats()
        assert stats["mmap_entries"] >= 1 and stats["mmap_bytes"] > 0

        assert doc.undo() is True
        assert float(np.max(np.abs(doc.data - neb))) == 0.0

        workspace.delete_doc(doc.id)
        assert not mmap_path.exists()
    finally:
        workspace.mmap_threshold_bytes = orig_thr
        workspace.documents.clear()


def test_v55_api_routes_20_check_benchmark_and_cli(tmp_path: Path):
    workspace.documents.clear()
    client = TestClient(app)

    # HDR Demo
    hdr_res = client.post("/api/hdr/demo")
    assert hdr_res.status_code == 200
    assert hdr_res.json()["hdr_info"]["dynamic_range_gain"] > 2.0
    src_ids = [s["id"] for s in hdr_res.json()["source_docs"]]
    comp_res = client.post("/api/hdr/compose", json={"doc_ids": src_ids})
    assert comp_res.status_code == 200

    # Comet Demo
    cmt_res = client.post("/api/comet/demo")
    assert cmt_res.status_code == 200
    assert cmt_res.json()["comet_info"]["n_frames"] == 5

    # Demo Nebula -> GAME mask, Zoom Histogram, WCS Measure, Generic v5.5 processes, Cache stats
    doc_id = client.post("/api/documents/demo").json()["document"]["id"]
    zh = client.get(f"/api/documents/{doc_id}/histogram?x_min=0.0&x_max=0.25")
    assert zh.status_code == 200
    assert zh.json()["x_max"] == 0.25

    gm = client.post(
        "/api/processes/mask/create",
        json={
            "doc_id": doc_id,
            "mode": "game",
            "game_mode": "gradient",
            "ellipses": [{"cx": 0.5, "cy": 0.5, "rx": 0.3, "ry": 0.25, "angle_deg": 15.0}],
        },
    )
    assert gm.status_code == 200
    assert gm.json()["target_document"]["mask_doc_id"] is not None

    meas = client.post("/api/astrometry/measure", json={"doc_id": doc_id, "x1": 200.0, "y1": 200.0, "x2": 300.0, "y2": 200.0})
    assert meas.status_code == 200
    assert meas.json()["has_wcs"] is True
    assert meas.json()["arcmin"] > 1.0

    for op in ("debanding", "linear_defect", "exp_transform"):
        r = client.post("/api/processes/run", json={"doc_id": doc_id, "op": op, "params": {}})
        assert r.status_code == 200

    # Dynamic alignment endpoint
    dup_id = client.post(f"/api/documents/{doc_id}/duplicate").json()["document"]["id"]
    dyn = client.post(
        "/api/align/dynamic",
        json={
            "target_doc_id": dup_id,
            "reference_doc_id": doc_id,
            "src_points": [[50, 50], [300, 50], [175, 250], [300, 250]],
            "dst_points": [[50, 50], [300, 50], [175, 250], [300, 250]],
            "mode": "similarity",
        },
    )
    assert dyn.status_code == 200
    assert dyn.json()["align_info"]["rms_px"] < 0.1

    cache = client.get("/api/system/cache")
    assert cache.status_code == 200 and "mmap_entries" in cache.json()

    # 20+ check Benchmark API + Direct + CLI
    bm = client.post("/api/benchmark/run")
    assert bm.status_code == 200
    assert bm.json()["total"] >= 20 and bm.json()["passed"] == bm.json()["total"]

    direct = run_calibration_benchmark()
    assert direct["total"] >= 20 and direct["passed"] == direct["total"]

    res_bm = subprocess.run([CLI_BIN, "benchmark"], capture_output=True, text=True, check=True)
    assert f"{direct['passed']}/{direct['total']}" in res_bm.stdout

    # CLI hdr, comet, deband smoke tests
    long_exp, short_exp, _ = generate_synthetic_hdr_pair()
    hl = tmp_path / "long.fits"
    hs = tmp_path / "short.fits"
    ho = tmp_path / "hdr.fits"
    hl.write_bytes(export_image_bytes(long_exp, {}, "fits")[0])
    hs.write_bytes(export_image_bytes(short_exp, {}, "fits")[0])
    subprocess.run([CLI_BIN, "hdr", str(hl), str(hs), "-o", str(ho)], check=True, capture_output=True, text=True)
    assert ho.exists()

    c_frames, c_pos, _ = generate_synthetic_comet_sequence(n_frames=4, width=160, height=120)
    c_paths = []
    for name, arr in c_frames:
        cp = tmp_path / name
        cp.write_bytes(export_image_bytes(arr, {}, "fits")[0])
        c_paths.append(str(cp))
    co = tmp_path / "comet_out.fits"
    subprocess.run(
        [CLI_BIN, "comet", *c_paths, "--start", f"{c_pos[0][0]},{c_pos[0][1]}", "--end", f"{c_pos[-1][0]},{c_pos[-1][1]}", "-o", str(co)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert co.exists()

    do = tmp_path / "debanded.fits"
    subprocess.run([CLI_BIN, "deband", str(hl), "-o", str(do)], check=True, capture_output=True, text=True)
    assert do.exists()
