"""AstroLab v10.0 Quantitative Acceptance Test Suite.

Covers all 4 v10.0 commercial-grade roadmap dimensions:
1. Apple Silicon Metal / MLX / NEON GPU operators (`gpu_linear_dehaze`, `gpu_bxt_lite_deconv`,
   `gpu_multiscale_tgv_denoise`, `gpu_atrous_wavelet`, `gpu_wbpp_phase_register`):
   - GPU vs CPU max pixel error < 1e-3, strict float32, 0 NaN/Inf
   - 42MP (5320x7968x3) LinearDehaze <= 3.5s & >= 4x speedup
   - 4K (2160x3840x3) BXT-Lite <= 4.0s & >= 3x speedup
2. 42MP/60MP MmapDocumentArena Memory Redline:
   - 3 x 42MP frames x 10 undo history steps keeps Peak RSS <= 2.5 GB
   - Closing documents reclaims >= 80% working memory in <= 5s
3. Zero-dependency macOS Native Bundle (`Info.plist`, QuickLook generator, clean-HOME <= 4s cold boot + 16-bit TIFF).
4. FastAPI `/api/v10` routes & `registry.py` single-source-of-truth integration (`gpu_dehaze_fast`, `gpu_bxt_fast`).
"""

from __future__ import annotations

import plistlib
import tempfile
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.engine import gpu_metal
from backend.engine.gpu_metal import verify_gpu_cpu_parity_and_speedup
from backend.engine.memory_guard import run_memory_redline_stress_test
from backend.main import app
from macos_app.astro_app_entry import run_clean_env_standalone_smoke_test, write_minimal_fits_f32
from macos_app.QuickLook.generate_ql_preview import generate_quicklook_png


def test_v10_apple_silicon_gpu_parity_42mp_dehaze_and_4k_bxt_sla():
    """Verify < 1e-3 parity, 42MP LinearDehaze <= 3.5s (>= 4x), and 4K BXT-Lite <= 4.0s (>= 3x)."""
    res = verify_gpu_cpu_parity_and_speedup(full_scale_42mp=True)
    assert res["parity_passed"] is True and res["max_parity_error"] < 1e-3, res
    assert res["dehaze_elapsed_s"] <= 3.5 and res["dehaze_speedup_x"] >= 4.0, res
    assert res["bxt_4k_elapsed_s"] <= 4.0 and res["bxt_4k_speedup_x"] >= 3.0, res
    assert res["all_passed"] is True, res


@pytest.mark.skipif(not gpu_metal._HAS_NUMBA, reason="Numba CPU reconstruction unavailable")
@pytest.mark.parametrize("mono", [True, False], ids=["mono", "rgb"])
def test_dehaze_parallel_rows_match_reference_on_odd_dimensions(monkeypatch, mono):
    """Check the native CPU path, including all row-band boundaries and the final pixel."""
    monkeypatch.setattr(gpu_metal, "_HAS_MLX", False)
    monkeypatch.setattr(gpu_metal, "_HAS_MPS", False)
    monkeypatch.setattr(gpu_metal, "get_num_threads", lambda: 3)
    rng = np.random.default_rng(521)
    shape = (1003, 1031) if mono else (1003, 1031, 3)
    data = rng.random(shape, dtype=np.float32)
    actual, _ = gpu_metal.gpu_linear_dehaze(data, subsample=4)
    reference, _ = gpu_metal.gpu_linear_dehaze(data, subsample=4, prefer_gpu=False)
    assert actual.shape == data.shape and actual.dtype == np.float32
    np.testing.assert_allclose(actual, reference, rtol=0, atol=1e-3)


def test_v10_memory_redline_3x42mp_10_history_steps_under_2_5gb():
    """Verify 3 x 42MP RGB float32 docs x 10 steps stays <= 2.5 GB RSS and reclaims >= 80% in <= 5s."""
    mem = run_memory_redline_stress_test(megapixels=42, num_docs=3, steps_per_doc=10)
    assert mem["rss_under_2_5gb"] is True, mem
    assert mem["reclaimed_over_80pct_in_5s"] is True, mem
    assert mem["passed"] is True, mem


def test_v10_macos_info_plist_quicklook_and_clean_env_4s_smoke():
    """Verify Info.plist UTIs, QuickLook thumbnail generator, and clean-HOME <= 4s 16-bit TIFF workflow."""
    repo_root = Path(__file__).resolve().parents[2]
    plist_path = repo_root / "macos_app" / "Info.plist"
    with open(plist_path, "rb") as fp:
        pl = plistlib.load(fp)

    assert pl["CFBundleShortVersionString"] in ("10.0.0", "11.5.0")
    doc_exts = {
        ext.lower()
        for dt in pl.get("CFBundleDocumentTypes", [])
        for ext in dt.get("CFBundleTypeExtensions", [])
    }
    for req_ext in ("fits", "xisf", "arw", "cr3", "nef", "raf", "dng", "ser", "astrolab"):
        assert req_ext in doc_exts, f"Missing file association .{req_ext} in Info.plist"

    with tempfile.TemporaryDirectory(prefix="astrolab_ql_") as td:
        td_p = Path(td)
        sample = np.linspace(0.02, 0.85, 96 * 128 * 3, dtype=np.float32).reshape((96, 128, 3))
        fits_p = write_minimal_fits_f32(td_p / "M31.fits", sample)
        png_out = generate_quicklook_png(fits_p, td_p / "M31_ql.png", max_edge=256)
        assert png_out.is_file() and png_out.stat().st_size > 200

    smoke = run_clean_env_standalone_smoke_test()
    assert smoke["under_4s_sla"] is True and smoke["passed"] is True, smoke
    assert smoke["fits_16bit_tiff_verified"] is True and smoke["raw_16bit_tiff_verified"] is True


def test_v10_fastapi_routes_and_registry_operators():
    """Verify /api/v10 endpoints and registry operators (`gpu_dehaze_fast`, `gpu_bxt_fast`)."""
    client = TestClient(app)
    info = client.get("/api/v10/gpu/info")
    assert info.status_code == 200
    assert info.json()["compute"]["backend"] in ("mlx_metal", "pytorch_mps", "apple_neon_simd", "cpu_simd")

    demo = client.post("/api/documents/demo").json()["document"]
    doc_id = demo["id"]
    try:
        r1 = client.post(
            "/api/processes/run",
            json={"doc_id": doc_id, "op": "gpu_dehaze_fast", "params": {"strength": 0.72, "subsample": 2}},
        )
        assert r1.status_code == 200

        r2 = client.post(
            "/api/processes/run",
            json={"doc_id": doc_id, "op": "gpu_bxt_fast", "params": {"psf_sigma": 1.6, "iterations": 5}},
        )
        assert r2.status_code == 200

        gc_res = client.post("/api/v10/memory/gc")
        assert gc_res.status_code == 200 and "after_rss_mb" in gc_res.json()
    finally:
        client.delete(f"/api/documents/{doc_id}")
