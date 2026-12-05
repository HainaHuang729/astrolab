"""Unit and FastAPI integration tests for AstroLab Batch 1 Nightscape Engine Pack."""

from __future__ import annotations

import cv2
import numpy as np
from fastapi.testclient import TestClient
from scipy.ndimage import label as nd_label

from backend.engine.advanced import orton_dream_glow
from backend.engine.background import abe, auto_background_samples, gradient_correction
from backend.engine.color import widefield_defringe
from backend.engine.denoise_sharpen import round_edge_stars, separate_stars, thin_faint_stars
from backend.engine.mask import (
    create_color_mask,
    create_ha_emission_mask,
    create_sky_ground_mask,
    create_treeline_alpha_mask,
)
from backend.engine.starscape_stack import align_ground_frame, composite_nightscape
from backend.main import app
from backend.state import workspace


def _measure_blob_ecc(patch: np.ndarray, bg: float) -> float:
    lum = 0.2126 * patch[..., 0] + 0.7152 * patch[..., 1] + 0.0722 * patch[..., 2]
    bw = lum > bg + 0.08
    lbl, n = nd_label(bw)
    best_ecc = 0.0
    for i in range(1, n + 1):
        ys, xs = np.where(lbl == i)
        if len(ys) < 4:
            continue
        w = np.maximum(lum[ys, xs] - bg, 1e-5)
        ym, xm = np.sum(ys * w) / w.sum(), np.sum(xs * w) / w.sum()
        cyy = np.sum(w * (ys - ym) ** 2) / w.sum() + 1.0 / 12.0
        cxx = np.sum(w * (xs - xm) ** 2) / w.sum() + 1.0 / 12.0
        cxy = np.sum(w * (ys - ym) * (xs - xm)) / w.sum()
        tr = cxx + cyy
        det = np.sqrt(max(0.0, (cxx - cyy) ** 2 + 4.0 * cxy * cxy))
        l1 = max(1e-5, 0.5 * (tr + det))
        l2 = max(1e-5, 0.5 * (tr - det))
        best_ecc = max(best_ecc, float(np.sqrt(max(0.0, 1.0 - l2 / l1))))
    return best_ecc


def test_ha_emission_mask_rejects_warm_golden_dust():
    img = np.full((128, 128, 3), np.array([0.12, 0.14, 0.18], dtype=np.float32))
    # Genuine H-alpha red patch (top-left)
    img[18:50, 18:50] = np.array([0.55, 0.25, 0.28], dtype=np.float32)
    # Warm golden Sagittarius dust patch (bottom-right)
    img[76:110, 76:110] = np.array([0.45, 0.38, 0.24], dtype=np.float32)

    m = create_ha_emission_mask(img, pre_sigma=2.0, diffuse_sigma=4.0)
    assert m.shape == (128, 128) and m.dtype == np.float32
    assert float(m[34, 34]) > 0.70
    assert float(m[93, 93]) < 0.05
    assert float(m[10, 110]) < 0.02

    m_preset = create_color_mask(img, hue_preset="red_ha_diffuse", blur_sigma=1.5)
    assert float(m_preset[34, 34]) > 0.70
    assert float(m_preset[93, 93]) < 0.05


