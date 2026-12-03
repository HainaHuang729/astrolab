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

import io
import plistlib
import tempfile
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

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


def test_m51_demo_shows_three_real_processing_steps():
    client = TestClient(app)
    response = client.post("/api/documents/demo", params={"sample": "m51"})
    assert response.status_code == 200
    demo = response.json()
    doc = demo["document"]
    path = f"/api/documents/{doc['id']}"
    try:
        assert demo["sample"] == "m51"
        assert doc["header"]["OBJECT"] == "M51"
        assert doc["history_index"] == 3
        assert [step["op"] for step in doc["history"]] == ["", "auto_crop", "gradient_correction", "mas"]

        frames = []
        for index in range(4):
            preview = client.get(f"{path}/preview", params={"version": f"history:{index}", "stf": 0})
            assert preview.status_code == 200
            with Image.open(io.BytesIO(preview.content)) as image:
                frames.append(np.asarray(image, dtype=np.float32))
        original, cropped, corrected, stretched = frames
        assert original.shape[0] > cropped.shape[0]
        assert original.shape[1] > cropped.shape[1]
        assert cropped.shape == corrected.shape == stretched.shape
        height, width = cropped.shape[:2]
        sky = np.s_[int(height * 0.86):int(height * 0.94), int(width * 0.80):int(width * 0.92)]
        assert np.ptp(corrected[sky].mean(axis=(0, 1))) < np.ptp(cropped[sky].mean(axis=(0, 1)))
        assert np.percentile(stretched, 95) > np.percentile(corrected, 95) + 20
        assert client.get(f"{path}/preview", params={"version": "history:4"}).status_code == 404
        assert client.get(path).json()["document"]["history_index"] == 3
    finally:
        client.delete(path)
