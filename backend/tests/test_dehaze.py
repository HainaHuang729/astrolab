"""Tests for LinearDehaze physical atmospheric scattering inversion engine, API, and catalog."""

from __future__ import annotations

import numpy as np
from fastapi.testclient import TestClient

from backend.engine.dehaze import linear_physical_dehaze
from backend.main import app


def _make_hazy_scene(h: int = 160, w: int = 240) -> np.ndarray:
    rng = np.random.default_rng(7)
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    # Clean scene: sky upper third, sea lower two-thirds, mountain foreground + bright bridge/target
    j = np.zeros((h, w, 3), dtype=np.float32)
    sky = y < 0.35
    j[:, :, 0] = np.where(sky, 0.45, 0.08 + 0.05 * x)
    j[:, :, 1] = np.where(sky, 0.58, 0.14 + 0.04 * x)
    j[:, :, 2] = np.where(sky, 0.80, 0.22 + 0.03 * y)
    # Distant mountains near horizon
    mtn = (y >= 0.28) & (y < 0.36) & (np.sin(x * 18.0) * 0.03 + 0.31 < y)
    j[mtn] = np.array([0.08, 0.10, 0.14], dtype=np.float32)
    # Bright target in sea (tests halo suppression)
    j[82:90, 145:160] = np.array([0.92, 0.90, 0.88], dtype=np.float32)
    j += rng.normal(0.0, 0.004, size=j.shape).astype(np.float32)
    j = np.clip(j, 0.0, 1.0)

    # Physical Mie haze: I = J*t + A*(1 - t), t small near horizon/sky
    t = np.clip(0.18 + 0.65 * (y ** 1.3), 0.18, 0.85)[..., None]
    air = np.array([[[0.62, 0.65, 0.68]]], dtype=np.float32)
    hazy = np.clip(j * t + air * (1.0 - t), 0.0, 1.0)
    # Simulate slight underexposure (~ -1.2 EV)
    return (hazy * 0.42).astype(np.float32)


def test_linear_physical_dehaze_recovers_contrast_and_bounds():
    hazy = _make_hazy_scene()
    out, info = linear_physical_dehaze(
        hazy,
        strength=0.84,
        min_transmission=0.14,
        auto_exposure=True,
        vignette_strength=0.35,
        shadow_lift=0.25,
        detail_boost=0.35,
        halo_suppress=0.85,
    )
    assert out.shape == hazy.shape
    assert out.dtype == np.float32
    assert 0.0 <= float(out.min()) <= float(out.max()) <= 1.0
    assert info["gain_ev"] > 0.5
    assert 0.05 <= info["t_min_obs"] <= info["t_median"] <= 1.0
    assert len(info["airlight_rgb"]) == 3
    # Horizon band contrast should be strongly increased over hazy input
    pre_horizon_std = float(np.std(hazy[40:60, :, :]))
    post_horizon_std = float(np.std(out[40:60, :, :]))
    assert post_horizon_std > pre_horizon_std * 2.0


def test_linear_physical_dehaze_grayscale():
    hazy_rgb = _make_hazy_scene(120, 160)
    gray = hazy_rgb[:, :, 1]
    out, info = linear_physical_dehaze(gray, strength=0.75, detail_boost=0.2)
    assert out.shape == gray.shape
    assert out.dtype == np.float32
    assert 0.0 <= float(out.min()) <= float(out.max()) <= 1.0
    assert "t_median" in info


def test_linear_dehaze_registry_and_api():
    client = TestClient(app)
    cat = client.get("/api/processes/catalog").json()
    ids = {p["id"]: p for p in cat["processes"]}
    assert "linear_dehaze" in ids
    assert ids["linear_dehaze"]["tier"] == "basic"

    demo = client.post("/api/documents/demo").json()
    doc_id = demo["document"]["id"]
    run_res = client.post(
        "/api/processes/run",
        json={
            "doc_id": doc_id,
            "op": "linear_dehaze",
            "params": {
                "strength": 0.8,
                "min_transmission": 0.16,
                "auto_exposure": True,
                "detail_boost": 0.3,
            },
        },
    )
    assert run_res.status_code == 200
    payload = run_res.json()
    assert payload["document"]["history_index"] == 1
    assert "LinearDehaze" in payload["document"]["history"][-1]["label"]
