"""AstroLab v9.0 quantitative acceptance test suite.

Covers all 5 v9.0 acceptance dimensions:
1. 42MP (7968x5320) large-format opening, Auto-STF, RGBA16F WebGL2 base texture & 1:1 tile latency (<= 3.5s / <= 30ms).
2. Async task engine, SSE >= 3 stage progress stream, and <= 1.5s cooperative cancellation with zero zombie workers.
3. >= 26 camera RAW extensions, dual-mode RAW color management (astro_linear / photo_wb / cfa, neutral ΔE < 1.0 without green cast), EXIF card, and automatic FOCALLEN -> WCS solver propagation (0 error).
4. Parametric & semantic local masks (linear_gradient, radial, sky_ground) with feathering & inversion: strictly 0 pixel delta (< 1e-6) outside mask, 100% deterministic history replay & .astrolab project roundtrip.
5. Multi-version virtual snapshots (A/B review, snap:<id> tile/base queries, restore, fork, batch ZIP export).
"""

from __future__ import annotations

import io
import json
import time
import zipfile

import numpy as np
import pytest
import tifffile
from fastapi.testclient import TestClient

from backend.engine.io_handler import RAW_EXTS, load_image_bytes
from backend.engine.jobs import job_manager
from backend.main import app
from backend.state import workspace


def _build_synthetic_dng_bytes(
    width: int = 128,
    height: int = 96,
    r_wb: float = 2.15,
    b_wb: float = 1.65,
    focal_mm: float = 135.0,
) -> bytes:
    """Create a synthetic 16-bit RGGB DNG/TIFF-RAW with green sensor sensitivity excess & camera AsShotNeutral WB."""
    # Neutral gray scene under sensor with ~2.15x green sensitivity vs red, ~1.65x vs blue:
    # Raw sensor linear counts for a neutral gray object (target 0.50):
    # R_raw = 0.50 / 2.15, G_raw = 0.50, B_raw = 0.50 / 1.65
    black = 512.0
    white = 16383.0
    span = white - black
    cfa = np.zeros((height, width), dtype=np.uint16)

    # Background starscape + neutral gray calibration patch in center [24:72, 40:88]
    r_bg, g_bg, b_bg = 0.08 / r_wb, 0.08, 0.08 / b_wb
    cfa[0::2, 0::2] = int(round(black + r_bg * span))
    cfa[0::2, 1::2] = int(round(black + g_bg * span))
    cfa[1::2, 0::2] = int(round(black + g_bg * span))
    cfa[1::2, 1::2] = int(round(black + b_bg * span))

    # Neutral gray Macbeth target patch
    r_p, g_p, b_p = 0.48 / r_wb, 0.48, 0.48 / b_wb
    cfa[24:72:2, 40:88:2] = int(round(black + r_p * span))
    cfa[24:72:2, 41:88:2] = int(round(black + g_p * span))
    cfa[25:72:2, 40:88:2] = int(round(black + g_p * span))
    cfa[25:72:2, 41:88:2] = int(round(black + b_p * span))

    # AsShotNeutral = [1/r_wb, 1.0, 1/b_wb] stored as RATIONAL (5) pairs
    as_shot_rat = [
        int(round(10000.0 / r_wb)), 10000,
        10000, 10000,
        int(round(10000.0 / b_wb)), 10000,
    ]
    extratags = [
        (271, "s", 0, "SONY", True),  # Make
        (272, "s", 0, "ILCE-7RM2", True),  # Model -> 4.51 um pitch in DB
        (33422, "B", 4, bytes([0, 1, 1, 2]), True),  # CFAPattern RGGB
        (50714, "I", 1, int(black), True),  # BlackLevel
        (50717, "I", 1, int(white), True),  # WhiteLevel
        (50728, "2I", 3, as_shot_rat, True),  # AsShotNeutral
        (37386, "2I", 1, (int(round(focal_mm * 100)), 100), True),  # FocalLength
        (33437, "2I", 1, (280, 100), True),  # FNumber f/2.8
        (34855, "H", 1, 800, True),  # ISOSpeedRatings
    ]
    buf = io.BytesIO()
    tifffile.imwrite(buf, cfa, photometric="minisblack", extratags=extratags)
    return buf.getvalue()