def test_widefield_defringe_stars_and_full_image():
    # Stars-only layer: purple LoCA star + electric blue dot + white star
    stars = np.zeros((64, 64, 3), dtype=np.float32)
    stars[16, 16] = [0.46, 0.30, 0.54]  # magenta/purple LoCA
    stars[16, 48] = [0.16, 0.22, 0.65]  # electric blue dot
    stars[48, 32] = [0.80, 0.80, 0.80]  # neutral white star

    st_fixed = widefield_defringe(stars, purple_strength=0.90, blue_compress=0.80, stars_only_mode=True)
    # Purple dip removed
    assert min(st_fixed[16, 16, 0], st_fixed[16, 16, 2]) - st_fixed[16, 16, 1] < 0.03
    # Blue excess compressed sharply
    assert st_fixed[16, 48, 2] - max(st_fixed[16, 48, 0], st_fixed[16, 48, 1]) < 0.14
    # Neutral white star preserved
    assert np.allclose(st_fixed[48, 32], stars[48, 32], atol=1e-4)

    # Full sky image: cool slate sky + crimson Ha + purple & electric-blue star halos
    sky = np.full((128, 128, 3), np.array([0.13, 0.14, 0.17], dtype=np.float32))
    sky[44:80, 44:80] = np.array([0.52, 0.23, 0.25], dtype=np.float32)  # H-alpha nebula
    yy, xx = np.mgrid[0:128, 0:128]
    # Wide purple halo at (20, 20)
    r_p = np.hypot(xx - 20, yy - 20)
    sky[r_p <= 4.0] = np.maximum(sky[r_p <= 4.0], np.array([0.45, 0.28, 0.58], dtype=np.float32))
    # Wide electric-blue halo at (20, 100)
    r_b = np.hypot(xx - 100, yy - 20)
    sky[r_b <= 4.0] = np.maximum(sky[r_b <= 4.0], np.array([0.15, 0.20, 0.62], dtype=np.float32))

    sky_fixed = widefield_defringe(sky, purple_strength=0.90, blue_compress=0.80, protect_ha=True, stars_only_mode=False)
    assert sky_fixed[20, 20, 2] - sky_fixed[20, 20, 1] < 0.12
    assert sky_fixed[20, 100, 2] - max(sky_fixed[20, 100, 0], sky_fixed[20, 100, 1]) < 0.15
    # H-alpha red and cool slate sky remain untouched
    assert float(sky_fixed[62, 62, 0] - sky_fixed[62, 62, 1]) > 0.24
    assert np.allclose(sky_fixed[110, 110], sky[110, 110], atol=1e-4)


def test_round_edge_stars_and_separate_stars_edge_halo():
    h, w = 160, 160
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    stars = np.zeros((h, w, 3), dtype=np.float32)

    # Central elongated ellipse (should remain UNTOUCHED inside inner_radius=0.52)
    c_blob = np.exp(-0.5 * (((xx - 80) / 3.0) ** 2 + ((yy - 80) / 1.0) ** 2))
    # Top-left corner coma streak (y=12, x=12)
    tl_blob = np.exp(-0.5 * ((((xx - 12) + (yy - 12)) / 5.5) ** 2 + (((xx - 12) - (yy - 12)) / 1.2) ** 2))
    # Top-right corner coma streak (y=12, x=148)
    tr_blob = np.exp(-0.5 * ((((xx - 148) - (yy - 12)) / 5.5) ** 2 + (((xx - 148) + (yy - 12)) / 1.2) ** 2))

    for ch, gain in enumerate((0.85, 0.85, 0.95)):
        stars[..., ch] = np.clip((c_blob + tl_blob + tr_blob) * gain, 0.0, 1.0)

    ecc_tl_before = _measure_blob_ecc(stars[:30, :30], bg=0.0)
    ecc_tr_before = _measure_blob_ecc(stars[:30, 130:], bg=0.0)
    assert ecc_tl_before > 0.85 and ecc_tr_before > 0.85

    rounded = round_edge_stars(stars, strength=1.0, inner_radius=0.50, core_sigma=1.2)
    ecc_tl_after = _measure_blob_ecc(rounded[:30, :30], bg=0.0)
    ecc_tr_after = _measure_blob_ecc(rounded[:30, 130:], bg=0.0)
    assert ecc_tl_after < 0.45
    assert ecc_tr_after < 0.45
    # Central star remains virtually identical
    assert float(np.max(np.abs(rounded[70:90, 70:90] - stars[70:90, 70:90]))) < 1e-4

    # Full-image mode + separate_stars edge_halo_radius=0 vs 6
    full = np.clip(0.14 + stars * 0.80, 0.0, 1.0)
    full_rounded = round_edge_stars(full, strength=1.0, inner_radius=0.50, core_sigma=1.2)
    assert _measure_blob_ecc(full_rounded[:30, :30], bg=0.14) < 0.55

    sl0, st0 = separate_stars(full, sensitivity=3.5, halo_radius=2, edge_halo_radius=0)
    sl_def, st_def = separate_stars(full, sensitivity=3.5, halo_radius=2)
    assert np.array_equal(sl0, sl_def) and np.array_equal(st0, st_def)

    sl_wide, _ = separate_stars(full, sensitivity=3.5, halo_radius=2, edge_halo_radius=6)
    # Corner wide extraction pulls slightly more outer coma wings out of starless
    assert float(np.sum(sl_wide[:30, :30] - 0.14)) <= float(np.sum(sl0[:30, :30] - 0.14)) + 1e-3


