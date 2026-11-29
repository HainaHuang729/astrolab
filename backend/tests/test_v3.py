"""Comprehensive tests for AstroLab v3.0: Roadmap, Standardized Registry, 8 new tools, Live Preview, Benchmark, and CLI."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.color import color_saturation, linear_fit
from backend.engine.denoise_sharpen import (
    dynamic_psf_deconvolution,
    mmt_denoise,
    tgv_denoise,
    unsharp_mask,
)
from backend.engine.geometry import geometry_transform
from backend.engine.io_handler import export_image_bytes, generate_synthetic_nebula
from backend.engine.stretch import masked_stretch
from backend.main import app
from backend.registry import list_catalog, run_registered_process
from backend.state import workspace

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLI_BIN = str(PROJECT_ROOT / "astrolab")


def test_roadmap_exists_and_complete():
    rm = (PROJECT_ROOT / "ROADMAP.md").read_text(encoding="utf-8")
    for ver in ("v1.0", "v2.0", "v3.0", "v4.0", "v5.0"):
        assert ver in rm


def test_v3_new_algorithms():
    neb, _ = generate_synthetic_nebula(200, 160, seed=40)

    # Geometry: crop + 90-deg rotate + 2x binning
    g_out = geometry_transform(
        neb, crop_x=0.1, crop_y=0.1, crop_w=0.8, crop_h=0.8, rotate_deg=90.0, bin_factor=2
    )
    assert g_out.shape == (80, 64, 3)

    # LinearFit: skewed channel should align to reference channel
    skewed = neb.copy()
    skewed[..., 2] = np.clip(skewed[..., 2] * 1.6 + 0.08, 0.0, 1.0)
    lf_out = linear_fit(skewed, reference="G")
    assert abs(float(np.median(lf_out[..., 2])) - float(np.median(lf_out[..., 1]))) < 0.005

    # ColorSaturation
    cs_out = color_saturation(neb, amount=0.5, target_hue="red_ha", bg_protect=0.25)
    assert cs_out.shape == neb.shape

    # MaskedStretch
    ms_out = masked_stretch(neb, target_bg=0.14, iterations=10)
    assert float(np.median(ms_out)) > float(np.median(neb)) * 2.0

    # MMT + TGV + UnsharpMask + DynamicPSF Deconv
    rng = np.random.default_rng(88)
    noisy = np.clip(neb + rng.normal(0, 0.02, neb.shape), 0, 1).astype(np.float32)
    mmt_out = mmt_denoise(noisy, n_layers=4, sigma_scale=2.5, amount=0.7)
    assert float(np.std(mmt_out)) < float(np.std(noisy))
    tgv_out = tgv_denoise(mmt_out, strength=0.03)
    assert tgv_out.shape == neb.shape
    usm_out = unsharp_mask(neb, sigma=1.8, amount=0.4)
    assert usm_out.shape == neb.shape
    dyn_out, psf_info = dynamic_psf_deconvolution(neb, iterations=6)
    assert dyn_out.shape == neb.shape and psf_info["star_count"] > 0


def test_registry_live_preview_and_benchmark_api():
    catalog = list_catalog()
    ids = {item["id"] for item in catalog}
    for required in (
        "geometry",
        "linear_fit",
        "color_saturation",
        "masked_stretch",
        "mmt",
        "tgv_denoise",
        "unsharp_mask",
        "dynamic_psf_deconv",
        "gradient_correction",
        "spcc",
        "nbn",
        "mas",
    ):
        assert required in ids

    neb, _ = generate_synthetic_nebula(160, 120, seed=13)
    out, _ = run_registered_process("mmt", neb, {"amount": "0.5", "n_layers": "3"})
    assert out.shape == neb.shape

    workspace.documents.clear()
    client = TestClient(app)
    assert client.get("/api/processes/catalog").status_code == 200

    doc_id = client.post("/api/documents/demo").json()["document"]["id"]

    # Non-destructive live preview must return PNG and NOT change history_index
    prev_res = client.post(
        "/api/processes/preview",
        json={"doc_id": doc_id, "op": "color_saturation", "params": {"amount": 0.6}},
    )
    assert prev_res.status_code == 200
    assert prev_res.headers["content-type"] == "image/png"
    assert client.get(f"/api/documents/{doc_id}").json()["document"]["history_index"] == 0

    # Generic run must commit to history
    run_res = client.post(
        "/api/processes/run",
        json={"doc_id": doc_id, "op": "mmt", "params": {"n_layers": 3, "amount": 0.5}},
    )
    assert run_res.status_code == 200
    assert run_res.json()["document"]["history_index"] == 1

    # DynamicPSF probe
    psf_res = client.post("/api/processes/dynamic-psf", json={"doc_id": doc_id})
    assert psf_res.status_code == 200
    assert psf_res.json()["psf"]["star_count"] > 5

    # Benchmark endpoint
    bm_res = client.post("/api/benchmark/run")
    assert bm_res.status_code == 200
    bm_json = bm_res.json()
    assert bm_json["overall_pass"] is True
    assert bm_json["passed"] == bm_json["total"] >= 8


def test_calibration_benchmark_direct():
    res = run_calibration_benchmark()
    assert res["overall_pass"] is True
    assert res["passed"] == res["total"] >= 8


def test_v3_cli_commands(tmp_path: Path):
    neb, hdr = generate_synthetic_nebula(160, 120, seed=19)
    in_file = tmp_path / "sample.fits"
    raw, _, _ = export_image_bytes(neb, hdr, "fits")
    in_file.write_bytes(raw)

    # list-ops
    res_ops = subprocess.run([CLI_BIN, "list-ops"], capture_output=True, text=True, check=True)
    assert "dynamic_psf_deconv" in res_ops.stdout
    assert "masked_stretch" in res_ops.stdout

    # run generic op with -p overrides
    out_file = tmp_path / "out_mmt.tiff"
    subprocess.run(
        [
            CLI_BIN,
            "run",
            "mmt",
            str(in_file),
            "-p", "n_layers=3",
            "-p", "amount=0.5",
            "-o", str(out_file),
            "--format", "tiff16",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out_file.exists()

    # benchmark CLI
    bm_json = tmp_path / "bm.json"
    res_bm = subprocess.run(
        [CLI_BIN, "benchmark", "-o", str(bm_json)],
        capture_output=True,
        text=True,
        check=True,
    )
    bm_report = json.loads(bm_json.read_text())
    assert f"{bm_report['passed']}/{bm_report['total']}" in res_bm.stdout
    assert bm_report["overall_pass"] is True
