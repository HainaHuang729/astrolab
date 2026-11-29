"""Tests for AstroLab v7.0: Offline SQLite Star/DSO Catalog & CSV Import,
Apple Silicon Numba Parallel Kernels, Invertible MTF Pre-Stretch AI Pipeline & Profiles,
macOS Finder Picker & AstroLab.app Bundle, SubframeSelector Formula, Blink Timelapse GIF,
Nameplate Annotated PNG Export, and 30-Check Scientific Benchmark.
"""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from scipy.ndimage import convolve1d
from scipy.stats import t as student_t
from skimage.restoration import denoise_tv_chambolle

from backend.engine.accel import (
    atrous_b3_smooth_fast,
    esd_clip_fast,
    get_accel_info,
    linear_fit_clip_fast,
    tv_chambolle_numba_fast,
)
from backend.engine.ai_onnx import (
    build_minimal_onnx_test_model,
    delete_onnx_model,
    get_onnx_runtime_info,
    run_ai_task,
    run_onnx_tiled,
    save_onnx_model,
)
from backend.engine.astrometry import render_annotated_png
from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.catalog_db import (
    clear_custom_catalog,
    get_catalog_db_stats,
    import_custom_csv,
    query_dso_cone,
    query_stars_cone,
)
from backend.engine.diagnostics import render_timelapse_gif
from backend.engine.io_handler import export_image_bytes, generate_synthetic_nebula
from backend.engine.macos_native import build_macos_app, pick_local_path_macos
from backend.engine.preprocess import evaluate_subframe_formula, run_wbpp_pipeline
from backend.engine.stf import (
    apply_stf_params,
    compute_invertible_prestretch_params,
    inverse_stf_params,
)
from backend.main import app
from backend.state import workspace

CLI_BIN = str(Path(__file__).resolve().parents[2] / "astrolab")


def test_sqlite_catalog_and_csv_import_isolated(tmp_path: Path):
    db_p = tmp_path / "test_cat.sqlite"
    stats0 = get_catalog_db_stats(db_p)
    assert stats0["total_stars"] >= 160
    assert stats0["total_dso"] >= 200

    stars_csv = (
        "name,ra_deg,dec_deg,mag,bv,spectral_type\n"
        "UserStar1,83.8210,-5.3910,9.25,0.35,A5V\n"
        "UserStar2,83.8400,-5.4050,10.40,1.15,K2III\n"
        "BadRow,invalid,12.0,9.0,0.5,\n"
    )
    res_s = import_custom_csv(stars_csv, catalog_name="user_test", kind="stars", db_path=db_p)
    assert res_s["imported"] == 2 and res_s["skipped"] == 1

    dso_csv = "id,cn_name,ra_deg,dec_deg,major_arcmin,type\nMYOBJ1,自定义星云,83.830,-5.400,18.0,发射星云\n"
    res_d = import_custom_csv(dso_csv, catalog_name="user_test", kind="dso", db_path=db_p)
    assert res_d["imported"] == 1

    hits_s = query_stars_cone(83.821, -5.391, radius_deg=0.5, db_path=db_p)
    assert any(h["name"] == "UserStar1" and h["sep_deg"] < 0.001 for h in hits_s)
    hits_d = query_dso_cone(83.830, -5.400, radius_deg=0.5, catalogs=["user_test"], db_path=db_p)
    assert len(hits_d) == 1 and hits_d[0]["id"] == "MYOBJ1"

    clr = clear_custom_catalog("user_test", db_path=db_p)
    assert clr["deleted_stars"] == 2 and clr["deleted_dso"] == 1


def test_numba_parallel_kernels_and_accel_info():
    info = get_accel_info()
    assert info["numba_available"] is True
    assert info["numba_threads"] >= 1
    assert set(["esd_clip", "linear_fit_clip", "atrous_b3_smooth", "tv_chambolle"]).issubset(
        set(info["kernels"])
    )

    rng = np.random.default_rng(77)
    plane = rng.uniform(0.05, 0.85, (80, 96)).astype(np.float32)
    b3 = np.array([1.0 / 16.0, 1.0 / 4.0, 3.0 / 8.0, 1.0 / 4.0, 1.0 / 16.0], dtype=np.float32)
    k1 = np.zeros(9, dtype=np.float32)
    k1[::2] = b3
    ref_b3 = convolve1d(convolve1d(plane, k1, axis=1, mode="reflect"), k1, axis=0, mode="reflect")
    nb_b3 = atrous_b3_smooth_fast(plane, 1)
    assert nb_b3 is not None and float(np.max(np.abs(nb_b3 - ref_b3))) < 1e-5

    tv_ref = denoise_tv_chambolle(plane, weight=0.04, max_num_iter=35).astype(np.float32)
    tv_nb = tv_chambolle_numba_fast(plane, weight=0.04, max_iter=35)
    assert tv_nb is not None and float(np.mean(np.abs(tv_nb - tv_ref))) < 8e-3

    stack = rng.normal(0.3, 0.015, (6, 32, 40)).astype(np.float32)
    stack[1, 8:20, 8:20] = 0.92
    stack = np.clip(stack, 0.0, 1.0)
    wts = np.full(6, 1.0 / 6.0, dtype=np.float64)
    lams = np.array(
        [
            ((6 - k - 1.0) * float(student_t.ppf(1.0 - 0.05 / (2.0 * (6 - k)), max(1, 6 - k - 2))))
            / np.sqrt(
                (6 - k - 2.0 + float(student_t.ppf(1.0 - 0.05 / (2.0 * (6 - k)), max(1, 6 - k - 2))) ** 2)
                * (6 - k)
            )
            for k in range(2)
        ],
        dtype=np.float64,
    )
    esd = esd_clip_fast(stack, wts, 2, lams)
    lf = linear_fit_clip_fast(stack, wts, 2.8, 2.8)
    assert esd is not None and float(np.max(np.abs(esd - 0.3))) < 0.08
    assert lf is not None and float(np.max(np.abs(lf - 0.3))) < 0.08