def test_thin_faint_stars_and_orton_dream_glow():
    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    stars = np.zeros((h, w, 3), dtype=np.float32)
    bright = 0.85 * np.exp(-0.5 * (((xx - 32) ** 2 + (yy - 32) ** 2) / 2.2 ** 2))
    faint = 0.09 * np.exp(-0.5 * (((xx - 92) ** 2 + (yy - 92) ** 2) / 1.5 ** 2))
    stars[..., 0] = stars[..., 1] = stars[..., 2] = np.clip(bright + faint, 0.0, 1.0)

    thinned = thin_faint_stars(stars, amount=0.80, magnitude_pivot=0.18)
    assert float(thinned[32, 32, 0]) > 0.72
    assert float(thinned[92, 92, 0]) < 0.045

    full = np.clip(0.15 + stars, 0.0, 1.0)
    full_thinned = thin_faint_stars(full, amount=0.75, magnitude_pivot=0.18)
    assert float(full_thinned[92, 92, 0]) < float(full[92, 92, 0]) - 0.02

    # Orton dream glow on RGB and mono
    neb = np.full((96, 96, 3), 0.10, dtype=np.float32)
    neb[32:64, 32:64] = 0.45
    glow = orton_dream_glow(neb, amount=0.30, radius_mid=6.0, radius_wide=16.0, star_bloom=0.15)
    assert glow.shape == neb.shape
    # Halo spreads smoothly outside bright core while keeping dark corner floor quiet
    assert float(glow[28, 48, 0]) > float(neb[28, 48, 0]) + 0.01
    assert float(glow[2, 2, 0]) < 0.12

    glow_mono = orton_dream_glow(neb[..., 0], amount=0.25, radius_mid=6.0, radius_wide=14.0, star_bloom=0.1)
    assert glow_mono.shape == (96, 96) and glow_mono.dtype == np.float32


def test_registry_api_and_history_replay():
    workspace.documents.clear()
    client = TestClient(app)

    cat_res = client.get("/api/processes/catalog")
    assert cat_res.status_code == 200
    ids = {p["id"] for p in cat_res.json()["processes"]}
    for op_id in ("widefield_defringe", "round_edge_stars", "thin_faint_stars", "orton_dream_glow"):
        assert op_id in ids

    doc_id = client.post("/api/documents/demo").json()["document"]["id"]

    # Create diffuse Ha color mask
    mk_res = client.post(
        "/api/processes/mask/create",
        json={"doc_id": doc_id, "mode": "color", "hue_preset": "red_ha_diffuse", "auto_attach": False},
    )
    assert mk_res.status_code == 200

    # StarSeparate with edge_halo_radius
    sep_res = client.post(
        "/api/processes/star-separate",
        json={"doc_id": doc_id, "sensitivity": 3.2, "halo_radius": 2, "edge_halo_radius": 5},
    )
    assert sep_res.status_code == 200
    assert len(sep_res.json()["created_documents"]) == 2

    # Run all 4 registered processes via /api/processes/run
    for op_id, params in [
        ("widefield_defringe", {"purple_strength": 0.85, "blue_compress": 0.7}),
        ("round_edge_stars", {"strength": 0.85, "core_sigma": 1.2}),
        ("thin_faint_stars", {"amount": 0.5, "magnitude_pivot": 0.18}),
        ("orton_dream_glow", {"amount": 0.22, "radius_mid": 8.0, "radius_wide": 20.0}),
    ]:
        r = client.post("/api/processes/run", json={"doc_id": doc_id, "op": op_id, "params": params})
        assert r.status_code == 200, (op_id, r.text)

    # Verify history step re-edit works on newly registered op (step index 1 = widefield_defringe)
    edit_res = client.post(
        f"/api/documents/{doc_id}/history/1/edit",
        json={"params": {"purple_strength": 0.4, "blue_compress": 0.3, "protect_ha": True, "stars_only_mode": False}},
    )
    assert edit_res.status_code == 200


