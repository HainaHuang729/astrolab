"""Comprehensive tests for AstroLab v4.5: WBPP Filter Grouping, CFA Drizzle, 6 New PixInsight Tools, Mask Snapshot Replay, Project Persistence, Batch Container, and 12-Check Benchmark."""

from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from backend.engine.astrometry import detect_external_solvers, match_catalog_stars_for_spcc
from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.color import (
    channel_match,
    correct_magenta_stars,
    dark_structure_enhance,
    spcc_calibrate,
)
from backend.engine.denoise_sharpen import (
    acdnr_denoise,
    morphological_transform,
    noise_evaluation,
)
from backend.engine.io_handler import export_image_bytes, generate_synthetic_nebula
from backend.engine.preprocess import cfa_drizzle_integrate, run_wbpp_grouped_pipeline
from backend.engine.project import load_project_bytes, save_project_bytes
from backend.main import app
from backend.registry import list_catalog
from backend.state import workspace

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLI_BIN = str(PROJECT_ROOT / "astrolab")


def test_six_new_pixinsight_algorithms_and_noise_eval():
    neb, hdr = generate_synthetic_nebula(200, 160, seed=31)

    # 1. ChannelMatch sub-pixel auto-align
    h, w = neb.shape[:2]
    shifted = neb.copy()
    shifted[..., 0] = cv2.warpAffine(
        neb[..., 0], np.array([[1.0, 0.0, 2.0], [0.0, 1.0, -1.5]], dtype=np.float32), (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT
    )
    err_before = float(np.mean(np.abs(shifted[10:-10, 10:-10] - neb[10:-10, 10:-10])))
    aligned, info = channel_match(shifted, auto_align=True)
    err_after = float(np.mean(np.abs(aligned[10:-10, 10:-10] - neb[10:-10, 10:-10])))
    assert err_after < err_before * 0.4
    assert abs(info["r_shift"][0] + 2.0) < 0.35

    # 2. CorrectMagentaStars reduces magenta halo cast
    mag_test = np.full((64, 64, 3), 0.1, dtype=np.float32)
    mag_test[24:40, 24:40] = [0.9, 0.25, 0.9]
    de_mag = correct_magenta_stars(mag_test, amount=1.0)
    # Luminance/green channel should no longer sit way below R/B
    assert float(de_mag[32, 32, 1]) > float(mag_test[32, 32, 1]) or float(de_mag[32, 32, 0]) < float(mag_test[32, 32, 0])

    # 3. DarkStructureEnhance deepens dark lanes while leaving bright peaks intact
    dse = dark_structure_enhance(neb, n_layers=5, amount=0.6)
    assert dse.shape == neb.shape
    assert np.all(np.isfinite(dse))

    # 4. MorphologicalTransformation erosion slightly compacts stars
    morphed = morphological_transform(neb, operator="erosion", radius=2, amount=0.6, iterations=1)
    assert float(np.mean(morphed)) <= float(np.mean(neb))

    # 5. ACDNR reduces high-frequency Gaussian noise
    rng = np.random.default_rng(123)
    noisy = np.clip(neb + rng.normal(0.0, 0.03, neb.shape), 0.0, 1.0).astype(np.float32)
    ne_noisy = noise_evaluation(noisy)
    acdnr_out = acdnr_denoise(noisy, lum_sigma=1.8, lum_amount=0.7, chrom_sigma=2.5, chrom_amount=0.8)
    ne_clean = noise_evaluation(acdnr_out)
    assert ne_clean["sigma_lum"] < ne_noisy["sigma_lum"] * 0.75
    assert ne_clean["snr_db"] > ne_noisy["snr_db"]

    # 6. Catalog-assisted SPCC & solver detection
    matches = match_catalog_stars_for_spcc(neb, hdr)
    spcc_out, spcc_meta = spcc_calibrate(neb, header=hdr)
    assert spcc_out.shape == neb.shape
    assert "gains" in spcc_meta
    if len(matches) >= 2:
        assert spcc_meta.get("catalog_matched_stars", 0) >= 2
    solvers = detect_external_solvers()
    assert "astap" in solvers and "solve_field" in solvers


def test_cfa_drizzle_and_grouped_wbpp_pipeline():
    neb, _ = generate_synthetic_nebula(160, 140, seed=55)
    # 4 sub-pixel dithered Bayer RGGB frames -> 2x CFA Drizzle
    cfa_frames = []
    mats = []
    for dx_s, dy_s in [(0.0, 0.0), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5)]:
        m_back = np.array([[1.0, 0.0, -dx_s], [0.0, 1.0, -dy_s]], dtype=np.float32)
        sh = cv2.warpAffine(neb, m_back, (160, 140), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        cfa = np.empty((140, 160), dtype=np.float32)
        cfa[0::2, 0::2] = sh[0::2, 0::2, 0]
        cfa[0::2, 1::2] = sh[0::2, 1::2, 1]
        cfa[1::2, 0::2] = sh[1::2, 0::2, 1]
        cfa[1::2, 1::2] = sh[1::2, 1::2, 2]
        cfa_frames.append(cfa)
        mats.append(np.array([[1.0, 0.0, dx_s], [0.0, 1.0, dy_s]], dtype=np.float32))

    cfa_res = cfa_drizzle_integrate(cfa_frames, mats, pattern="RGGB", scale=2)
    assert cfa_res.shape == (280, 320, 3)
    truth = cv2.resize(neb, (320, 280), interpolation=cv2.INTER_CUBIC)
    assert float(np.mean(np.abs(cfa_res[6:-6, 6:-6] - truth[6:-6, 6:-6]))) < 0.03

    # Multi-filter grouped WBPP (Ha + OIII auto-grouping with matching Flats & EXPTIME Darks)
    lum = (0.2126 * neb[..., 0] + 0.7152 * neb[..., 1] + 0.0722 * neb[..., 2]).astype(np.float32)
    flat_ha = np.full_like(lum, 0.8)
    flat_oiii = np.full_like(lum, 0.65)
    dark_300 = np.full_like(lum, 0.005)
    light_entries = [
        ("L_Ha_1.fits", np.clip(lum * 0.8 + 0.005, 0, 1), {"FILTER": "Ha", "EXPTIME": "300"}),
        ("L_Ha_2.fits", np.clip(lum * 0.8 + 0.005, 0, 1), {"FILTER": "Ha", "EXPTIME": "300"}),
        ("L_O3_1.fits", np.clip(lum * 0.65 + 0.005, 0, 1), {"FILTER": "OIII", "EXPTIME": "300"}),
        ("L_O3_2.fits", np.clip(lum * 0.65 + 0.005, 0, 1), {"FILTER": "OIII", "EXPTIME": "300"}),
    ]
    groups = run_wbpp_grouped_pipeline(
        light_entries=light_entries,
        dark_entries=[("D_300.fits", dark_300, {"EXPTIME": "300"})],
        flat_entries=[
            ("F_Ha.fits", flat_ha, {"FILTER": "Ha"}),
            ("F_O3.fits", flat_oiii, {"FILTER": "OIII"}),
        ],
        do_cosmetic=False,
        do_align=True,
    )
    assert "HA" in groups and "OIII" in groups
    assert groups["HA"][0].shape == lum.shape
    assert groups["OIII"][1][0]["filter"] == "OIII"


def test_mask_snapshot_replay_and_astrolab_project_roundtrip():
    workspace.documents.clear()
    client = TestClient(app)

    # Catalog must include all v4.5 ops + clone_stamp/pixelmath/stf_bake
    ids = {item["id"] for item in list_catalog()}
    for required in (
        "channel_match",
        "correct_magenta_stars",
        "dark_structure_enhance",
        "morphological_transform",
        "acdnr",
        "clone_stamp",
        "pixelmath",
        "stf_bake",
    ):
        assert required in ids

    doc = client.post("/api/documents/demo").json()["document"]
    doc_id = doc["id"]

    # Attach a StarMask and run ColorSaturation masked, then CloneStamp, then toggle mute & project save/load
    mk = client.post(
        "/api/processes/mask/create",
        json={"doc_id": doc_id, "mode": "star", "threshold_sigma": 4.0, "auto_attach": True},
    )
    assert mk.status_code == 200

    r_sat = client.post(
        "/api/processes/run",
        json={"doc_id": doc_id, "op": "color_saturation", "params": {"amount": 0.6, "target_hue": "red_ha"}},
    )
    assert r_sat.status_code == 200
    assert workspace.get_doc(doc_id).history[1].mask_snapshot is not None

    r_cs = client.post(
        "/api/processes/clone-stamp",
        json={
            "doc_id": doc_id,
            "strokes": [{"src_x": 20, "src_y": 20, "dst_x": 40, "dst_y": 40, "radius": 8, "opacity": 0.8, "softness": 0.5}],
        },
    )
    assert r_cs.status_code == 200

    # Save .astrolab archive via HTTP and reload into workspace
    save_res = client.get(f"/api/documents/{doc_id}/project/save")
    assert save_res.status_code == 200
    proj_bytes = save_res.content

    orig_data = workspace.get_doc(doc_id).data.copy()
    direct_doc = load_project_bytes(proj_bytes, workspace)
    assert float(np.max(np.abs(direct_doc.data - orig_data))) < 1e-5
    assert len(direct_doc.history) == 3

    load_res = client.post(
        "/api/documents/project/load",
        files={"file": ("test.astrolab", proj_bytes, "application/octet-stream")},
    )
    assert load_res.status_code == 200
    assert len(load_res.json()["document"]["history"]) == 3

    # Quality endpoint should include noise_evaluation metrics
    q_res = client.get(f"/api/documents/{doc_id}/quality")
    assert q_res.status_code == 200
    assert "sigma_lum" in q_res.json()["quality"] and "snr_db" in q_res.json()["quality"]

    # Batch container apply across two open documents
    d2_id = client.post("/api/documents/demo").json()["document"]["id"]
    batch_res = client.post(
        "/api/batch/apply",
        json={
            "doc_ids": [doc_id, d2_id],
            "steps": [{"op": "acdnr", "label": "ACDNR 降噪", "params": {"lum_amount": 0.4, "chrom_amount": 0.6}}],
        },
    )
    assert batch_res.status_code == 200
    assert batch_res.json()["processed_count"] == 2

    # Suppress unused import lint on save_project_bytes
    assert len(save_project_bytes(direct_doc)) > 100


def test_benchmark_12_checks_and_cli(tmp_path: Path):
    bm = run_calibration_benchmark()
    assert bm["total"] >= 12
    assert bm["passed"] == bm["total"]
    assert bm["overall_pass"] is True

    res_bm = subprocess.run([CLI_BIN, "benchmark"], capture_output=True, text=True, check=True)
    assert "(100.0%)" in res_bm.stdout

    # CLI channel_match run smoke test
    neb, hdr = generate_synthetic_nebula(128, 128, seed=14)
    in_p = tmp_path / "cm_in.fits"
    out_p = tmp_path / "cm_out.fits"
    raw, _, _ = export_image_bytes(neb, hdr, "fits")
    in_p.write_bytes(raw)
    subprocess.run(
        [CLI_BIN, "run", "channel_match", str(in_p), "-p", "auto_align=true", "-o", str(out_p)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out_p.exists()
