"""Comprehensive tests for AstroLab v2.0 features, WBPP 2.x calibration, recipes, and CLI."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.engine.background import gradient_correction
from backend.engine.color import narrowband_normalization, spcc_calibrate
from backend.engine.denoise_sharpen import recombine_stars, separate_stars
from backend.engine.io_handler import (
    export_image_bytes,
    generate_synthetic_nebula,
    generate_synthetic_stack_dataset,
)
from backend.engine.pipeline import AUTO_PRESETS, execute_recipe
from backend.engine.preprocess import (
    calibrate_light,
    drizzle_integrate,
    integrate_frames,
    local_normalize,
    measure_subframe_quality,
    run_wbpp_pipeline,
)
from backend.engine.stretch import mas_stretch
from backend.main import app
from backend.state import workspace

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLI_BIN = str(PROJECT_ROOT / "astrolab")


def test_wbpp_v2_calibration_and_drizzle():
    ds = generate_synthetic_stack_dataset(width=256, height=192, n_lights=5, seed=11)
    light_items = [(n, arr) for n, arr, _ in ds["lights"]]

    # Quality metrics check
    qual = measure_subframe_quality(light_items[0][1])
    assert qual["star_count"] > 10
    assert 0.0 <= qual["median_eccentricity"] < 0.8
    assert qual["median_fwhm"] > 1.0

    # Dark optimization + pedestal + flat_dark calibration check
    master_bias = np.median(ds["biases"], axis=0)
    master_dark = np.median(ds["darks"], axis=0)
    master_flat = np.median(ds["flats"], axis=0)
    cal0 = calibrate_light(
        light_items[0][1],
        master_bias=master_bias,
        master_dark=master_dark,
        master_flat=master_flat,
        master_flat_dark=master_bias,
        dark_optimization=True,
        pedestal=0.0,
    )
    cal = calibrate_light(
        light_items[0][1],
        master_bias=master_bias,
        master_dark=master_dark,
        master_flat=master_flat,
        master_flat_dark=master_bias,
        dark_optimization=True,
        pedestal=0.005,
    )
    assert float(np.median(cal) - np.median(cal0)) >= 0.0045

    # Local normalization + FastIntegration
    ln = local_normalize(light_items[1][1], light_items[0][1], scale_px=32)
    assert ln.shape == light_items[0][1].shape
    fast = integrate_frames([arr for _, arr in light_items], method="fast")
    assert fast.shape == light_items[0][1].shape

    # Full WBPP 2.x with 2x Drizzle + LocalNorm + Quality weights
    master_2x, diag = run_wbpp_pipeline(
        light_items=light_items,
        darks=ds["darks"],
        flats=ds["flats"],
        flat_darks=ds["biases"],
        biases=ds["biases"],
        dark_optimization=True,
        pedestal=0.002,
        do_local_norm=True,
        drizzle_scale=2,
        use_quality_weights=True,
    )
    assert master_2x.shape == (192 * 2, 256 * 2, 3)
    assert all("eccentricity" in d and "weight" in d for d in diag)

    # Standalone drizzle_integrate check
    dz = drizzle_integrate([light_items[0][1], light_items[1][1]], scale=2)
    assert dz.shape == (192 * 2, 256 * 2, 3)


def test_modern_19_processes():
    neb, _ = generate_synthetic_nebula(240, 180, seed=21)

    # GradientCorrection
    gc_out, bg_model = gradient_correction(neb, scale=4.0, smoothness=0.6, structure_protection=0.8)
    assert gc_out.shape == neb.shape
    assert bg_model.shape == neb.shape

    # SPCC
    spcc_out, info = spcc_calibrate(gc_out, white_ref="G2V", sensor_profile="generic_osc")
    assert spcc_out.shape == neb.shape
    assert info["stars_used"] > 0
    assert len(info["gains"]) == 3

    # NarrowbandNormalization (SHO, HOO, Foraxx)
    for pal in ("SHO", "HOO", "Foraxx"):
        nbn_out = narrowband_normalization(gc_out, palette=pal)
        assert nbn_out.shape == neb.shape

    # MultiscaleAdaptiveStretch
    mas_out = mas_stretch(spcc_out, target_bg=0.20, aggressiveness=0.65)
    assert 0.10 <= float(np.median(mas_out)) <= 0.38

    # 32-bit Star/Nebula Separation & Exact Screen Recombination
    starless, stars = separate_stars(mas_out, sensitivity=3.5, halo_radius=3)
    assert starless.shape == mas_out.shape
    assert stars.shape == mas_out.shape
    recomb = recombine_stars(starless, stars, star_strength=1.0)
    assert np.allclose(recomb, mas_out, atol=2e-3)


def test_recipe_and_v2_api():
    workspace.documents.clear()
    client = TestClient(app)

    r_demo = client.post("/api/documents/demo")
    assert r_demo.status_code == 200
    doc_id = r_demo.json()["document"]["id"]

    # Quality endpoint
    q_res = client.get(f"/api/documents/{doc_id}/quality")
    assert q_res.status_code == 200
    assert q_res.json()["quality"]["star_count"] > 10

    # New v2 processes
    assert client.post("/api/processes/gradient-correction", json={"doc_id": doc_id}).status_code == 200
    sp_res = client.post("/api/processes/spcc", json={"doc_id": doc_id, "white_ref": "G2V"})
    assert sp_res.status_code == 200
    assert "calibration" in sp_res.json()
    assert client.post("/api/processes/mas", json={"doc_id": doc_id}).status_code == 200
    assert client.post("/api/processes/nbn", json={"doc_id": doc_id, "palette": "Foraxx"}).status_code == 200

    # Export recipe from history
    recipe = client.get(f"/api/documents/{doc_id}/recipe").json()
    assert len(recipe["steps"]) == 4

    # Star separation + recombine
    sep_res = client.post("/api/processes/star-separate", json={"doc_id": doc_id}).json()
    sl_id, st_id = [d["id"] for d in sep_res["created_documents"]]
    rec_res = client.post(
        "/api/processes/star-recombine",
        json={"starless_doc_id": sl_id, "stars_doc_id": st_id, "star_strength": 1.0},
    )
    assert rec_res.status_code == 200

    # 1-Click Auto Pipeline & Recipe Run
    doc2_id = client.post("/api/documents/demo").json()["document"]["id"]
    auto_res = client.post("/api/processes/auto-pipeline", json={"doc_id": doc2_id, "preset": "broadband_nebula"})
    assert auto_res.status_code == 200
    assert len(auto_res.json()["document"]["history"]) >= 6

    doc3_id = client.post("/api/documents/demo").json()["document"]["id"]
    rep_res = client.post("/api/processes/recipe/run", json={"doc_id": doc3_id, "steps": recipe["steps"]})
    assert rep_res.status_code == 200

    # Direct recipe engine
    neb, _ = generate_synthetic_nebula(160, 120, seed=31)
    out, log = execute_recipe(neb, AUTO_PRESETS["galaxy_detail"]["steps"])
    assert out.shape == neb.shape
    assert len(log) == len(AUTO_PRESETS["galaxy_detail"]["steps"])


def test_cli_batch_commands(tmp_path: Path):
    raw_dir = tmp_path / "lights"
    raw_dir.mkdir()
    cal_dir = tmp_path / "darks"
    cal_dir.mkdir()

    ds = generate_synthetic_stack_dataset(width=200, height=150, n_lights=4, seed=9)
    for fname, arr, _ in ds["lights"]:
        raw, _, _ = export_image_bytes(arr, {"OBJECT": "Test"}, "fits")
        (raw_dir / fname).write_bytes(raw)
    for idx, d_arr in enumerate(ds["darks"]):
        raw, _, _ = export_image_bytes(d_arr, {}, "fits")
        (cal_dir / f"Dark_{idx}.fits").write_bytes(raw)

    # 1. info
    res_info = subprocess.run([CLI_BIN, "info", str(raw_dir / "Light_01.fits")], capture_output=True, text=True, check=True)
    assert "FWHM=" in res_info.stdout

    # 2. inspect -> csv
    csv_out = tmp_path / "inspect.csv"
    subprocess.run([CLI_BIN, "inspect", str(raw_dir), "-o", str(csv_out)], capture_output=True, text=True, check=True)
    assert csv_out.exists() and len(csv_out.read_text().splitlines()) == 5

    # 3. stack (WBPP 2.x with local-norm & dark-opt)
    master_out = tmp_path / "master.fits"
    subprocess.run(
        [
            CLI_BIN,
            "stack",
            "--lights", str(raw_dir),
            "--darks", str(cal_dir),
            "--dark-opt",
            "--local-norm",
            "-o", str(master_out),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert master_out.exists()

    # 4. auto batch
    auto_dir = tmp_path / "auto_out"
    subprocess.run(
        [CLI_BIN, "auto", str(master_out), "--preset", "broadband_nebula", "-o", str(auto_dir), "--format", "tiff16"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert (auto_dir / "master.tiff").exists()

    # 5. process --recipe batch
    recipe_file = tmp_path / "recipe.json"
    recipe_file.write_text(
        json.dumps({"steps": [{"op": "gradient_correction", "params": {}}, {"op": "mas", "params": {}}]}),
        encoding="utf-8",
    )
    proc_dir = tmp_path / "proc_out"
    subprocess.run(
        [CLI_BIN, "process", str(raw_dir), "--recipe", str(recipe_file), "-o", str(proc_dir), "--format", "png"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert len(list(proc_dir.glob("*.png"))) == 4

    # 6. convert --to png --stf
    conv_dir = tmp_path / "conv_out"
    subprocess.run(
        [CLI_BIN, "convert", str(master_out), "--to", "png", "--stf", "-o", str(conv_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert (conv_dir / "master.png").exists()