def test_treeline_alpha_mask_srgb_rejects_linear_bleed():
    h, w = 160, 192
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Linear nightscape image: sky ~0.045, forest ~0.004, serrated spires with backlit gap
    ridge = 82.0 - 12.0 * np.sin(xx[0] * 0.14)
    img = np.full((h, w, 3), 0.045, dtype=np.float32)
    is_tree = yy >= ridge[None, :]
    img[is_tree] = 0.004
    # Serrated backlit semi-transparent pine edge (linear bleed ~0.011 -> sRGB ~0.105)
    near_edge = (np.abs(yy - ridge[None, :]) <= 1.5) & is_tree
    img[near_edge] = 0.011

    alpha, est_ridge, info = create_treeline_alpha_mask(img, assume_linear=None)
    assert info["used_srgb_transfer"] is True
    assert alpha.shape == (h, w) and est_ridge.shape == (w,)
    # Upper sky is solidly 1.0, deep forest is cleanly 0.0
    assert float(np.min(alpha[:40, :])) > 0.99
    assert float(np.max(alpha[115:, :])) < 0.02
    # Also test create_sky_ground_mask(..., refine_treeline=True)
    refined, r_info = create_sky_ground_mask(img, refine_treeline=True)
    assert r_info.get("refine_treeline") is True
    assert float(np.min(refined[:40, :])) > 0.99


def test_align_ground_frame_ignores_upper_tree_sway():
    rng = np.random.default_rng(7)
    h, w = 160, 192
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Broadband rock ground texture in lower half [105..160] + swaying upper trees
    noise_base = rng.normal(0.0, 0.04, (h + 16, w + 16)).astype(np.float32)
    noise_tex = cv2.GaussianBlur(noise_base, (0, 0), sigmaX=1.4)
    rock_ref = 0.12 + 0.04 * np.sin(xx * 0.27) * np.cos(yy * 0.31) + noise_tex[8 : 8 + h, 8 : 8 + w]
    trees_ref = 0.06 + 0.05 * np.sin(xx * 0.35) * np.cos(yy * 0.25)
    ref = np.where(yy > 105, rock_ref, trees_ref)[..., None].repeat(3, axis=2).astype(np.float32)
    ref = np.clip(ref, 0.0, 1.0)

    # Identical ground + strongly swayed upper trees -> MUST lock shift to ~0 and skip warp!
    trees_sway = 0.06 + 0.05 * np.sin((xx - 5.0) * 0.35) * np.cos(yy * 0.25)
    mov_sway = np.clip(np.where(yy > 105, rock_ref, trees_sway)[..., None].repeat(3, axis=2), 0.0, 1.0).astype(np.float32)
    aligned0, info0 = align_ground_frame(ref, mov_sway)
    assert info0["skipped_warp"] is True
    assert abs(info0["shift_x_px"]) < 0.35 and abs(info0["shift_y_px"]) < 0.35

    # Known ground shift (+3 px in x, -2 px in y) -> estimated alignment should recover (-3, +2)
    rock_shifted = (
        0.12
        + 0.04 * np.sin((xx - 3.0) * 0.27) * np.cos((yy + 2.0) * 0.31)
        + noise_tex[8 + 2 : 8 + 2 + h, 8 - 3 : 8 - 3 + w]
    )
    mov_shifted = np.clip(np.where(yy > 105, rock_shifted, trees_sway)[..., None].repeat(3, axis=2), 0.0, 1.0).astype(np.float32)
    aligned1, info1 = align_ground_frame(ref, mov_shifted)
    assert info1["skipped_warp"] is False
    assert abs(info1["shift_x_px"] - (-3.0)) < 0.45
    assert abs(info1["shift_y_px"] - 2.0) < 0.45
    assert float(np.mean(np.abs(aligned1[120:142, 24:168] - ref[120:142, 24:168]))) < 0.02


