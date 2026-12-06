"""Integration tests for OpenAstroAI v1.2.0 ONNX plugin profiles, hub, domain guardrails, and fallback in AstroLab."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
import numpy as np

from backend.engine import ai_onnx as ai_mod
from backend.engine.ai_onnx import (
    AI_MODEL_PROFILES,
    MODEL_DIR,
    OPEN_SOURCE_MODEL_HUB,
    detect_input_domain,
    run_ai_task,
)
from backend.main import app
from backend.state import workspace


def _make_synthetic_astro(h: int = 128, w: int = 128, *, rgb: bool = False) -> np.ndarray:
    rng = np.random.default_rng(17)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    bg = 0.03 + 0.06 * np.exp(-((xx - w * 0.5) ** 2 + (yy - h * 0.5) ** 2) / (2.0 * 24.0 ** 2))
    stars = np.zeros((h, w), dtype=np.float32)
    for sy, sx, amp, sig in [(24, 28, 0.7, 1.8), (44, 96, 0.55, 1.6), (92, 34, 0.45, 2.0), (100, 98, 0.6, 1.7)]:
        stars += amp * np.exp(-((xx - sx) ** 2 + (yy - sy) ** 2) / (2.0 * sig * sig))
    noise = rng.normal(0.0, 0.004, size=(h, w)).astype(np.float32)
    mono = np.clip(bg + stars + noise, 0.0, 1.0).astype(np.float32)
    if not rgb:
        return mono
    # Distinct R/G/B continuum ratio so tests verify channel color preservation
    r = np.clip(mono * 1.15, 0.0, 1.0)
    g = np.clip(mono * 0.85, 0.0, 1.0)
    b = np.clip(mono * 0.60, 0.0, 1.0)
    return np.stack([r, g, b], axis=-1).astype(np.float32)


def test_openastroai_profiles_and_hub_registered() -> None:
    for key in ("openastroai_denoise", "openastroai_starsep", "openastroai_deconv"):
        assert key in AI_MODEL_PROFILES
    assert AI_MODEL_PROFILES["openastroai_denoise"]["default_cond"] == [1.0, 0.65]

    hub_ids = {item["id"]: item for item in OPEN_SOURCE_MODEL_HUB}
    for hid in ("openastroai_denoise_v1", "openastroai_starsep_v1", "openastroai_deconv_v1"):
        assert hid in hub_ids
        entry = hub_ids[hid]
        assert entry["url"].startswith("https://github.com/HainaHuang729/OpenAstroAI/releases/download/v1.2.0/")
        assert len(entry["sha256"]) == 64


def test_openastroai_domain_diagnostics() -> None:
    rng = np.random.default_rng(7)
    quantized_2d = np.round(np.clip(0.35 + 0.08 * rng.normal(size=(96, 96)), 0.0, 1.0) * 255.0).astype(np.float32) / 255.0
    diag_q = detect_input_domain(quantized_2d)
    assert diag_q["is_quantized_8bit"] is True
    assert diag_q["is_likely_stretched"] is True
    assert len(diag_q["warnings"]) >= 2

    stretched_rgb = np.clip(0.35 + 0.08 * rng.normal(size=(96, 96, 3)), 0.0, 1.0).astype(np.float32)
    diag = detect_input_domain(stretched_rgb)
    assert diag["is_likely_stretched"] is True
    assert len(diag["warnings"]) >= 1

    lin = _make_synthetic_astro(128, 128, rgb=True)
    diag_lin = detect_input_domain(lin)
    assert diag_lin["is_quantized_8bit"] is False
    assert diag_lin["is_likely_stretched"] is False
    assert diag_lin["dynamic_snr"] >= 15.0


def test_openastroai_graceful_fallback_when_weights_missing(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(ai_mod, "MODEL_DIR", tmp_path)
    img = _make_synthetic_astro(96, 96, rgb=True)

    out_dec, meta_dec = run_ai_task(img, profile="openastroai_deconv", cond_vec=[1.0, 0.6, 0.4])
    assert out_dec.shape == img.shape and np.all(np.isfinite(out_dec))
    assert meta_dec["engine"] == "builtin_bxt_lite"
    assert meta_dec["fallback_used"] is True

    out_den, meta_den = run_ai_task(img, profile="openastroai_denoise", tile_size=64, overlap=16)
    assert out_den.shape == img.shape and np.all(np.isfinite(out_den))
    assert meta_den["engine"] == "builtin_tiled"
    assert meta_den["fallback_used"] is True

    out_sep, meta_sep = run_ai_task(img, profile="openastroai_starsep", tile_size=64, overlap=16)
    assert out_sep.shape == img.shape and np.all(np.isfinite(out_sep))
    assert meta_sep["engine"] == "builtin_tiled"
    assert meta_sep["fallback_used"] is True


def test_openastroai_real_onnx_mono_and_rgb_inference_and_api() -> None:
    for prof_id in ("openastroai_denoise", "openastroai_starsep", "openastroai_deconv"):
        fname = AI_MODEL_PROFILES[prof_id]["default_filename"]
        assert (MODEL_DIR / fname).exists(), f"Missing staged ONNX weight: {MODEL_DIR / fname}"

    mono = _make_synthetic_astro(128, 128, rgb=False)
    rgb = _make_synthetic_astro(128, 128, rgb=True)

    # 1. Denoise (mono + RGB color preservation)
    out_den_m, meta_den_m = run_ai_task(mono, profile="openastroai_denoise", tile_size=128, overlap=32)
    out_den_c, meta_den_c = run_ai_task(rgb, profile="openastroai_denoise", tile_size=128, overlap=32)
    assert meta_den_m["engine"] == "onnxruntime" and meta_den_m["auto_linear_norm"] is True
    assert out_den_m.shape == (128, 128) and np.all(np.isfinite(out_den_m))
    assert out_den_c.shape == (128, 128, 3) and np.all(np.isfinite(out_den_c))
    assert float(np.mean(out_den_c[..., 0])) > float(np.mean(out_den_c[..., 2])) + 0.01

    # 2. StarSep (mono + RGB, cleanly suppresses bright star cores vs nebula)
    out_sep_c, meta_sep_c = run_ai_task(rgb, profile="openastroai_starsep", tile_size=128, overlap=32)
    assert meta_sep_c["engine"] == "onnxruntime"
    assert out_sep_c.shape == (128, 128, 3) and np.all(np.isfinite(out_sep_c))
    assert float(out_sep_c[24, 28, 0]) < float(rgb[24, 28, 0])

    # 3. Deconv (with 3-slider cond_vec + guard_margin tiling)
    out_dec_c, meta_dec_c = run_ai_task(
        rgb,
        profile="openastroai_deconv",
        tile_size=128,
        overlap=64,
        guard_margin=16,
        cond_vec=[1.0, 0.9, 0.5],
    )
    assert meta_dec_c["engine"] == "onnxruntime"
    assert np.allclose(meta_dec_c["cond_vec"], [1.0, 0.9, 0.5], atol=1e-6)
    assert meta_dec_c["guard_margin"] == 16
    assert out_dec_c.shape == (128, 128, 3) and np.all(np.isfinite(out_dec_c))

    # 3b. Deconv low-SNR dark-corner guardrail (damps sharpening + clamps noise floor)
    rng_low = np.random.default_rng(99)
    dark_corner = np.clip(0.025 + 0.006 * rng_low.normal(size=(128, 128, 3)), 0.0, 1.0).astype(np.float32)
    out_dark, meta_dark = run_ai_task(dark_corner, profile="openastroai_deconv", tile_size=128, overlap=64, guard_margin=16)
    assert meta_dark.get("deconv_damped") is True
    assert meta_dark["dynamic_snr"] < 15.0
    assert len(meta_dark.get("warnings", [])) >= 1
    assert float(out_dark.max()) <= float(dark_corner.max()) * 1.25 + 1e-4

    # 3c. Deconv stretched-input guardrail + StarSep floor clamping
    yy_s, xx_s = np.mgrid[0:128, 0:128].astype(np.float32)
    neb_s = np.where((xx_s > 52) | (yy_s > 52), 0.40, 0.0).astype(np.float32)
    stretched_plate = np.clip(0.32 + neb_s[..., None] + 0.003 * rng_low.normal(size=(128, 128, 3)), 0.0, 1.0).astype(np.float32)
    out_str_dec, meta_str_dec = run_ai_task(
        stretched_plate, profile="openastroai_deconv", tile_size=128, overlap=64, guard_margin=16, cond_vec=[1.0, 0.8, 0.6]
    )
    assert meta_str_dec.get("deconv_damped") is True
    assert meta_str_dec["dynamic_snr"] >= 15.0
    assert np.allclose(meta_str_dec["cond_vec"], [1.0, 0.36, 0.27], atol=1e-5)
    assert float(out_str_dec.max()) <= float(stretched_plate.max()) + 0.25 * (float(stretched_plate.max()) - 0.32) + 1e-2

    out_str_sep, _ = run_ai_task(stretched_plate, profile="openastroai_starsep", tile_size=128, overlap=32)
    assert float(out_str_sep.min()) >= max(0.0, float(stretched_plate.min()) - 0.06)

    # 4. FastAPI TestClient integration (/api/ai/status, /api/ai/hub, /api/ai/run without manual tile_size)
    client = TestClient(app)
    hub_res = client.get("/api/ai/hub")
    assert hub_res.status_code == 200
    assert any(item["id"] == "openastroai_deconv_v1" for item in hub_res.json()["hub"])

    doc = workspace.create_document("openastroai_test_rgb.fits", rgb.copy())
    try:
        api_res = client.post(
            "/api/ai/run",
            json={
                "doc_id": doc.id,
                "profile": "openastroai_denoise",
                "cond_vec": [1.0, 0.65],
                "create_new": True,
            },
        )
        assert api_res.status_code == 200, api_res.text
        payload = api_res.json()
        assert payload["ai_info"]["engine"] == "onnxruntime"
        assert payload["ai_info"]["tile_size"] == 512
        assert payload["created_new"] is True
        new_doc_id = payload["document"]["id"]
        workspace.delete_doc(new_doc_id)
    finally:
        workspace.delete_doc(doc.id)