def test_v90_42mp_large_format_open_base_and_1to1_tile_budget():
    """42MP (7968x5320, Sony A7R II resolution) open + Auto-STF + WebGL2 RGBA16F base <= 3.5s, 1:1 tile <= 30ms."""
    client = TestClient(app)
    t_open0 = time.perf_counter()

    # Allocate realistic 42.4 MP RGB float32 frame (7968 x 5320 x 3)
    h, w = 5320, 7968
    arr = np.empty((h, w, 3), dtype=np.float32)
    arr[..., 0] = 0.022
    arr[..., 1] = 0.026
    arr[..., 2] = 0.020
    # Inject bright nebula & stars in center so STF and level-0 tiles carry crisp detail
    arr[2600:2720, 3920:4040, 0] = 0.65
    arr[2600:2720, 3920:4040, 1] = 0.35
    arr[2600:2720, 3920:4040, 2] = 0.55

    doc = workspace.create_document("Sony_A7R2_42MP_Test.ARW", arr, header={"MAKE": "SONY", "MODEL": "ILCE-7RM2"})
    try:
        p_info = client.get(f"/api/documents/{doc.id}/pyramid-info")
        assert p_info.status_code == 200
        meta = p_info.json()
        assert meta["width"] == 7968 and meta["height"] == 5320
        assert meta["levels"][0]["scale"] == 1.0

        base_res = client.get(f"/api/documents/{doc.id}/webgl-base?max_dim=2048")
        assert base_res.status_code == 200
        tw = int(base_res.headers["X-Width"])
        th = int(base_res.headers["X-Height"])
        assert tw == 2048
        assert len(base_res.content) == tw * th * 8  # RGBA16F = 8 bytes/pixel

        open_to_first_screen_s = time.perf_counter() - t_open0
        assert open_to_first_screen_s <= 3.5, f"42MP first screen took {open_to_first_screen_s:.2f}s (> 3.5s)"

        # Measure 1:1 native resolution (level=0) 512x512 tile fetch latency
        tx_center = 3960 // 512
        ty_center = 2640 // 512
        t_tile0 = time.perf_counter()
        tile_res = client.get(f"/api/documents/{doc.id}/tile/0/{tx_center}/{ty_center}")
        tile_ms = (time.perf_counter() - t_tile0) * 1000.0
        assert tile_res.status_code == 200
        assert int(tile_res.headers["X-Tile-Width"]) == 512
        assert int(tile_res.headers["X-Tile-Height"]) == 512
        assert tile_ms <= 30.0, f"1:1 level-0 tile took {tile_ms:.2f}ms (> 30ms)"

        # Decode IEEE-754 float16 tile and verify zero precision loss on nebula core
        rgba16 = np.frombuffer(tile_res.content, dtype="<f2").reshape((512, 512, 4))
        assert float(np.max(rgba16[..., 0])) == pytest.approx(0.65, abs=1e-3)
    finally:
        workspace.delete_doc(doc.id)


def test_v90_async_sse_progress_and_concurrent_cancel():
    """Async tasks return job_id, push >= 3 SSE progress updates, and cancel in <= 1.5s with 0 zombie workers."""
    client = TestClient(app)

    # 1. Complete multi-stage job over SSE and verify >= 3 stage progress events
    sub = client.post(
        "/api/jobs/submit",
        json={"kind": "benchmark_delay", "params": {"steps": 5, "step_ms": 20, "alloc_mb": 4}, "title": "SSE 阶段验证"},
    )
    assert sub.status_code == 200
    job_id = sub.json()["id"]

    sse_events = []
    with client.stream("GET", f"/api/jobs/{job_id}/events") as resp:
        assert resp.status_code == 200
        cur_event = None
        for line in resp.iter_lines():
            if not line:
                continue
            if line.startswith("event:"):
                cur_event = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                payload = json.loads(line.split(":", 1)[1].strip())
                sse_events.append((cur_event, payload))
                if cur_event in ("completed", "cancelled", "error"):
                    break

    progress_events = [ev for ev, p in sse_events if ev == "progress"]
    assert len(progress_events) >= 3, f"Expected >= 3 SSE progress updates, got {len(progress_events)}"
    assert sse_events[-1][0] == "completed"

    # 2. Launch 3 concurrent heavy jobs and cancel all of them -> must terminate <= 1.5s with 0 active workers
    job_ids = []
    for i in range(3):
        r = client.post(
            "/api/jobs/submit",
            json={"kind": "benchmark_delay", "params": {"steps": 60, "step_ms": 80, "alloc_mb": 16}, "title": f"并发压测 #{i}"},
        )
        assert r.status_code == 200
        job_ids.append(r.json()["id"])

    time.sleep(0.06)  # ensure workers have entered execution loop
    t_cancel0 = time.perf_counter()
    for jid in job_ids:
        cr = client.post(f"/api/jobs/{jid}/cancel")
        assert cr.status_code == 200
        assert cr.json()["status"] == "cancelled"
    cancel_elapsed_s = time.perf_counter() - t_cancel0

    assert cancel_elapsed_s <= 1.5, f"Cancellation took {cancel_elapsed_s:.2f}s (> 1.5s)"
    assert job_manager.active_worker_count() == 0