def test_composite_nightscape_2frame_canopy_clamp_and_horizon_veil():
    rng = np.random.default_rng(11)
    h, w = 160, 192
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    # Clean night sky frame with bright twilight gradient + stars
    sky = np.full((h, w, 3), np.array([0.09, 0.11, 0.15], dtype=np.float32))
    sky[25, 96] = [0.85, 0.85, 0.92]

    # Foreground with blue sky-bleed rim (~25% bleed) right below ridge y=85
    ridge = np.full(w, 85.0, dtype=np.float32)
    fg = np.full((h, w, 3), np.array([0.09, 0.11, 0.15], dtype=np.float32))
    fg[yy >= ridge[None, :]] = np.array([0.025, 0.028, 0.026], dtype=np.float32)
    fg[96:, :] += rng.normal(0.0, 0.008, fg[96:, :].shape).astype(np.float32)
    # Canopy tips [86..91] pick up blue sky bleed (~[0.038, 0.044, 0.068]) while still predominantly tree
    fg[86:91, :] = np.array([0.038, 0.044, 0.068], dtype=np.float32)
    fg = np.clip(fg, 0.0, 1.0)

    out_unclamped, _ = composite_nightscape(
        sky, fg, canopy_clamp=0.0, forest_denoise=0.75, horizon_veil=0.14, assume_linear=False
    )
    out, info = composite_nightscape(
        sky,
        fg,
        canopy_clamp=0.95,
        forest_denoise=0.75,
        horizon_veil=0.14,
        assume_linear=False,
    )
    assert out.shape == (h, w, 3)
    # Canopy rim blue bleed is reduced monotonically by clamping without creating white/black rings
    rim_blue_unclamped = float(np.mean(out_unclamped[87:90, 40:150, 2]))
    rim_blue_clamped = float(np.mean(out[87:90, 40:150, 2]))
    assert rim_blue_clamped < rim_blue_unclamped - 0.005
    # Horizon veil decreases smoothly moving upward from ridge
    veil_low = float(np.mean(out[76:80, 120:160]))
    veil_high = float(np.mean(out[10:20, 120:160]))
    assert veil_low >= veil_high


def test_composite_nightscape_3frame_subject_and_vertical_pano():
    h_sky, h_fg, w = 180, 160, 192
    yy_s, xx_s = np.mgrid[0:h_sky, 0:w].astype(np.float32)
    sky = np.full((h_sky, w, 3), np.array([0.11, 0.13, 0.17], dtype=np.float32))
    # Sky frame has bottom trees starting at y=155
    sky[155:, :] = np.array([0.02, 0.025, 0.02], dtype=np.float32)
    # Star in upper valley gap at y=60
    sky[58:63, 94:99] = np.array([0.85, 0.85, 0.90], dtype=np.float32)

    yy_f, xx_f = np.mgrid[0:h_fg, 0:w].astype(np.float32)
    # Foreground ridge peaks at y=80 (valley at x=96 reaches y=90)
    fg = np.full((h_fg, w, 3), np.array([0.11, 0.13, 0.17], dtype=np.float32))
    fg[yy_f >= 80.0] = np.array([0.03, 0.035, 0.03], dtype=np.float32)
    fg[120:145, :] += (0.04 * np.sin(xx_f[120:145, :] * 0.3) * np.cos(yy_f[120:145, :] * 0.3))[..., None]
    fg = np.clip(fg, 0.0, 1.0)

    # Subject frame: darker trousers [118..148, 88..104] + warm lantern glow around (96, 125)
    subj = fg.copy()
    subj[118:148, 88:104] = np.array([0.008, 0.008, 0.010], dtype=np.float32)
    r_lan = np.hypot(xx_f - 96.0, yy_f - 125.0)
    subj += (0.65 * np.exp(-0.5 * (r_lan / 6.0) ** 2))[..., None] * np.array([1.0, 0.65, 0.25], dtype=np.float32)
    subj = np.clip(subj, 0.0, 1.0)

    # Request pitch_offset=45 and an overly large pitch_offset=500 (must clamp safely!)
    out, info = composite_nightscape(
        sky,
        fg,
        subj,
        pitch_offset=45,
        horizon_veil=0.10,
        subject_ellipse={"cx": 0.50, "cy": 0.83, "rx": 0.05, "ry": 0.10, "feather": 0.25},
        assume_linear=False,
    )
    assert info["effective_pitch_offset"] == 45
    assert out.shape == (h_fg + 45, w, 3)
    # Lantern warm glow survives in composite
    assert float(out[125 + 45, 96, 0]) > 0.50
    # Solid dark trousers preserved via subject_ellipse instead of Lighten erasing dark clothing
    assert float(out[140 + 45, 96, 0]) < 0.06

    out_clamped, info_clamped = composite_nightscape(sky, fg, pitch_offset=500, assume_linear=False)
    assert info_clamped["effective_pitch_offset"] <= info_clamped["max_safe_pitch_offset"]
    assert out_clamped.shape[0] == h_fg + info_clamped["effective_pitch_offset"]


