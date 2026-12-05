"""Image processing endpoints: Background, Color, SPCC, NBN, Stretch, MAS, PixelMath, Mask, StarSep, AutoPipeline."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.engine.background import abe, auto_background_samples, dbe, gradient_correction
from backend.engine.color import (
    background_neutralization,
    color_calibration,
    combine_channels,
    combine_color_space,
    extract_channels,
    narrowband_normalization,
    scnr,
    spcc_calibrate,
)
from backend.engine.denoise_sharpen import (
    measure_psf,
    mlt_denoise,
    recombine_stars,
    rl_deconvolution,
    separate_stars,
    star_reduction,
)
from backend.engine.mask import (
    create_color_mask,
    create_game_mask,
    create_linear_gradient_mask,
    create_luminance_mask,
    create_radial_mask,
    create_range_mask,
    create_sky_ground_mask,
    create_star_mask,
    rasterize_mask_spec,
)
from backend.engine.painting import apply_clone_stamp
from backend.engine.pipeline import AUTO_PRESETS, apply_single_step
from backend.engine.pixelmath import evaluate_pixelmath
from backend.engine.stf import compute_auto_stf, render_preview_png
from backend.engine.stretch import (
    arcsinh_stretch,
    curves_transform,
    ghs_stretch,
    hdrmt,
    histogram_transform,
    local_histogram_equalization,
    mas_stretch,
)
from backend.registry import get_process, list_catalog, run_registered_process
from backend.state import Document, workspace

router = APIRouter(prefix="/api/processes", tags=["processes"])


def _doc(doc_id: str) -> Document:
    try:
        return workspace.get_doc(doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _commit(
    doc: Document,
    label: str,
    params: dict[str, Any],
    out: Any,
    respect_mask: bool = True,
    op: str = "",
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    workspace.apply_with_mask(doc, label, params, out, respect_mask=respect_mask, op=op, meta=meta)
    if doc.stf_enabled:
        doc.refresh_auto_stf()
    return {"document": doc.summary()}


def _strip_doc_id(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if k != "doc_id"}


class ABERequest(BaseModel):
    doc_id: str
    degree: int = Field(default=2, ge=1, le=4)
    box_radius: int = Field(default=12, ge=4, le=64)
    tolerance: float = Field(default=1.5, ge=0.2, le=6.0)
    correction: str = "subtract"
    protect_ground: bool = False
    create_bg_model: bool = False


class DBEAutoRequest(BaseModel):
    doc_id: str
    grid_x: int = Field(default=8, ge=3, le=16)
    grid_y: int = Field(default=6, ge=3, le=16)
    box_radius: int = Field(default=12, ge=4, le=64)
    tolerance: float = Field(default=1.5, ge=0.2, le=6.0)
    protect_ground: bool = False


class DBERequest(BaseModel):
    doc_id: str
    samples: list[dict[str, Any]]
    sample_radius: int = Field(default=12, ge=3, le=64)
    smoothing: float = Field(default=0.5, ge=0.0, le=5.0)
    method: str = "tps"
    poly_degree: int = Field(default=2, ge=1, le=4)
    correction: str = "subtract"
    create_bg_model: bool = False


class GCRequest(BaseModel):
    doc_id: str
    scale: float = Field(default=4.0, ge=1.0, le=10.0)
    smoothness: float = Field(default=0.6, ge=0.05, le=4.0)
    structure_protection: float = Field(default=0.8, ge=0.1, le=1.5)
    correction: str = "subtract"
    protect_ground: bool = False
    create_bg_model: bool = False


class BGNeutralRequest(BaseModel):
    doc_id: str
    upper_limit: float = Field(default=0.25, ge=0.01, le=1.0)
    roi: dict[str, int] | None = None


class ColorCalibRequest(BaseModel):
    doc_id: str
    white_percentile: float = Field(default=99.2, ge=80.0, le=99.9)
    upper_limit: float = Field(default=0.25, ge=0.01, le=1.0)


class SPCCRequest(BaseModel):
    doc_id: str
    white_ref: str = "G2V"
    sensor_profile: str = "generic_osc"
    bg_roi: dict[str, int] | None = None
    bg_upper_limit: float = Field(default=0.25, ge=0.01, le=1.0)


class NBNRequest(BaseModel):
    doc_id: str
    palette: str = "SHO"
    oiii_boost: float = Field(default=1.4, ge=0.2, le=4.0)
    sii_boost: float = Field(default=1.2, ge=0.2, le=4.0)
    ha_boost: float = Field(default=1.0, ge=0.2, le=4.0)
    scnr_amount: float = Field(default=0.75, ge=0.0, le=1.0)
    highlight_protect: float = Field(default=0.6, ge=0.0, le=1.0)
    lightness_mode: str = "off"


class SCNRRequest(BaseModel):
    doc_id: str
    channel: str = "G"
    amount: float = Field(default=1.0, ge=0.0, le=1.0)
    method: str = "average_neutral"


class ChannelExtractRequest(BaseModel):
    doc_id: str
    mode: str = "RGB"


class ChannelCombineRequest(BaseModel):
    r_doc_id: str
    g_doc_id: str
    b_doc_id: str
    l_doc_id: str | None = None
    l_weight: float = Field(default=0.7, ge=0.0, le=1.0)
    space: str = "RGB"
    name: str = "LRGB_Combined"


class HistogramRequest(BaseModel):
    doc_id: str
    shadows: float = Field(default=0.0, ge=0.0, le=0.99)
    midtones: float = Field(default=0.5, ge=0.001, le=0.999)
    highlights: float = Field(default=1.0, ge=0.01, le=1.0)
    channel: str = "RGB"


class CurvesRequest(BaseModel):
    doc_id: str
    points: list[list[float]]
    channel: str = "RGB"


class ArcsinhRequest(BaseModel):
    doc_id: str
    stretch_factor: float = Field(default=25.0, ge=0.1, le=500.0)
    black_point: float = Field(default=0.0, ge=0.0, le=0.5)
    human_luminance: bool = True


class GHSRequest(BaseModel):
    doc_id: str
    D: float = Field(default=2.5, ge=0.0, le=12.0)
    b: float = Field(default=1.2, ge=-0.9, le=10.0)
    SP: float = Field(default=0.05, ge=0.0, le=1.0)
    LP: float = Field(default=0.0, ge=0.0, le=1.0)
    HP: float = Field(default=1.0, ge=0.0, le=1.0)


class MASRequest(BaseModel):
    doc_id: str
    target_bg: float = Field(default=0.20, ge=0.05, le=0.45)
    aggressiveness: float = Field(default=0.65, ge=0.1, le=1.0)
    highlight_protect: float = Field(default=0.75, ge=0.0, le=1.0)
    color_preserve: float = Field(default=0.80, ge=0.0, le=1.0)


class HDRMTRequest(BaseModel):
    doc_id: str
    n_layers: int = Field(default=6, ge=3, le=8)
    iterations: int = Field(default=1, ge=1, le=4)
    lightness_only: bool = True
    amount: float = Field(default=0.65, ge=0.0, le=1.0)


class LHERequest(BaseModel):
    doc_id: str
    kernel_radius: int = Field(default=64, ge=8, le=256)
    contrast_limit: float = Field(default=2.0, ge=1.0, le=8.0)
    amount: float = Field(default=0.45, ge=0.0, le=1.0)


class PixelMathRequest(BaseModel):
    doc_id: str
    use_single: bool = True
    expr_rgb: str = "$T"
    expr_r: str = "$T[0]"
    expr_g: str = "$T[1]"
    expr_b: str = "$T[2]"
    create_new: bool = False
    new_name: str = "PixelMath_Result"


class MaskCreateRequest(BaseModel):
    doc_id: str
    mode: str = "star"
    threshold_sigma: float = 4.0
    layers: int = 4
    dilate_radius: int = 2
    blur_sigma: float = 2.0
    low: float = 0.2
    high: float = 1.0
    fuzziness: float = 0.1
    smoothness: float = 2.0
    invert: bool = False
    hue_preset: str = "red_ha"
    hue_center: float = 0.0
    hue_width: float = 35.0
    min_sat: float = 0.12
    ellipses: list[dict[str, Any]] | None = None
    game_mode: str = "gradient"
    x1: float = 0.5
    y1: float = 0.15
    x2: float = 0.5
    y2: float = 0.65
    cx: float = 0.5
    cy: float = 0.5
    rx: float = 0.30
    ry: float = 0.25
    angle_deg: float = 0.0
    feather: float = 0.35
    sky_target: str = "sky"
    feather_px: float = 14.0
    horizon_bias: float = 0.0
    refine_treeline: bool = False
    auto_attach: bool = True


class LocalMaskSpecRequest(BaseModel):
    doc_id: str
    spec: dict[str, Any]
    enabled: bool = True
    inverted: bool = False
    show_overlay: bool = True


class CloneStampRequest(BaseModel):
    doc_id: str
    strokes: list[dict[str, Any]]


class MaskAttachRequest(BaseModel):
    doc_id: str
    mask_doc_id: str | None = None
    enabled: bool = True
    inverted: bool = False
    show_overlay: bool = True


class MLTRequest(BaseModel):
    doc_id: str
    layers: list[dict[str, Any]] | None = None


class DeconvRequest(BaseModel):
    doc_id: str
    psf_sigma: float = Field(default=1.4, ge=0.4, le=5.0)
    iterations: int = Field(default=10, ge=1, le=40)
    deringing: float = Field(default=0.01, ge=0.0, le=0.2)
    luminance_only: bool = True


class StarReduceRequest(BaseModel):
    doc_id: str
    strength: float = Field(default=0.45, ge=0.0, le=1.0)
    radius: int = Field(default=2, ge=1, le=6)
    threshold_sigma: float = Field(default=4.0, ge=1.5, le=10.0)


class StarSeparateRequest(BaseModel):
    doc_id: str
    sensitivity: float = Field(default=3.5, ge=1.5, le=8.0)
    halo_radius: int = Field(default=3, ge=1, le=8)
    edge_halo_radius: int = Field(default=0, ge=0, le=12)


class StarRecombineRequest(BaseModel):
    starless_doc_id: str
    stars_doc_id: str
    star_strength: float = Field(default=1.0, ge=0.0, le=2.0)
    name: str = "StarRecombined"


class AutoPipelineRequest(BaseModel):
    doc_id: str
    preset: str = "broadband_nebula"


class RecipeRunRequest(BaseModel):
    doc_id: str
    steps: list[dict[str, Any]]


@router.post("/abe")
def run_abe(req: ABERequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out, model = abe(
        doc.data, req.degree, req.box_radius, req.tolerance, req.correction, protect_ground=req.protect_ground
    )
    created = []
    if req.create_bg_model:
        bg_doc = workspace.create_document(f"{doc.name}_ABE_BG", model, stf_enabled=True)
        created.append(bg_doc.summary())
    res = _commit(doc, f"ABE (deg={req.degree}, {req.correction})", _strip_doc_id(req.model_dump()), out, op="abe")
    res["created_documents"] = created
    return res


@router.post("/dbe/auto-samples")
def run_dbe_auto_samples(req: DBEAutoRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    samples = auto_background_samples(
        doc.data, req.grid_x, req.grid_y, req.box_radius, req.tolerance, protect_ground=req.protect_ground
    )
    return {"samples": samples}


@router.post("/dbe")
def run_dbe(req: DBERequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    try:
        out, model = dbe(
            doc.data,
            req.samples,
            req.sample_radius,
            req.smoothing,
            req.method,
            req.poly_degree,
            req.correction,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    created = []
    if req.create_bg_model:
        bg_doc = workspace.create_document(f"{doc.name}_DBE_BG", model, stf_enabled=True)
        created.append(bg_doc.summary())
    res = _commit(
        doc,
        f"DBE ({req.method}, {len(req.samples)}点)",
        _strip_doc_id(req.model_dump()),
        out,
        op="dbe",
    )
    res["created_documents"] = created
    return res


@router.post("/gradient-correction")
def run_gradient_correction(req: GCRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out, model = gradient_correction(
        doc.data, req.scale, req.smoothness, req.structure_protection, req.correction, protect_ground=req.protect_ground
    )
    created = []
    if req.create_bg_model:
        bg_doc = workspace.create_document(f"{doc.name}_GC_Model", model, stf_enabled=True)
        created.append(bg_doc.summary())
    res = _commit(
        doc,
        f"GC 多尺度去光害 (scale={req.scale:.1f})",
        _strip_doc_id(req.model_dump()),
        out,
        op="gradient_correction",
    )
    res["created_documents"] = created
    return res


@router.post("/background-neutralization")
def run_bg_neutral(req: BGNeutralRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    try:
        out = background_neutralization(doc.data, req.upper_limit, req.roi)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _commit(doc, "背景中和", _strip_doc_id(req.model_dump()), out, op="background_neutralization")


@router.post("/color-calibration")
def run_color_calib(req: ColorCalibRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    try:
        out = color_calibration(doc.data, req.white_percentile, req.upper_limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _commit(doc, "色彩校准", _strip_doc_id(req.model_dump()), out, op="color_calibration")


@router.post("/spcc")
def run_spcc(req: SPCCRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    try:
        out, info = spcc_calibrate(
            doc.data, req.white_ref, req.sensor_profile, req.bg_roi, req.bg_upper_limit, header=doc.header
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    res = _commit(
        doc,
        f"SPCC ({req.white_ref}, {info['stars_used']}星)",
        _strip_doc_id(req.model_dump()),
        out,
        op="spcc",
    )
    res["calibration"] = info
    return res


@router.post("/nbn")
def run_nbn(req: NBNRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    try:
        out = narrowband_normalization(
            doc.data,
            req.palette,
            req.oiii_boost,
            req.sii_boost,
            req.ha_boost,
            req.scnr_amount,
            req.highlight_protect,
            req.lightness_mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _commit(
        doc,
        f"NBN 窄带标准化 ({req.palette})",
        _strip_doc_id(req.model_dump()),
        out,
        op="nbn",
    )


@router.post("/scnr")
def run_scnr(req: SCNRRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    try:
        out = scnr(doc.data, req.channel, req.amount, req.method)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _commit(doc, f"SCNR ({req.channel}, {req.amount:.2f})", _strip_doc_id(req.model_dump()), out, op="scnr")


@router.post("/channel-extract")
def run_channel_extract(req: ChannelExtractRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    planes = extract_channels(doc.data, req.mode)
    base = doc.name.rsplit(".", 1)[0]
    created = []
    for ch_name, arr in planes.items():
        new_doc = workspace.create_document(
            f"{base}_{ch_name}", arr, stf_enabled=doc.stf_enabled
        )
        created.append(new_doc.summary())
    return {"created_documents": created}


@router.post("/channel-combine")
def run_channel_combine(req: ChannelCombineRequest) -> dict[str, Any]:
    r_doc = _doc(req.r_doc_id)
    g_doc = _doc(req.g_doc_id)
    b_doc = _doc(req.b_doc_id)
    l_doc = _doc(req.l_doc_id) if req.l_doc_id else None
    try:
        if req.space.upper() in ("LAB", "HSV"):
            rgb = combine_color_space(r_doc.data, g_doc.data, b_doc.data, space=req.space)
        else:
            rgb = combine_channels(
                r_doc.data,
                g_doc.data,
                b_doc.data,
                l_doc.data if l_doc else None,
                req.l_weight,
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    new_doc = workspace.create_document(req.name, rgb, stf_enabled=r_doc.stf_enabled)
    return {"document": new_doc.summary()}


@router.post("/histogram")
def run_histogram(req: HistogramRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out = histogram_transform(doc.data, req.shadows, req.midtones, req.highlights, req.channel)
    return _commit(doc, f"直方图变换 ({req.channel})", _strip_doc_id(req.model_dump()), out, op="histogram")


@router.post("/curves")
def run_curves(req: CurvesRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    try:
        out = curves_transform(doc.data, req.points, req.channel)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _commit(doc, f"曲线变换 ({req.channel})", _strip_doc_id(req.model_dump()), out, op="curves")


@router.post("/arcsinh")
def run_arcsinh(req: ArcsinhRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out = arcsinh_stretch(doc.data, req.stretch_factor, req.black_point, req.human_luminance)
    return _commit(doc, f"Arcsinh 拉伸 (x{req.stretch_factor:.0f})", _strip_doc_id(req.model_dump()), out, op="arcsinh")


@router.post("/ghs")
def run_ghs(req: GHSRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out = ghs_stretch(doc.data, req.D, req.b, req.SP, req.LP, req.HP)
    return _commit(doc, f"GHS 双曲拉伸 (D={req.D:.1f}, b={req.b:.1f})", _strip_doc_id(req.model_dump()), out, op="ghs")


@router.post("/mas")
def run_mas(req: MASRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out = mas_stretch(
        doc.data, req.target_bg, req.aggressiveness, req.highlight_protect, req.color_preserve
    )
    # After non-linear stretch, turn off STF so user sees true stretched pixels
    doc.stf_enabled = False
    return _commit(
        doc,
        f"MAS 自适应拉伸 (bg={req.target_bg:.2f})",
        _strip_doc_id(req.model_dump()),
        out,
        op="mas",
    )


@router.post("/hdrmt")
def run_hdrmt(req: HDRMTRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out = hdrmt(doc.data, req.n_layers, req.iterations, req.lightness_only, req.amount)
    return _commit(doc, f"HDR 多尺度 (L={req.n_layers})", _strip_doc_id(req.model_dump()), out, op="hdrmt")


@router.post("/lhe")
def run_lhe(req: LHERequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out = local_histogram_equalization(doc.data, req.kernel_radius, req.contrast_limit, req.amount)
    return _commit(doc, f"局部对比度增强 ({req.amount:.2f})", _strip_doc_id(req.model_dump()), out, op="lhe")


def _safe_identifier(name: str) -> str:
    stem = name.rsplit(".", 1)[0]
    ident = re.sub(r"[^A-Za-z0-9_]", "_", stem)
    if not ident or ident[0].isdigit():
        ident = "img_" + ident
    return ident


@router.post("/pixelmath")
def run_pixelmath(req: PixelMathRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    named: dict[str, Any] = {}
    for other in workspace.documents.values():
        named[_safe_identifier(other.name)] = other.data
        named[other.id] = other.data
    external_images: set[str] = set()
    try:
        out = evaluate_pixelmath(
            doc.data,
            named,
            req.use_single,
            req.expr_rgb,
            req.expr_r,
            req.expr_g,
            req.expr_b,
            used_images=external_images,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if req.create_new:
        new_doc = workspace.create_document(
            req.new_name or "PixelMath_Result",
            out,
            stf_enabled=doc.stf_enabled,
        )
        return {"document": new_doc.summary(), "created_new": True}
    return _commit(
        doc,
        "PixelMath",
        {
            "use_single": req.use_single,
            "expr_rgb": req.expr_rgb,
            "expr_r": req.expr_r,
            "expr_g": req.expr_g,
            "expr_b": req.expr_b,
        },
        out,
        # An operation that reads other documents is saved as a materialized history step.
        op="" if external_images else "pixelmath",
    )


@router.post("/mask/local")
def run_local_mask_attach(req: LocalMaskSpecRequest) -> dict[str, Any]:
    """Attach a lightweight parametric or semantic Sky-Ground mask directly to target document."""
    doc = _doc(req.doc_id)
    kind = str(req.spec.get("type") or req.spec.get("mode") or "linear_gradient").lower().strip()
    mask_info: dict[str, Any] = {"type": kind}
    try:
        if kind in ("sky_ground", "sky", "ground"):
            target = "ground" if kind == "ground" else str(req.spec.get("target", "sky"))
            _, s_info = create_sky_ground_mask(
                doc.data,
                target=target,
                feather_px=float(req.spec.get("feather_px", 14.0)),
                horizon_bias=float(req.spec.get("horizon_bias", 0.0)),
                invert=bool(req.spec.get("invert", False)),
                refine_treeline=bool(req.spec.get("refine_treeline", False)),
            )
            mask_info.update(s_info)
        else:
            rasterize_mask_spec(req.spec, (doc.height, doc.width), data=doc.data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    doc.mask_spec = dict(req.spec)
    doc.mask_doc_id = None
    doc.mask_enabled = req.enabled
    doc.mask_inverted = req.inverted
    doc.mask_show_overlay = req.show_overlay
    doc.bump_mask_revision()
    return {"document": doc.summary(), "mask_info": mask_info}


@router.post("/mask/create")
def run_mask_create(req: MaskCreateRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    mode = req.mode.lower()
    mask_info: dict[str, Any] = {"mode": mode}
    if mode == "luminance":
        mask_arr = create_luminance_mask(doc.data)
        suffix = "LumMask"
    elif mode == "range":
        mask_arr = create_range_mask(
            doc.data, req.low, req.high, req.fuzziness, req.smoothness, req.invert
        )
        suffix = "RangeMask"
    elif mode == "color":
        mask_arr = create_color_mask(
            doc.data, req.hue_preset, req.hue_center, req.hue_width, req.min_sat, req.blur_sigma
        )
        suffix = f"ColorMask_{req.hue_preset}"
    elif mode == "game":
        ellipses = req.ellipses or [{"cx": 0.5, "cy": 0.5, "rx": 0.28, "ry": 0.22, "angle_deg": 0.0, "feather": 0.35}]
        mask_arr = create_game_mask(
            (doc.height, doc.width),
            ellipses,
            mode=req.game_mode,
            invert=req.invert,
            data=doc.data,
        )
        suffix = f"GAME_{req.game_mode}"
    elif mode in ("linear_gradient", "gradient"):
        mask_arr = create_linear_gradient_mask(
            (doc.height, doc.width),
            x1=req.x1,
            y1=req.y1,
            x2=req.x2,
            y2=req.y2,
            feather=req.feather,
            invert=req.invert,
        )
        suffix = "GradMask"
    elif mode == "radial":
        mask_arr = create_radial_mask(
            (doc.height, doc.width),
            cx=req.cx,
            cy=req.cy,
            rx=req.rx,
            ry=req.ry,
            angle_deg=req.angle_deg,
            feather=req.feather,
            invert=req.invert,
        )
        suffix = "RadialMask"
    elif mode in ("sky_ground", "sky", "ground"):
        target = "ground" if mode == "ground" else req.sky_target
        mask_arr, sg_info = create_sky_ground_mask(
            doc.data,
            target=target,
            feather_px=req.feather_px,
            horizon_bias=req.horizon_bias,
            invert=req.invert,
            refine_treeline=req.refine_treeline,
        )
        mask_info.update(sg_info)
        suffix = f"SkyMask_{target}"
    else:
        mask_arr = create_star_mask(
            doc.data, req.threshold_sigma, req.layers, req.dilate_radius, req.blur_sigma
        )
        suffix = "StarMask"

    base = doc.name.rsplit(".", 1)[0]
    mask_doc = workspace.create_document(
        f"{base}_{suffix}", mask_arr, stf_enabled=False, stf_linked=True
    )
    if req.auto_attach:
        doc.mask_spec = None
        doc.mask_doc_id = mask_doc.id
        doc.mask_enabled = True
        doc.mask_inverted = False
        doc.mask_show_overlay = True
        doc.bump_mask_revision()
    return {"mask_document": mask_doc.summary(), "target_document": doc.summary(), "mask_info": mask_info}


@router.post("/mask/attach")
def run_mask_attach(req: MaskAttachRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    if req.mask_doc_id:
        m_doc = _doc(req.mask_doc_id)
        if m_doc.width != doc.width or m_doc.height != doc.height:
            raise HTTPException(status_code=400, detail="蒙版与目标图像尺寸不一致")
        doc.mask_doc_id = m_doc.id
        doc.mask_spec = None
    doc.mask_enabled = req.enabled
    doc.mask_inverted = req.inverted
    doc.mask_show_overlay = req.show_overlay
    doc.bump_mask_revision()
    return {"document": doc.summary()}


@router.post("/mask/detach")
def run_mask_detach(req: dict[str, str]) -> dict[str, Any]:
    doc = _doc(req.get("doc_id", ""))
    doc.mask_doc_id = None
    doc.mask_spec = None
    doc.mask_show_overlay = False
    doc.bump_mask_revision()
    return {"document": doc.summary()}


@router.post("/mlt")
def run_mlt(req: MLTRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out = mlt_denoise(doc.data, req.layers)
    return _commit(doc, "MLT 小波降噪", {"layers": req.layers} if req.layers else {}, out, op="mlt")


@router.post("/deconvolution")
def run_deconvolution(req: DeconvRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out = rl_deconvolution(
        doc.data, req.psf_sigma, req.iterations, req.deringing, req.luminance_only
    )
    return _commit(
        doc,
        f"RL 反卷积 (σ={req.psf_sigma:.1f}, {req.iterations}次)",
        _strip_doc_id(req.model_dump()),
        out,
        op="deconvolution",
    )


@router.post("/star-reduction")
def run_star_reduction(req: StarReduceRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    out = star_reduction(doc.data, req.strength, req.radius, req.threshold_sigma)
    return _commit(doc, f"缩星 ({req.strength:.2f})", _strip_doc_id(req.model_dump()), out, op="star_reduction")


@router.post("/star-separate")
def run_star_separate(req: StarSeparateRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    starless, stars = separate_stars(doc.data, req.sensitivity, req.halo_radius, req.edge_halo_radius)
    base = doc.name.rsplit(".", 1)[0]
    d_starless = workspace.create_document(
        f"{base}_Starless", starless, header=dict(doc.header), stf_enabled=doc.stf_enabled
    )
    d_stars = workspace.create_document(
        f"{base}_Stars", stars, header=dict(doc.header), stf_enabled=doc.stf_enabled
    )
    return {
        "document": d_starless.summary(),
        "created_documents": [d_starless.summary(), d_stars.summary()],
    }


@router.post("/star-recombine")
def run_star_recombine(req: StarRecombineRequest) -> dict[str, Any]:
    d_sl = _doc(req.starless_doc_id)
    d_st = _doc(req.stars_doc_id)
    try:
        out = recombine_stars(d_sl.data, d_st.data, req.star_strength)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    merged = workspace.create_document(
        req.name or "StarRecombined", out, stf_enabled=d_sl.stf_enabled
    )
    return {"document": merged.summary(), "created_new": True}


@router.post("/auto-pipeline")
def run_auto_pipeline(req: AutoPipelineRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    preset = AUTO_PRESETS.get(req.preset)
    if preset is None:
        raise HTTPException(status_code=400, detail=f"未知的一键预设: {req.preset}")
    for step in preset["steps"]:
        op = step["op"]
        params = step.get("params") or {}
        out, meta = apply_single_step(doc.data, op, params)
        workspace.apply_with_mask(doc, step["label"], params, out, respect_mask=False, op=op, meta=meta)
        if op in ("mas", "arcsinh", "ghs", "histogram"):
            doc.stf_enabled = False
    doc.refresh_auto_stf()
    return {"document": doc.summary(), "preset": preset["name"]}


@router.post("/recipe/run")
def run_recipe_steps(req: RecipeRunRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    if not req.steps:
        raise HTTPException(status_code=400, detail="配方步骤为空")
    try:
        for step in req.steps:
            op = str(step.get("op", ""))
            params = step.get("params") or {}
            label = str(step.get("label") or op)
            out, meta = apply_single_step(doc.data, op, params)
            workspace.apply_with_mask(doc, label, params, out, respect_mask=True, op=op, meta=meta)
            if op in ("mas", "arcsinh", "ghs", "histogram"):
                doc.stf_enabled = False
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    doc.refresh_auto_stf()
    return {"document": doc.summary()}


class GenericProcessRequest(BaseModel):
    doc_id: str
    op: str
    params: dict[str, Any] = Field(default_factory=dict)


class LivePreviewRequest(BaseModel):
    doc_id: str
    op: str
    params: dict[str, Any] = Field(default_factory=dict)
    max_dim: int = Field(default=960, ge=128, le=2048)
    preview_roi: dict[str, int] | None = None


@router.get("/catalog")
def get_process_catalog() -> dict[str, Any]:
    """Return all registered processes and parameter schemas."""
    return {"processes": list_catalog()}


@router.post("/run")
def run_generic_process(req: GenericProcessRequest) -> dict[str, Any]:
    """Execute any standardized process from PROCESS_REGISTRY and commit to history."""
    doc = _doc(req.doc_id)
    try:
        spec = get_process(req.op)
        out, meta = run_registered_process(req.op, doc.data, req.params)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if spec.disables_stf:
        doc.stf_enabled = False
    res = _commit(doc, spec.name, req.params, out, op=spec.id, meta=meta)
    res["meta"] = meta
    return res


@router.post("/preview")
def preview_generic_process(req: LivePreviewRequest) -> Response:
    """Non-destructive real-time preview (full downsampled or 1:1 native pixel ROI)."""
    import cv2

    doc = _doc(req.doc_id)
    arr = doc.data
    h, w = arr.shape[:2]
    mask = workspace.resolve_mask(doc)

    pad_top = pad_left = 0
    roi_w = roi_h = 0
    using_roi = False
    if req.preview_roi and all(k in req.preview_roi for k in ("x", "y", "w", "h")):
        rx = max(0, min(w - 16, int(req.preview_roi["x"])))
        ry = max(0, min(h - 16, int(req.preview_roi["y"])))
        rw = max(16, min(w - rx, int(req.preview_roi["w"])))
        rh = max(16, min(h - ry, int(req.preview_roi["h"])))
        margin = 16
        x0 = max(0, rx - margin)
        y0 = max(0, ry - margin)
        x1 = min(w, rx + rw + margin)
        y1 = min(h, ry + rh + margin)
        arr = arr[y0:y1, x0:x1]
        if mask is not None:
            mask = mask[y0:y1, x0:x1]
        pad_left = rx - x0
        pad_top = ry - y0
        roi_w, roi_h = rw, rh
        using_roi = True
    elif max(h, w) > req.max_dim:
        sc = req.max_dim / float(max(h, w))
        nw, nh = max(16, int(round(w * sc))), max(16, int(round(h * sc)))
        arr = cv2.resize(arr, (nw, nh), interpolation=cv2.INTER_AREA)
        if mask is not None:
            mask = cv2.resize(mask, (nw, nh), interpolation=cv2.INTER_AREA)

    try:
        spec = get_process(req.op)
        out, _ = run_registered_process(req.op, arr, req.params)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if mask is not None and out.shape[:2] == mask.shape[:2]:
        m = mask[..., None] if out.ndim == 3 else mask
        if out.shape == arr.shape:
            out = arr * (1.0 - m) + out * m

    if using_roi and out.shape[:2] == arr.shape[:2]:
        out = out[pad_top : pad_top + roi_h, pad_left : pad_left + roi_w]
        if mask is not None:
            mask = mask[pad_top : pad_top + roi_h, pad_left : pad_left + roi_w]

    use_stf = False if spec.disables_stf else doc.stf_enabled
    # Reuse doc.stf_params on 1:1 ROI so preview brightness/contrast matches surrounding canvas!
    stf_params = (doc.stf_params if using_roi else compute_auto_stf(out, linked=doc.stf_linked)) if use_stf else None
    png = render_preview_png(
        out,
        stf_enabled=use_stf,
        stf_params=stf_params,
        mask_data=mask if out.shape[:2] == (roi_h, roi_w) or not using_roi else None,
        show_mask_overlay=doc.mask_show_overlay if (not using_roi or out.shape[:2] == (roi_h, roi_w)) else False,
        max_dim=max(roi_w, roi_h, req.max_dim),
    )
    return Response(content=png, media_type="image/png")


@router.post("/dynamic-psf")
def get_dynamic_psf(req: dict[str, str]) -> dict[str, Any]:
    doc = _doc(req.get("doc_id", ""))
    return {"psf": measure_psf(doc.data)}


@router.post("/clone-stamp")
def run_clone_stamp(req: CloneStampRequest) -> dict[str, Any]:
    doc = _doc(req.doc_id)
    try:
        out = apply_clone_stamp(doc.data, req.strokes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _commit(doc, f"仿制图章 ({len(req.strokes)}笔)", {"strokes": len(req.strokes)}, out)