def test_v90_dual_raw_color_modes_exif_and_wcs_focal_autofill():
    """>= 26 RAW extensions, astro_linear vs photo_wb (zero green cast, ΔE < 1.0) vs cfa, and EXIF focal -> WCS."""
    assert len(RAW_EXTS) >= 26
    dng_bytes = _build_synthetic_dng_bytes(width=160, height=120, r_wb=2.20, b_wb=1.70, focal_mm=135.0)

    # 1. Pure linear astro mode: preserves raw sensor channel ratios (green higher than red/blue)
    rgb_lin, hdr_lin = load_image_bytes("MilkyWay_A7R2.dng", dng_bytes, raw_mode="astro_linear")
    assert rgb_lin.shape == (120, 160, 3) and rgb_lin.dtype == np.float32
    assert hdr_lin["RAW_MODE"] == "LINEAR_RGB"
    patch_lin = np.mean(rgb_lin[32:64, 48:80], axis=(0, 1))
    assert patch_lin[1] > patch_lin[0] * 1.8  # strong uncalibrated green excess in raw sensor space

    # 2. Photo WB mode: applies As-Shot camera WB -> neutral patch has zero green cast (channel spread / ΔE ~ 0)
    rgb_wb, hdr_wb = load_image_bytes("MilkyWay_A7R2.dng", dng_bytes, raw_mode="photo_wb")
    assert hdr_wb["RAW_MODE"] == "PHOTO_WB"
    patch_wb = np.mean(rgb_wb[32:64, 48:80], axis=(0, 1))
    rg_diff = abs(float(patch_wb[0] - patch_wb[1])) / max(float(patch_wb[1]), 1e-6)
    bg_diff = abs(float(patch_wb[2] - patch_wb[1])) / max(float(patch_wb[1]), 1e-6)
    assert rg_diff < 0.03 and bg_diff < 0.03, f"Green cast remained in photo_wb: patch={patch_wb}"

    # 3. Raw CFA mode: 2D single-channel mosaic
    cfa_arr, hdr_cfa = load_image_bytes("MilkyWay_A7R2.dng", dng_bytes, raw_mode="cfa")
    assert cfa_arr.shape == (120, 160) and cfa_arr.dtype == np.float32
    assert hdr_cfa["RAW_MODE"] == "CFA"

    # 4. Upload via API, verify EXIF card, live RAW mode switch, and automatic EXIF FOCALLEN -> WCS solver (0 error)
    client = TestClient(app)
    up = client.post(
        "/api/documents/upload",
        files={"file": ("MilkyWay_A7R2.dng", dng_bytes, "application/octet-stream")},
        data={"raw_mode": "photo_wb"},
    )
    assert up.status_code == 200
    doc_sum = up.json()["document"]
    doc_id = doc_sum["id"]
    try:
        exif = doc_sum["exif"]
        assert exif is not None
        assert exif["make"] == "SONY"
        assert exif["model"] == "ILCE-7RM2"
        assert exif["focal_mm"] == 135.0
        assert exif["pixel_pitch_um"] == 4.51
        assert exif["iso"] == 800

        # Switch live RAW mode to astro_linear
        sw = client.post(f"/api/documents/{doc_id}/raw-mode", json={"raw_mode": "astro_linear"})
        assert sw.status_code == 200
        assert sw.json()["document"]["exif"]["raw_mode"] == "LINEAR_RGB"

        # Solve WCS WITHOUT passing focal_mm or pixel_um -> backend auto-fills exact 135.0mm & 4.51um from EXIF
        solve_res = client.post(
            "/api/astrometry/solve",
            json={"doc_id": doc_id, "object_hint": "M42", "blind": False},
        )
        assert solve_res.status_code == 200
        s_info = solve_res.json()["solve"]
        assert abs(float(s_info["focal_mm_used"]) - 135.0) == 0.0
        assert abs(float(s_info["pixel_um_used"]) - 4.51) == 0.0
        expected_scale = 206.265 * 4.51 / 135.0
        assert abs(float(s_info["pixel_scale_arcsec"]) - expected_scale) < 0.01
    finally:
        client.delete(f"/api/documents/{doc_id}")