def test_ai_invertible_prestretch_profiles_and_model_lifecycle():
    neb, _ = generate_synthetic_nebula(96, 128, seed=19)
    lin = np.clip(neb * 0.25, 0.0, 1.0).astype(np.float32)

    ps = compute_invertible_prestretch_params(lin, target_bg=0.22)
    stretched = apply_stf_params(lin, ps)
    restored = inverse_stf_params(stretched, ps)
    assert float(np.max(np.abs(restored - lin))) < 1e-4

    onnx_bytes = build_minimal_onnx_test_model(channels=3)
    out, meta = run_onnx_tiled(lin, onnx_bytes, tile_size=64, overlap=16, pre_stretch=True, target_bg=0.22)
    assert meta["pre_stretch"] is True
    assert float(np.max(np.abs(out - lin))) < 1e-4

    out_b, meta_b = run_ai_task(lin, task="custom", model_name="builtin", profile="starnet_v2", tile_size=64, overlap=16)
    assert out_b.shape == lin.shape and meta_b["pre_stretch"] is True and meta_b["task"] == "starless"

    # Save + inspect + delete model lifecycle
    saved = save_onnx_model("v7_temp_identity.onnx", onnx_bytes)
    assert saved["name"] == "v7_temp_identity.onnx"
    rt = get_onnx_runtime_info()
    assert any(m["name"] == "v7_temp_identity.onnx" for m in rt["models"])
    assert "starnet_v2" in rt["profiles"]
    deleted = delete_onnx_model("v7_temp_identity.onnx")
    assert deleted["deleted"] == "v7_temp_identity.onnx"


def test_macos_native_formula_timelapse_and_nameplate(tmp_path: Path):
    # Mocked Finder picker (never triggers interactive dialog)
    fake_runner = lambda *a, **kw: SimpleNamespace(returncode=0, stdout="/Users/test/M42.fits\n")
    picked = pick_local_path_macos(mode="file", runner=fake_runner)
    assert picked["cancelled"] is False and picked["path"] == "/Users/test/M42.fits"

    cancel_runner = lambda *a, **kw: SimpleNamespace(returncode=1, stdout="")
    cancelled = pick_local_path_macos(mode="folder", runner=cancel_runner)
    assert cancelled["cancelled"] is True and cancelled["path"] is None

    # App bundle build
    app_info = build_macos_app(output_dir=tmp_path, app_name="AstroLabUnitTest")
    assert Path(app_info["plist_path"]).exists()
    assert Path(app_info["executable_path"]).exists()
    assert "CFBundleDocumentTypes" in Path(app_info["plist_path"]).read_text(encoding="utf-8")

    # Formula evaluator (valid + disallowed)
    val = evaluate_subframe_formula("sqrt(STARS) / (FWHM * (1.0 + ECC))", {"star_count": 25, "median_fwhm": 2.0, "median_eccentricity": 0.25})
    assert abs(val - 2.0) < 1e-6
    with pytest.raises(ValueError):
        evaluate_subframe_formula("__import__('os').system('echo x')", {"median_fwhm": 2.0})

    # WBPP with custom formula weight
    neb, _ = generate_synthetic_nebula(96, 128, seed=11)
    master, diag = run_wbpp_pipeline(
        [("f1.fits", neb), ("f2.fits", np.clip(neb * 0.99, 0.0, 1.0))],
        weight_formula="10.0 / max(FWHM, 1.0)",
    )
    assert master.shape == neb.shape and len(diag) == 2

    # Timelapse GIF & Nameplate PNG
    gif = render_timelapse_gif([neb, np.clip(neb * 0.9, 0.0, 1.0)], duration_ms=200, max_dim=96)
    assert gif.startswith(b"GIF8")
    png_np = render_annotated_png(neb, {"OBJECT": "M42 Test", "FILTER": "Ha"}, nameplate=True)
    assert Image.open(io.BytesIO(png_np)).size == (neb.shape[1] + 48, neb.shape[0] + 96)


