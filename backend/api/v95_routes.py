"""FastAPI routes for AstroLab v9.5: Planetary Lucky Imaging, Sky-Ground Dual Stack, Dynamic Palette & Gaia Packs."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from backend.engine.lucky_imaging import (
    SERSequenceReader,
    load_video_frames,
    run_lucky_imaging_pipeline,
)
from backend.engine.palette_live import GaiaRegionalPackManager, mix_dynamic_narrowband
from backend.engine.starscape_stack import composite_nightscape, run_sky_ground_dual_stack
from backend.engine.v95_benchmarks import run_v95_benchmark_checks
from backend.state import workspace

router = APIRouter(prefix="/api/v95", tags=["v95"])

REPO_ROOT = Path(__file__).resolve().parents[2]
_USER_DATA_ENV = os.environ.get("ASTROLAB_USER_DATA_DIR")
if _USER_DATA_ENV:
    GAIA_PACK_DIR = Path(_USER_DATA_ENV).expanduser().resolve() / "data" / "gaia_packs"
elif os.access(REPO_ROOT, os.W_OK):
    GAIA_PACK_DIR = REPO_ROOT / "data" / "gaia_packs"
else:
    GAIA_PACK_DIR = Path.home() / "Library" / "Application Support" / "AstroLab" / "data" / "gaia_packs"


class DynamicPaletteRequest(BaseModel):
    doc_id: str | None = None
    sii_doc_id: str | None = None
    ha_doc_id: str | None = None
    oiii_doc_id: str | None = None
    mode: str = "foraxx"
    sii_weight: float = 1.15
    ha_weight: float = 1.0
    oiii_weight: float = 1.25
    foraxx_power: float = 1.0
    scnr_green: float = 0.35
    highlight_compress: float = 0.25
    commit: bool = True


class GaiaPackInstallRequest(BaseModel):
    pack_id: str
    star_count: int = Field(default=800, ge=100, le=20000)


class StarscapeDocsRequest(BaseModel):
    doc_ids: list[str]
    feather_px: float = 12.0
    horizon_bias: float = 0.0
    sigma_clip: float = 2.6


class NightscapeCompositeRequest(BaseModel):
    sky_doc_id: str
    ground_doc_id: str
    subject_doc_id: str | None = None
    pitch_offset: int = Field(default=0, ge=0, le=6000)
    horizon_bias: float = Field(default=0.0, ge=-0.5, le=0.5)
    low_frac: float = Field(default=0.025, ge=0.0, le=0.35)
    high_frac: float = Field(default=0.50, ge=0.10, le=0.95)
    feather_sigma: float = Field(default=0.8, ge=0.0, le=5.0)
    forest_denoise: float = Field(default=0.65, ge=0.0, le=1.0)
    canopy_clamp: float = Field(default=0.85, ge=0.0, le=1.0)
    horizon_veil: float = Field(default=0.12, ge=0.0, le=0.60)
    subject_align: bool = True
    subject_chroma_denoise: float = Field(default=0.60, ge=0.0, le=1.0)
    subject_sharpen: float = Field(default=0.25, ge=0.0, le=1.5)
    subject_ellipse: dict[str, float] | None = None
    assume_linear: bool | None = None


@router.post("/lucky/stack")
async def stack_lucky_imaging_upload(
    files: list[UploadFile] = File(...),
    keep_fraction: float = Form(default=0.35),
    ap_size: int = Form(default=48),
    denoise_sigma: float = Form(default=0.75),
    rgb_align: bool = Form(default=True),
) -> dict[str, Any]:
    from backend.engine.io_handler import load_image_bytes

    frames: list[np.ndarray] = []
    source_pixel_depth = None
    first_name = files[0].filename or "Planetary.ser"
    if len(files) == 1 and os.path.splitext(first_name)[1].lower() in (".ser", ".avi", ".mp4", ".mov"):
        raw = await files[0].read()
        ext = os.path.splitext(first_name)[1].lower()
        if ext == ".ser":
            reader = SERSequenceReader(raw)
            source_pixel_depth = reader.header.pixel_depth
            frames = reader.read_all()
        else:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
                tf.write(raw)
                tmp_path = Path(tf.name)
            try:
                frames = load_video_frames(tmp_path)
            finally:
                tmp_path.unlink(missing_ok=True)
    else:
        for uf in files:
            raw = await uf.read()
            if raw:
                arr, _ = load_image_bytes(uf.filename or "burst.fits", raw)
                frames.append(arr)

    if len(frames) < 2:
        raise HTTPException(status_code=400, detail="幸运成像至少需要包含 2 帧有效图像的录像或连拍序列")

    out, info = run_lucky_imaging_pipeline(
        frames,
        keep_fraction=keep_fraction,
        ap_size=ap_size,
        denoise_sigma=denoise_sigma,
        rgb_align=rgb_align,
    )
    info_clean = {k: v for k, v in info.items() if k != "raw_stacked"}
    if source_pixel_depth is not None:
        info_clean["source_pixel_depth"] = source_pixel_depth
    doc = workspace.create_document(
        name=f"{os.path.splitext(first_name)[0]}_LuckyAP.fits",
        data=out,
        header={"OBJECT": "LuckyImaging", "NFRAMES": str(info["kept_frames"])},
        stf_enabled=False,
    )
    return {"document": doc.summary(), "lucky_info": info_clean}


@router.post("/lucky/demo")
def run_lucky_imaging_demo(keep_fraction: float = 0.30, ap_size: int = 40) -> dict[str, Any]:
    rng = np.random.default_rng(95)
    h, w = 160, 160
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r_disk = np.hypot((xx - 80.0) / 56.0, (yy - 80.0) / 52.0)
    limb = np.clip(1.0 - r_disk * r_disk, 0.0, 1.0) ** 0.45
    bands = 0.56 + 0.18 * np.sin((yy - 80.0) * 0.36 + 0.3 * np.sin(xx * 0.15)) + 0.10 * np.cos(xx * 0.5) * np.sin(yy * 0.5)
    gt = np.where(r_disk <= 1.0, np.clip(limb * bands, 0.0, 0.95), 0.02).astype(np.float32)
    gt_rgb = np.stack([gt * 1.04, gt * 0.96, gt * 0.84], axis=-1).clip(0.0, 1.0).astype(np.float32)

    frames = []
    for i in range(50):
        sig = float(rng.uniform(0.6, 0.85) if i < 15 else rng.uniform(1.9, 3.3))
        b = cv2.GaussianBlur(gt_rgb, (0, 0), sigmaX=sig)
        dx, dy = float(rng.uniform(-4.0, 4.0)), float(rng.uniform(-4.0, 4.0))
        s = cv2.warpAffine(b, np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]], dtype=np.float32), (w, h), borderValue=0.02)
        frames.append(np.clip(s + rng.normal(0.0, 0.012, s.shape).astype(np.float32), 0.0, 1.0))

    out, info = run_lucky_imaging_pipeline(frames, keep_fraction=keep_fraction, ap_size=ap_size)
    single_doc = workspace.create_document("Jupiter_Single_Turbulent.fits", frames[25], stf_enabled=False)
    master_doc = workspace.create_document("Jupiter_Lucky_AP_Wavelet.fits", out, stf_enabled=False)
    info_clean = {k: v for k, v in info.items() if k != "raw_stacked"}
    return {
        "document": master_doc.summary(),
        "single_comparison_doc": single_doc.summary(),
        "lucky_info": info_clean,
    }


@router.post("/starscape/dual-stack")
async def stack_starscape_upload(
    files: list[UploadFile] = File(...),
    feather_px: float = Form(default=12.0),
    horizon_bias: float = Form(default=0.0),
    sigma_clip: float = Form(default=2.6),
) -> dict[str, Any]:
    from backend.engine.io_handler import load_image_bytes

    frames = []
    for uf in files:
        raw = await uf.read()
        if raw:
            arr, _ = load_image_bytes(uf.filename or "starscape.fits", raw)
            frames.append(arr)
    if len(frames) < 2:
        raise HTTPException(status_code=400, detail="星野双栈至少需要上传 2 张序列帧")

    fused, info = run_sky_ground_dual_stack(
        frames,
        feather_px=feather_px,
        horizon_bias=horizon_bias,
        sigma_clip=sigma_clip,
    )
    info_clean = {k: v for k, v in info.items() if k not in ("sky_master", "ground_master", "sky_mask")}
    doc = workspace.create_document(
        name="Starscape_DualStack_Master.fits",
        data=fused,
        header={"OBJECT": "StarscapeDualStack", "NFRAMES": str(len(frames))},
        stf_enabled=True,
    )
    return {"document": doc.summary(), "dual_stack_info": info_clean}


@router.post("/starscape/from-docs")
def stack_starscape_from_docs(req: StarscapeDocsRequest) -> dict[str, Any]:
    if len(req.doc_ids) < 2:
        raise HTTPException(status_code=400, detail="请至少选择 2 个已打开的星野图像文档")
    frames = [workspace.get_doc(did).data for did in req.doc_ids]
    fused, info = run_sky_ground_dual_stack(
        frames,
        feather_px=req.feather_px,
        horizon_bias=req.horizon_bias,
        sigma_clip=req.sigma_clip,
    )
    info_clean = {k: v for k, v in info.items() if k not in ("sky_master", "ground_master", "sky_mask")}
    doc = workspace.create_document(
        name="Starscape_DualStack_Master.fits",
        data=fused,
        header={"OBJECT": "StarscapeDualStack", "NFRAMES": str(len(frames))},
        stf_enabled=True,
    )
    return {"document": doc.summary(), "dual_stack_info": info_clean}


@router.post("/starscape/demo")
def run_starscape_dual_stack_demo() -> dict[str, Any]:
    rng = np.random.default_rng(2026)
    h, w = 200, 280
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    horizon_true = 128.0 + 8.0 * np.sin(xx[0] * 0.035)
    sky_base = np.full((h, w, 3), 0.045, dtype=np.float32)
    mw = 0.08 * np.exp(-(((xx - w * 0.55) * 0.7 + (yy - 55.0) * 0.7) ** 2) / (2.0 * 32.0**2))
    sky_base[..., 0] += mw * 1.15
    sky_base[..., 1] += mw * 1.00
    sky_base[..., 2] += mw * 1.25
    for cx, cy, fl in zip(rng.uniform(24, w - 24, 48), rng.uniform(16, 108, 48), rng.uniform(0.35, 0.90, 48)):
        sky_base += (fl * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * 1.45**2)))[..., None]
    sky_base = np.clip(sky_base, 0.0, 1.0)

    gnd_tex = 0.14 + 0.04 * np.sin(xx * 0.45) * np.cos(yy * 0.40) + 0.025 * np.cos(xx * 0.85)
    gnd_base = np.stack([gnd_tex * 1.06, gnd_tex * 0.98, gnd_tex * 0.86], axis=-1).astype(np.float32)
    w_true = np.clip(0.5 - (yy - horizon_true[None, :]) / 4.0, 0.0, 1.0)[..., None].astype(np.float32)

    frames = []
    for idx in range(10):
        ang = (idx - 4.5) * 0.65
        m_rot = cv2.getRotationMatrix2D((w * 0.5, -45.0), ang, 1.0)
        rot_sky = cv2.warpAffine(sky_base, m_rot, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
        clean_f = gnd_base * (1.0 - w_true) + rot_sky * w_true
        frames.append(np.clip(clean_f + rng.normal(0.0, 0.015, clean_f.shape).astype(np.float32), 0.0, 1.0))

    fused, info = run_sky_ground_dual_stack(frames, sky_mask=w_true[..., 0], feather_px=8.0)
    info_clean = {k: v for k, v in info.items() if k not in ("sky_master", "ground_master", "sky_mask")}
    doc = workspace.create_document("MilkyWay_Starscape_DualStack.fits", fused, stf_enabled=True)
    return {"document": doc.summary(), "dual_stack_info": info_clean}


@router.post("/nightscape/composite")
def run_nightscape_composite(req: NightscapeCompositeRequest) -> dict[str, Any]:
    sky_doc = workspace.get_doc(req.sky_doc_id)
    ground_doc = workspace.get_doc(req.ground_doc_id)
    subj_doc = workspace.get_doc(req.subject_doc_id) if req.subject_doc_id else None
    try:
        fused, info = composite_nightscape(
            sky_doc.data,
            ground_doc.data,
            None if subj_doc is None else subj_doc.data,
            pitch_offset=req.pitch_offset,
            horizon_bias=req.horizon_bias,
            low_frac=req.low_frac,
            high_frac=req.high_frac,
            feather_sigma=req.feather_sigma,
            forest_denoise=req.forest_denoise,
            canopy_clamp=req.canopy_clamp,
            horizon_veil=req.horizon_veil,
            subject_align=req.subject_align,
            subject_chroma_denoise=req.subject_chroma_denoise,
            subject_sharpen=req.subject_sharpen,
            subject_ellipse=req.subject_ellipse,
            assume_linear=req.assume_linear,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    doc = workspace.create_document(
        name="Nightscape_Composite.fits",
        data=fused,
        header={"OBJECT": "NightscapeComposite"},
        stf_enabled=bool(sky_doc.stf_enabled),
    )
    return {"document": doc.summary(), "composite_info": info}


@router.post("/palette/mix")
def run_dynamic_palette_mix(req: DynamicPaletteRequest) -> dict[str, Any]:
    if req.doc_id:
        doc = workspace.get_doc(req.doc_id)
        if doc.channels < 3:
            raise HTTPException(status_code=400, detail="单文档动态调色板需要 RGB 三通道窄带图像")
        sii, ha, oiii = doc.data[..., 0], doc.data[..., 1], doc.data[..., 2]
        target_doc = doc
    elif req.sii_doc_id and req.ha_doc_id and req.oiii_doc_id:
        s_doc = workspace.get_doc(req.sii_doc_id)
        h_doc = workspace.get_doc(req.ha_doc_id)
        o_doc = workspace.get_doc(req.oiii_doc_id)
        sii = s_doc.data if s_doc.channels == 1 else s_doc.data[..., 0]
        ha = h_doc.data if h_doc.channels == 1 else h_doc.data[..., 0]
        oiii = o_doc.data if o_doc.channels == 1 else o_doc.data[..., 0]
        target_doc = None
    else:
        raise HTTPException(status_code=400, detail="请提供 doc_id 或完整的 sii_doc_id / ha_doc_id / oiii_doc_id")

    mixed, meta = mix_dynamic_narrowband(
        sii,
        ha,
        oiii,
        mode=req.mode,
        sii_weight=req.sii_weight,
        ha_weight=req.ha_weight,
        oiii_weight=req.oiii_weight,
        foraxx_power=req.foraxx_power,
        scnr_green=req.scnr_green,
        highlight_compress=req.highlight_compress,
    )
    if target_doc is not None and req.commit:
        workspace.apply_with_mask(target_doc, f"DynamicPalette ({req.mode.upper()})", req.model_dump(), mixed, op="dynamic_palette")
        return {"document": target_doc.summary(), "palette_info": meta}
    new_doc = workspace.create_document(f"Narrowband_{req.mode.upper()}.fits", mixed, stf_enabled=False)
    return {"document": new_doc.summary(), "palette_info": meta}


@router.get("/gaia-packs")
def list_offline_gaia_packs() -> dict[str, Any]:
    mgr = GaiaRegionalPackManager(GAIA_PACK_DIR)
    return {"packs": mgr.list_packs()}


@router.post("/gaia-packs/install")
def install_offline_gaia_pack(req: GaiaPackInstallRequest) -> dict[str, Any]:
    mgr = GaiaRegionalPackManager(GAIA_PACK_DIR)
    try:
        res = mgr.generate_offline_seed_pack(req.pack_id, star_count=req.star_count)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"installed": res, "packs": mgr.list_packs()}


@router.post("/benchmarks")
def run_v95_benchmarks_endpoint() -> dict[str, Any]:
    checks = run_v95_benchmark_checks()
    passed = sum(1 for c in checks if c["passed"])
    return {"total": len(checks), "passed": passed, "checks": checks}