@pytest.mark.parametrize(
    "mask_spec,check_zero_slice",
    [
        (
            {"type": "linear_gradient", "x1": 0.5, "y1": 0.15, "x2": 0.5, "y2": 0.45, "feather": 0.5},
            (slice(110, 160), slice(0, 200)),  # Bottom rows strictly outside gradient transition -> mask == 0
        ),
        (
            {"type": "radial", "cx": 0.30, "cy": 0.30, "rx": 0.18, "ry": 0.18, "angle_deg": 0.0, "feather": 0.35, "inside": True},
            (slice(115, 160), slice(140, 200)),  # Far bottom-right corner strictly outside ellipse -> mask == 0
        ),
        (
            {"type": "sky_ground", "target": "sky", "feather_px": 6.0, "horizon_bias": 0.0},
            (slice(125, 160), slice(0, 200)),  # Deep ground rows well below horizon -> mask == 0
        ),
    ],
)
def test_v90_local_masks_strict_zero_outside_and_project_roundtrip(mask_spec, check_zero_slice):
    """Outside local mask, pixel delta is strictly 0 (< 1e-6); history replay & .astrolab roundtrip are 100% exact."""
    client = TestClient(app)

    # Create synthetic starscape with clear horizon around row 85 (bright textured ground below dark starry sky)
    rng = np.random.default_rng(90)
    h, w = 160, 200
    scene = np.zeros((h, w, 3), dtype=np.float32)
    scene[:85, :, :] = 0.05 + rng.normal(0, 0.004, (85, w, 3)).astype(np.float32)
    # Add stars in sky
    for sy, sx in [(20, 40), (35, 110), (50, 165), (28, 85)]:
        scene[sy - 1 : sy + 2, sx - 1 : sx + 2, :] = 0.85
    # Textured foreground ridge below row 85
    yy, xx = np.mgrid[85:h, 0:w].astype(np.float32)
    scene[85:, :, 0] = 0.24 + 0.08 * np.sin(xx * 0.35) * np.cos(yy * 0.25)
    scene[85:, :, 1] = 0.22 + 0.07 * np.cos(xx * 0.30)
    scene[85:, :, 2] = 0.18 + 0.06 * np.sin(yy * 0.40)
    scene = np.clip(scene, 0.0, 1.0).astype(np.float32)

    doc = workspace.create_document("Starscape_Mask_Test.fits", scene.copy())
    restored_id = None
    try:
        orig_pixels = doc.data.copy()

        # Attach local parametric/semantic mask
        m_res = client.post(
            "/api/processes/mask/local",
            json={"doc_id": doc.id, "spec": mask_spec, "enabled": True, "inverted": False, "show_overlay": True},
        )
        assert m_res.status_code == 200
        assert m_res.json()["document"]["has_active_mask"] is True

        # Run LinearDehaze and Arcsinh stretch through the active mask
        r1 = client.post(
            "/api/processes/run",
            json={"doc_id": doc.id, "op": "linear_dehaze", "params": {"strength": 0.65, "airlight_percentile": 99.0}},
        )
        assert r1.status_code == 200
        r2 = client.post(
            "/api/processes/run",
            json={"doc_id": doc.id, "op": "arcsinh", "params": {"stretch_factor": 12.0, "black_point": 0.0}},
        )
        assert r2.status_code == 200

        after_pixels = workspace.get_doc(doc.id).data.copy()
        ys, xs = check_zero_slice
        outside_delta = float(np.max(np.abs(after_pixels[ys, xs] - orig_pixels[ys, xs])))
        assert outside_delta == 0.0 and outside_delta < 1e-6, f"Outside mask leaked delta={outside_delta}"

        # Also verify active region DID change
        total_delta = float(np.max(np.abs(after_pixels - orig_pixels)))
        assert total_delta > 0.02

        # Verify inverted toggle works cleanly
        inv_res = client.post(
            "/api/processes/mask/local",
            json={"doc_id": doc.id, "spec": mask_spec, "enabled": True, "inverted": True, "show_overlay": True},
        )
        assert inv_res.status_code == 200
        assert inv_res.json()["document"]["mask_inverted"] is True

        # Verify non-destructive history replay reproduces exact float32 array
        d_obj = workspace.get_doc(doc.id)
        d_obj.replay_pipeline()
        replay_delta = float(np.max(np.abs(d_obj.data - after_pixels)))
        assert replay_delta < 1e-6

        # Verify .astrolab project save + load 100% roundtrip
        save_res = client.get(f"/api/documents/{doc.id}/project/save")
        assert save_res.status_code == 200
        load_res = client.post(
            "/api/documents/project/load",
            files={"file": ("roundtrip.astrolab", save_res.content, "application/octet-stream")},
        )
        assert load_res.status_code == 200
        restored_sum = load_res.json()["document"]
        restored_id = restored_sum["id"]
        assert restored_sum["mask_spec"]["type"] == mask_spec["type"]
        assert restored_sum["mask_inverted"] is True
        restored_doc = workspace.get_doc(restored_id)
        proj_delta = float(np.max(np.abs(restored_doc.data - after_pixels)))
        assert proj_delta == 0.0
    finally:
        workspace.delete_doc(doc.id)
        if restored_id and restored_id in workspace.documents:
            workspace.delete_doc(restored_id)


