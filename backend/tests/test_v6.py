"""Tests for AstroLab v6.0: Optical Aberration Inspector 3x3, FWHM/Tilt Heatmap,
Smart Advisor, Local ONNX/CoreML Tiled Inference, 22-Check Benchmark & CLI.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.engine.ai_onnx import (
    MODEL_DIR,
    build_minimal_onnx_test_model,
    get_onnx_runtime_info,
    run_ai_task,
    run_onnx_tiled,
    tiled_blend_apply,
)
from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.diagnostics import (
    aberration_inspector,
    render_tilt_heatmap_png,
    smart_advisor_diagnose,
)
from backend.engine.io_handler import export_image_bytes, generate_synthetic_nebula
from backend.main import app
from backend.state import workspace

CLI_BIN = str(Path(__file__).resolve().parents[2] / "astrolab")


def test_aberration_inspector_tilt_heatmap_and_smart_advisor():
    # Controlled starfield with deliberate TR corner defocus (sigma=3.2 vs 1.3 elsewhere)
    ab_test = np.full((240, 320, 3), 0.04, dtype=np.float32)
    yy, xx = np.mgrid[0:240, 0:320].astype(np.float32)
    for (sx, sy, sig) in [
        (36, 36, 1.3), (52, 52, 1.3), (160, 120, 1.3),
        (36, 204, 1.3), (56, 190, 1.3),
        (270, 204, 1.3), (288, 186, 1.3),
        (272, 36, 3.2), (290, 52, 3.2),
    ]:
        g = 0.65 * np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2.0 * sig * sig))
        ab_test += g[..., np.newaxis]
    ab_test = np.clip(ab_test, 0.0, 1.0)

    mosaic, info = aberration_inspector(ab_test, tile_size=80, border_px=3)
    assert mosaic.shape == (80 * 3 + 6, 80 * 3 + 6, 3)
    assert info["worst_corner"] == "TR"
    assert info["corner_tilt_pct"] > 15.0

    png_bytes, hm_meta = render_tilt_heatmap_png(ab_test)
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    assert hm_meta["star_count"] >= 6

    neb, hdr = generate_synthetic_nebula(240, 180, seed=14)
    adv = smart_advisor_diagnose(neb, hdr)
    assert 30 <= adv["overall_score"] <= 100
    assert adv["is_linear"] is True
    assert len(adv["findings"]) >= 3
    assert len(adv["recommended_pipeline"]) >= 1


def test_onnx_coreml_tiled_inference_and_builtin_ai():
    rt = get_onnx_runtime_info()
    assert rt["available"] is True

    neb, _ = generate_synthetic_nebula(160, 120, seed=21)
    # Identity tiled_blend_apply must reconstruct seamlessly
    id_out, n_tiles = tiled_blend_apply(neb, lambda t: t, tile_size=64, overlap=16)
    assert n_tiles >= 6
    assert float(np.max(np.abs(id_out - neb))) < 1e-6

    onnx_bytes = build_minimal_onnx_test_model(channels=3)
    out, meta = run_onnx_tiled(neb, onnx_bytes, tile_size=64, overlap=16, prefer_coreml=True)
    assert meta["tiles_run"] >= 6
    assert float(np.max(np.abs(out - neb))) < 1e-5

    starless_out, sl_meta = run_ai_task(neb, task="starless", model_name="builtin", tile_size=96, overlap=24, blend_amount=1.0)
    assert starless_out.shape == neb.shape
    assert sl_meta["engine"] == "builtin_tiled"


def test_v6_api_routes_22_check_benchmark_and_cli(tmp_path: Path):
    workspace.documents.clear()
    client = TestClient(app)

    doc_id = client.post("/api/documents/demo").json()["document"]["id"]

    # Aberration inspector, heatmap PNG, Smart Advisor
    ab_res = client.post(f"/api/diagnostics/aberration/{doc_id}?tile_size=128")
    assert ab_res.status_code == 200
    assert ab_res.json()["document"]["width"] == 128 * 3 + 6

    hm_res = client.get(f"/api/diagnostics/tilt-heatmap/{doc_id}")
    assert hm_res.status_code == 200
    assert hm_res.content[:8] == b"\x89PNG\r\n\x1a\n"

    adv_res = client.get(f"/api/diagnostics/advisor/{doc_id}")
    assert adv_res.status_code == 200
    assert "recommended_pipeline" in adv_res.json()

    # AI status, ONNX upload & inference (cleaning uploaded test model afterwards)
    st_res = client.get("/api/ai/status")
    assert st_res.status_code == 200 and st_res.json()["available"] is True

    onnx_bytes = build_minimal_onnx_test_model(channels=3)
    up_name = "pytest_identity_v6.onnx"
    try:
        up_res = client.post(
            "/api/ai/models/upload",
            files={"file": (up_name, onnx_bytes, "application/octet-stream")},
        )
        assert up_res.status_code == 200
        assert up_res.json()["model"]["name"] == up_name

        run_onnx = client.post(
            "/api/ai/run",
            json={
                "doc_id": doc_id,
                "task": "custom",
                "model_name": up_name,
                "tile_size": 128,
                "overlap": 24,
                "blend_amount": 1.0,
                "prefer_coreml": True,
                "create_new": True,
            },
        )
        assert run_onnx.status_code == 200
        assert run_onnx.json()["ai_info"]["engine"] == "onnxruntime"
    finally:
        test_model_file = MODEL_DIR / up_name
        if test_model_file.exists():
            test_model_file.unlink()

    run_builtin = client.post(
        "/api/ai/run",
        json={"doc_id": doc_id, "task": "denoise", "model_name": "builtin", "tile_size": 128, "overlap": 24},
    )
    assert run_builtin.status_code == 200

    # 22+ check Benchmark API + Direct + CLI
    bm = client.post("/api/benchmark/run")
    assert bm.status_code == 200
    assert bm.json()["total"] >= 22 and bm.json()["passed"] == bm.json()["total"]

    direct = run_calibration_benchmark()
    assert direct["total"] >= 22 and direct["passed"] == direct["total"]

    res_bm = subprocess.run([CLI_BIN, "benchmark"], capture_output=True, text=True, check=True)
    assert f"{direct['passed']}/{direct['total']}" in res_bm.stdout

    # CLI diagnose and ai-run smoke tests
    neb, hdr = generate_synthetic_nebula(192, 160, seed=9)
    in_fits = tmp_path / "in.fits"
    ab_fits = tmp_path / "ab.fits"
    hm_png = tmp_path / "hm.png"
    ai_fits = tmp_path / "ai.fits"
    in_fits.write_bytes(export_image_bytes(neb, hdr, "fits")[0])

    subprocess.run(
        [CLI_BIN, "diagnose", str(in_fits), "--aberration", str(ab_fits), "--heatmap", str(hm_png)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert ab_fits.exists() and hm_png.exists()

    subprocess.run(
        [CLI_BIN, "ai-run", str(in_fits), "--task", "denoise", "--tile", "96", "--overlap", "16", "-o", str(ai_fits)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert ai_fits.exists()