def test_v7_api_routes_30_benchmark_and_cli(tmp_path: Path, monkeypatch):
    workspace.documents.clear()
    client = TestClient(app)

    doc_id = client.post("/api/documents/demo").json()["document"]["id"]
    dup_id = client.post(f"/api/documents/{doc_id}/duplicate").json()["document"]["id"]

    # Catalog DB API + custom CSV upload + cone query + clear
    st0 = client.get("/api/catalog/db/stats")
    assert st0.status_code == 200 and st0.json()["total_stars"] >= 160

    csv_resp = client.post(
        "/api/catalog/db/import-csv-text",
        json={
            "csv_text": "name,ra_deg,dec_deg,mag,bv\nAPI_V7_Star,83.819,-5.389,7.5,0.2\n",
            "catalog_name": "v7_api_test",
            "kind": "stars",
        },
    )
    assert csv_resp.status_code == 200 and csv_resp.json()["imported"] == 1
    cone_resp = client.get("/api/catalog/db/cone?ra_deg=83.819&dec_deg=-5.389&radius_deg=0.5")
    assert cone_resp.status_code == 200 and any(s["name"] == "API_V7_Star" for s in cone_resp.json()["stars"])
    clr_resp = client.delete("/api/catalog/db/custom?catalog_name=v7_api_test")
    assert clr_resp.status_code == 200 and clr_resp.json()["deleted_stars"] == 1

    # System accel + mocked Finder picker + build-app
    acc = client.get("/api/system/accel")
    assert acc.status_code == 200 and acc.json()["numba_available"] is True

    monkeypatch.setattr(
        "backend.api.tools.pick_local_path_macos",
        lambda mode="file", prompt="": {"supported": True, "cancelled": False, "path": "/tmp/mock.fits", "mode": mode},
    )
    pk = client.post("/api/system/pick-path", json={"mode": "file"})
    assert pk.status_code == 200 and pk.json()["path"] == "/tmp/mock.fits"

    app_api = client.post("/api/system/build-app", json={"output_dir": str(tmp_path), "app_name": "AstroLabAPI"})
    assert app_api.status_code == 200 and Path(app_api.json()["plist_path"]).exists()

    # AI pre-stretch API
    ai_res = client.post(
        "/api/ai/run",
        json={"doc_id": dup_id, "profile": "starnet_v2", "pre_stretch": True, "tile_size": 128, "overlap": 16},
    )
    assert ai_res.status_code == 200 and ai_res.json()["ai_info"]["pre_stretch"] is True

    # Blink timelapse GIF + Nameplate export API
    gif_resp = client.post("/api/blink/timelapse", json={"doc_ids": [doc_id, dup_id], "duration_ms": 200, "max_dim": 160})
    assert gif_resp.status_code == 200 and gif_resp.content.startswith(b"GIF8")

    np_resp = client.get(f"/api/documents/{doc_id}/export-annotated?nameplate=true")
    assert np_resp.status_code == 200
    assert Image.open(io.BytesIO(np_resp.content)).size[1] > 240

    # Benchmark API + Direct + CLI
    bm = client.post("/api/benchmark/run")
    assert bm.status_code == 200 and bm.json()["total"] >= 30 and bm.json()["passed"] == bm.json()["total"]

    direct = run_calibration_benchmark()
    assert direct["total"] >= 30 and direct["passed"] == direct["total"]

    res_bm = subprocess.run([CLI_BIN, "benchmark"], capture_output=True, text=True, check=True)
    assert "PASS" in res_bm.stdout and "100" in res_bm.stdout

    # CLI v7 commands: accel, build-app, catalog, ai-run --pre-stretch
    res_acc = subprocess.run([CLI_BIN, "accel"], capture_output=True, text=True, check=True)
    assert json.loads(res_acc.stdout)["numba_available"] is True

    cli_app_dir = tmp_path / "cli_app_out"
    res_bapp = subprocess.run([CLI_BIN, "build-app", "-o", str(cli_app_dir)], capture_output=True, text=True, check=True)
    assert "AstroLab.app" in res_bapp.stdout and (cli_app_dir / "AstroLab.app" / "Contents" / "Info.plist").exists()

    res_cat = subprocess.run([CLI_BIN, "catalog", "stats"], capture_output=True, text=True, check=True)
    assert json.loads(res_cat.stdout)["total_stars"] >= 160

    neb, hdr = generate_synthetic_nebula(96, 128, seed=21)
    in_fits = tmp_path / "cli_in.fits"
    out_fits = tmp_path / "cli_ai.fits"
    in_fits.write_bytes(export_image_bytes(neb, hdr, "fits")[0])
    res_ai = subprocess.run(
        [CLI_BIN, "ai-run", str(in_fits), "--profile", "starnet_v2", "--pre-stretch", "-o", str(out_fits)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "pre_stretch=True" in res_ai.stdout and out_fits.exists()