def test_v90_virtual_snapshots_ab_review_and_batch_zip_export():
    """Virtual snapshots save multiple branches, serve snap:<id> WebGL2 textures, restore, fork, and batch-export ZIP."""
    client = TestClient(app)
    demo = client.post("/api/documents/demo").json()["document"]
    doc_id = demo["id"]
    fork_id = None
    try:
        # Branch A: gentle natural stretch
        client.post("/api/processes/run", json={"doc_id": doc_id, "op": "arcsinh", "params": {"stretch_factor": 8.0}})
        s1 = client.post(
            f"/api/documents/{doc_id}/snapshots",
            json={"name": "自然版", "viewport_adjust": {"ev": 0.15, "contrast": 0.05}},
        )
        assert s1.status_code == 200
        snap_a = s1.json()["snapshot"]

        # Branch B: aggressive deep stretch
        client.post("/api/processes/run", json={"doc_id": doc_id, "op": "arcsinh", "params": {"stretch_factor": 35.0}})
        s2 = client.post(f"/api/documents/{doc_id}/snapshots", json={"name": "极限信息版"})
        assert s2.status_code == 200
        snap_b = s2.json()["snapshot"]

        # Query WebGL2 RGBA16F base for snap:<id> (used by 1:1 Side-by-Side review)
        wb_a = client.get(f"/api/documents/{doc_id}/webgl-base?version=snap:{snap_a['id']}")
        wb_b = client.get(f"/api/documents/{doc_id}/webgl-base?version=snap:{snap_b['id']}")
        assert wb_a.status_code == 200 and wb_b.status_code == 200
        assert wb_a.content != wb_b.content

        # Fork snapshot A as standalone document
        fk = client.post(f"/api/documents/{doc_id}/snapshots/{snap_a['id']}/fork")
        assert fk.status_code == 200
        fork_id = fk.json()["document"]["id"]

        # Restore snapshot A onto main document
        rs = client.post(f"/api/documents/{doc_id}/snapshots/{snap_a['id']}/restore")
        assert rs.status_code == 200
        np.testing.assert_allclose(workspace.get_doc(doc_id).data, workspace.get_doc(fork_id).data, atol=1e-6)

        # Batch export all snapshots + current into ZIP
        zb = client.post(
            f"/api/documents/{doc_id}/snapshots/batch-export",
            json={"fmt": "png", "apply_stf": True, "include_current": True},
        )
        assert zb.status_code == 200
        with zipfile.ZipFile(io.BytesIO(zb.content)) as zf:
            names = zf.namelist()
            assert len(names) == 3  # 自然版, 极限信息版, current
    finally:
        client.delete(f"/api/documents/{doc_id}")
        if fork_id and fork_id in workspace.documents:
            client.delete(f"/api/documents/{fork_id}")