def test_v95_nightscape_composite_api_endpoint():
    workspace.documents.clear()
    client = TestClient(app)
    sky = np.full((128, 160, 3), np.array([0.10, 0.12, 0.16], dtype=np.float32))
    fg = sky.copy()
    fg[68:, :] = np.array([0.025, 0.03, 0.028], dtype=np.float32)
    subj = fg.copy()
    subj[92:104, 74:86] = np.array([0.75, 0.50, 0.20], dtype=np.float32)

    d_sky = workspace.create_document("Sky_Stack.fits", sky, stf_enabled=False)
    d_fg = workspace.create_document("Forest_Stack.fits", fg, stf_enabled=False)
    d_subj = workspace.create_document("Lantern_Subj.fits", subj, stf_enabled=False)

    res = client.post(
        "/api/v95/nightscape/composite",
        json={
            "sky_doc_id": d_sky.id,
            "ground_doc_id": d_fg.id,
            "subject_doc_id": d_subj.id,
            "pitch_offset": 20,
            "canopy_clamp": 0.85,
            "forest_denoise": 0.60,
            "horizon_veil": 0.12,
            "assume_linear": False,
        },
    )
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["document"]["height"] == 148
    assert payload["composite_info"]["effective_pitch_offset"] == 20
    # Also verify refine_treeline works through /api/processes/mask/create
    m_res = client.post(
        "/api/processes/mask/create",
        json={"doc_id": d_fg.id, "mode": "sky_ground", "refine_treeline": True, "auto_attach": False},
    )
    assert m_res.status_code == 200, m_res.text


def test_sky_masked_gradient_correction_and_abe_protects_ground():
    h, w = 160, 192
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Sky in upper half [0..92] with strong LP gradient from left (0.28) to right (0.08)
    lp_grad = 0.08 + 0.20 * (1.0 - xx / float(w - 1)) + 0.04 * (yy / 92.0)
    sky_layer = np.stack([lp_grad * 1.05, lp_grad * 0.96, lp_grad * 0.90], axis=-1).astype(np.float32)
    # Foreground forest in lower half [95..160]
    img = sky_layer.copy()
    img[95:, :] = np.array([0.022, 0.026, 0.024], dtype=np.float32)

    samples = auto_background_samples(img, grid_x=8, grid_y=6, box_radius=8, protect_ground=True)
    assert len(samples) >= 4
    # None of the sampled boxes may overlap the dark forest ground
    assert all(s["y"] + s["radius"] < 105 for s in samples)

    sky_std_before = float(np.std(img[:80, :, 0]))
    gc_out, _ = gradient_correction(img, protect_ground=True)
    abe_out, _ = abe(img, degree=2, protect_ground=True)

    # Sky light-pollution gradient is strongly flattened
    assert float(np.std(gc_out[:80, :, 0])) < sky_std_before * 0.30
    assert float(np.std(abe_out[:80, :, 0])) < sky_std_before * 0.25
    # Deep forest foreground remains completely intact
    assert float(np.max(np.abs(gc_out[115:, :] - img[115:, :]))) < 1e-4
    assert float(np.max(np.abs(abe_out[115:, :] - img[115:, :]))) < 1e-4


def test_nightscape_milkyway_auto_preset_api():
    workspace.documents.clear()
    client = TestClient(app)
    doc_id = client.post("/api/documents/demo").json()["document"]["id"]
    res = client.post(
        "/api/processes/auto-pipeline",
        json={"doc_id": doc_id, "preset": "nightscape_milkyway"},
    )
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["preset"] == "广域银河星野一键精修"
    hist_ops = [h["op"] for h in payload["document"]["history"] if h.get("op")]
    assert hist_ops == [
        "gradient_correction",
        "mas",
        "widefield_defringe",
        "round_edge_stars",
        "thin_faint_stars",
        "orton_dream_glow",
    ]
