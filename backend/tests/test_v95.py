"""AstroLab v9.5 Quantitative Acceptance Test Suite.

Covers all 4 v9.5 roadmap dimensions:
1. Planetary / Lunar / Solar Lucky Imaging (.SER v3 178B zero-copy memmap, AP Grid stacking,
   50-frame turbulent seeing MTF contrast gain >= 1.8x, subpixel residual <= 0.35 px, Top-25% recall >= 90%).
2. Starscape Sky-Ground Dual Stack (10-frame rotating sky + stationary ground -> sky eccentricity < 0.25,
   ghost-free foreground MAE < 0.012, horizon seam brightness jump < 2%).
3. Wide-field Dynamic SHO / Foraxx real-time palette mixer, Offline Gaia DR3 regional packs,
   and halo-free LinearDehaze inversion (contrast gain >= 2.0x, 2-10px bright-star annulus lift < 3%).
4. 44 / 44 Scientific Ground-Truth Calibration Benchmarks (upgraded from 38 -> 44) & /api/v95 routes.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.lucky_imaging import (
    SERSequenceReader,
    registax_wavelet_sharpen,
    write_ser_file,
)
from backend.engine.palette_live import (
    GaiaRegionalPackManager,
    mix_dynamic_narrowband,
)
from backend.engine.v95_benchmarks import (
    check_39_linear_dehaze_contrast_and_zero_halo,
    check_40_planetary_ap_grid_lucky_imaging,
    check_41_ser_memmap_and_lucky_selection_recall,
    check_42_starscape_sky_ground_dual_stack,
    check_43_raw_cfa_calibration_linearity,
    check_44_webgl2_rgba16f_cpu_pixel_parity,
)
from backend.main import app


def test_v95_ser_178byte_header_memmap_and_lucky_imaging_metrics():
    """Verify .SER v3 178-byte binary header zero-copy memmap and 50-frame AP Grid MTF >= 1.8x & <= 0.35px."""
    rng = np.random.default_rng(19)
    frames = [rng.uniform(0.05, 0.90, size=(64, 80, 3)).astype(np.float32) for _ in range(6)]
    with tempfile.TemporaryDirectory(prefix="astrolab_v95_ser_") as td:
        ser_path = write_ser_file(Path(td) / "jupiter_rgb.ser", frames, pixel_depth=16)
        assert ser_path.stat().st_size == 178 + 6 * 64 * 80 * 3 * 2
        reader = SERSequenceReader(ser_path)
        assert reader.header.frame_count == 6
        assert reader.header.image_width == 80 and reader.header.image_height == 64
        f2 = reader.get_frame(2)
        assert f2.dtype == np.float32 and f2.shape == (64, 80, 3)
        assert float(np.max(np.abs(f2 - frames[2]))) < 2e-4

    c40 = check_40_planetary_ap_grid_lucky_imaging()
    assert c40["passed"] is True, c40
    c41 = check_41_ser_memmap_and_lucky_selection_recall()
    assert c41["passed"] is True, c41

    sharp, _ = registax_wavelet_sharpen(frames[0], gains=(1.8, 1.4, 1.1, 1.0), denoise_sigma=0.6)
    assert sharp.dtype == np.float32 and not np.isnan(sharp).any() and not np.isinf(sharp).any()


def test_v95_starscape_sky_ground_dual_stack_and_dehaze_zero_halo():
    """Verify 10-frame starscape dual-stack (ecc < 0.25, seam < 2%) & LinearDehaze (>= 2.0x, halo < 3%)."""
    c39 = check_39_linear_dehaze_contrast_and_zero_halo()
    assert c39["passed"] is True, c39

    c42 = check_42_starscape_sky_ground_dual_stack()
    assert c42["passed"] is True, c42

    c43 = check_43_raw_cfa_calibration_linearity()
    assert c43["passed"] is True, c43

    c44 = check_44_webgl2_rgba16f_cpu_pixel_parity()
    assert c44["passed"] is True, c44


def test_v95_dynamic_palette_and_offline_gaia_dr3_packs():
    """Verify Dynamic SHO / Foraxx palette mixer & offline Gaia DR3 regional star packs."""
    yy, xx = np.mgrid[0:64, 0:64].astype(np.float32)
    ha = np.clip(0.25 + 0.45 * np.exp(-((xx - 32.0) ** 2 + (yy - 32.0) ** 2) / 180.0), 0.0, 1.0)
    oiii = np.clip(0.18 + 0.40 * np.exp(-((xx - 28.0) ** 2 + (yy - 35.0) ** 2) / 140.0), 0.0, 1.0)
    sii = np.clip(0.15 + 0.35 * np.exp(-((xx - 36.0) ** 2 + (yy - 29.0) ** 2) / 160.0), 0.0, 1.0)

    for mode in ("foraxx", "sho", "hoo", "hso"):
        rgb, meta = mix_dynamic_narrowband(sii, ha, oiii, mode=mode, scnr_green=0.45)
        assert rgb.shape == (64, 64, 3) and rgb.dtype == np.float32
        assert not np.isnan(rgb).any() and meta["palette"] == mode

    with tempfile.TemporaryDirectory(prefix="astrolab_gaia_") as td:
        mgr = GaiaRegionalPackManager(pack_dir=td)
        packs_before = mgr.list_packs()
        assert len(packs_before) >= 4
        inst = mgr.generate_offline_seed_pack("orion_winter_belt", star_count=320)
        assert inst["installed"] is True and inst["star_count"] == 320
        stars = mgr.query_cone(ra_deg=84.0, dec_deg=-2.0, radius_deg=12.0, max_mag=14.0)
        assert len(stars) > 5
        assert all("g_mag" in s and "bp_rp" in s for s in stars)


def test_v95_fastapi_routes_registry_and_44_benchmarks():
    """Verify /api/v95 endpoints, registry integration, and 44/44 scientific calibration benchmarks."""
    bench = run_calibration_benchmark()
    assert bench["total"] >= 44, f"Expected >= 44 checks, got {bench['total']}"
    failed = [c for c in bench["checks"] if not c["passed"]]
    assert bench["passed"] == bench["total"] and bench["overall_pass"] is True, f"Failed checks: {failed}"

    client = TestClient(app)
    gp = client.get("/api/v95/gaia-packs")
    assert gp.status_code == 200 and len(gp.json()["packs"]) >= 4

    ld = client.post("/api/v95/lucky/demo")
    assert ld.status_code == 200
    ld_doc = ld.json()["document"]["id"]

    sd = client.post("/api/v95/starscape/demo")
    assert sd.status_code == 200
    sd_doc = sd.json()["document"]["id"]

    r_pal = client.post(
        "/api/processes/run",
        json={"doc_id": sd_doc, "op": "dynamic_palette", "params": {"mode": "foraxx", "scnr_green": 0.4}},
    )
    assert r_pal.status_code == 200
    r_wav = client.post(
        "/api/processes/run",
        json={"doc_id": ld_doc, "op": "planetary_wavelet", "params": {"rgb_align": True}},
    )
    assert r_wav.status_code == 200

    client.delete(f"/api/documents/{ld_doc}")
    client.delete(f"/api/documents/{sd_doc}")