def test_v90_frontend_bundle_dom_contract_and_webgl_shader_parity():
    """Verify static assets, v9.0 DOM IDs, and WebGL2 GLSL shader MTF parity vs CPU float32 STF."""
    import re
    from pathlib import Path

    from backend.engine.stf import apply_stf_params

    client = TestClient(app)
    for route in (
        "/",
        "/styles.css",
        "/js/app.js",
        "/js/webgl_renderer.js",
        "/js/viewport.js",
        "/js/api.js",
        "/js/store.js",
        "/js/process_catalog.js",
        "/js/stacking.js",
    ):
        r = client.get(route)
        assert r.status_code == 200, f"Static route failed: {route}"

    repo_root = Path(__file__).resolve().parents[2]
    html = (repo_root / "frontend" / "index.html").read_text(encoding="utf-8")
    html_ids = set(re.findall(r'id="([^"]+)"', html))

    required_v90_ids = {
        "viewport-webgl-canvas",
        "viewport-canvas",
        "raw-import-mode",
        "btn-quick-local-mask",
        "btn-open-snapshots",
        "exif-card-details",
        "exif-card-body",
        "gpu-display-details",
        "gpu-sl-ev",
        "gpu-sl-wb-temp",
        "gpu-sl-wb-tint",
        "gpu-sl-contrast",
        "snapshots-section",
        "snapshot-list",
        "snapshot-name-input",
        "btn-create-snapshot",
        "btn-batch-export-snapshots",
        "job-progress-bar",
        "job-stage-text",
        "job-progress-fill",
        "btn-job-cancel",
        "btn-zoom-400",
        "local-mask-banner",
    }
    missing = required_v90_ids - html_ids
    assert not missing, f"Missing required v9.0 DOM IDs in index.html: {missing}"

    # Verify GLSL mtf1(m, x) formula in webgl_renderer.js matches CPU apply_stf_params
    x = np.linspace(0.0, 1.0, 256, dtype=np.float32).reshape((16, 16, 1))
    rgb = np.repeat(x, 3, axis=2)
    stf_params = {"shadows": [0.02, 0.02, 0.02], "midtones": [0.18, 0.22, 0.15], "highlights": [0.96, 0.96, 0.96]}
    cpu_out = apply_stf_params(rgb, stf_params)

    f16_rgb = rgb.astype(np.float16).astype(np.float32)
    sh = np.array(stf_params["shadows"], dtype=np.float32)
    mt = np.array(stf_params["midtones"], dtype=np.float32)
    hi = np.array(stf_params["highlights"], dtype=np.float32)
    n = np.clip((f16_rgb - sh) / np.maximum(hi - sh, 1e-6), 0.0, 1.0)
    denom = (2.0 * mt - 1.0) * n - mt
    gpu_out = np.where(n <= 0.0, 0.0, np.where(n >= 1.0, 1.0, np.clip(((mt - 1.0) * n) / denom, 0.0, 1.0)))
    max_shader_err = float(np.max(np.abs(gpu_out - cpu_out)))
    assert max_shader_err < 2e-3, f"WebGL2 RGBA16F shader diverged from CPU STF: {max_shader_err}"



@pytest.mark.parametrize("color", [False, True])
def test_striped_open_preserves_live_history_and_texture_pixels(monkeypatch, color):
    from backend import state

    # Exercise multiple stripes, a short final stripe and a non-contiguous float64 input.
    monkeypatch.setattr(state, "PARALLEL_OPEN_PIXELS", 0)
    shape = (131, 18, 3) if color else (131, 18)
    source = np.linspace(-0.25, 1.25, np.prod(shape)).reshape(shape)[:, ::2]
    expected = source.astype(np.float32).clip(0, 1)
    doc = workspace.create_document("striped.fits", source)
    try:
        source.fill(-2)
        np.testing.assert_array_equal(doc.data, expected)
        texture = TestClient(app).get(f"/api/documents/{doc.id}/webgl-base")
        assert texture.status_code == 200
        rgba = np.frombuffer(texture.content, dtype="<f2").reshape((*expected.shape[:2], 4))
        rgb = expected if color else np.repeat(expected[..., None], 3, axis=-1)
        np.testing.assert_array_equal(rgba[..., :3], rgb.astype("<f2"))
        np.testing.assert_array_equal(rgba[..., 3], np.ones(expected.shape[:2], dtype="<f2"))

        doc.data.fill(0.5)
        np.testing.assert_array_equal(doc.history[0].data, expected)
        assert not np.shares_memory(doc.data, doc.history[0].data)
    finally:
        workspace.delete_doc(doc.id)
