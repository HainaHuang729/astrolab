"""Diagnostic, Calibration Benchmark, Blink, WCS Astrometry, and Multi-Panel Mosaic API routes."""

from __future__ import annotations

import base64
import math
from pathlib import Path
from typing import Any

from astropy.coordinates import SkyCoord
import astropy.units as u
from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from backend.engine.accel import get_accel_info
from backend.engine.advanced import (
    comet_alignment,
    dynamic_alignment,
    generate_synthetic_comet_sequence,
    generate_synthetic_hdr_pair,
    hdr_composition,
)
from backend.engine.ai_onnx import (
    OPEN_SOURCE_MODEL_HUB,
    delete_onnx_model,
    download_onnx_model,
    get_onnx_runtime_info,
    run_ai_task,
    save_onnx_model,
)
from backend.engine.astrometry import (
    catalog_summary,
    compute_annotations,
    get_dso_catalog,
    invalidate_quad_cache,
    parse_wcs,
    query_online_gaia_cone,
    solve_astrometry,
)
from backend.engine.benchmark import run_calibration_benchmark
from backend.engine.catalog_db import (
    clear_custom_catalog,
    get_catalog_db_stats,
    import_custom_csv,
    query_stars_cone,
)
from backend.engine.color import blend_images, continuum_subtract_blend, spfc_calibrate
from backend.engine.diagnostics import (
    aberration_inspector,
    probe_single_star_psf,
    render_tilt_heatmap_png,
    render_timelapse_gif,
    smart_advisor_diagnose,
)
from backend.engine.io_handler import SUPPORTED_IMAGE_EXTS, load_image_bytes
from backend.engine.macos_native import build_macos_app, pick_local_path_macos
from backend.engine.mgc import (
    SURVEY_PRESETS,
    fetch_hips_reference_survey,
    multiscale_gradient_correction,
)
from backend.engine.mosaic import generate_synthetic_mosaic_panels, stitch_mosaic
from backend.engine.preprocess import (
    measure_subframe_quality,
    normalized_scale_gradient,
    star_align_standalone,
)
from backend.engine.stf import compute_auto_stf, render_preview_png
from backend.state import workspace

router = APIRouter(prefix="/api", tags=["tools"])


class AstrometrySolveRequest(BaseModel):
    doc_id: str
    object_hint: str | None = None
    ra_deg: float | None = None
    dec_deg: float | None = None
    focal_mm: float | None = None
    pixel_um: float | None = None
    pixel_scale_arcsec: float | None = None
    rotation_deg: float = 0.0
    blind: bool = False
    fit_sip: bool = False
    use_external: bool = False


@router.post("/benchmark/run")
def run_benchmark_endpoint() -> dict[str, Any]:
    """Execute the 10-check ground-truth scientific calibration benchmark."""
    return run_calibration_benchmark()


@router.post("/blink/inspect")
async def blink_inspect_files(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    """Decode uploaded frames into Auto-STF PNG previews + SubframeSelector metrics for Blink."""
    frames: list[dict[str, Any]] = []
    for f in files:
        raw = await f.read()
        if not raw:
            continue
        fname = f.filename or "frame.fits"
        try:
            arr, _ = load_image_bytes(fname, raw)
            qual = measure_subframe_quality(arr)
            stf = compute_auto_stf(arr, linked=True)
            png = render_preview_png(arr, stf_enabled=True, stf_params=stf, max_dim=900)
            b64 = base64.b64encode(png).decode("ascii")
            frames.append(
                {
                    "filename": fname,
                    "width": int(arr.shape[1]),
                    "height": int(arr.shape[0]),
                    "quality": qual,
                    "preview_data_url": f"data:image/png;base64,{b64}",
                }
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"解析 {fname} 失败: {exc}") from exc

    return {"frames": frames}


@router.get("/astrometry/catalog")
def get_astrometry_catalog(catalog: str | None = Query(default=None)) -> dict[str, Any]:
    cats = [c for c in catalog.split(",") if c.strip()] if catalog else None
    return {
        "summary": catalog_summary(),
        "objects": get_dso_catalog(cats),
    }


@router.post("/astrometry/solve")
def solve_doc_astrometry(req: AstrometrySolveRequest) -> dict[str, Any]:
    try:
        doc = workspace.get_doc(req.doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    try:
        new_header, solve_info = solve_astrometry(
            doc.data,
            doc.header,
            object_hint=req.object_hint,
            ra_deg=req.ra_deg,
            dec_deg=req.dec_deg,
            focal_mm=req.focal_mm,
            pixel_um=req.pixel_um,
            pixel_scale_arcsec=req.pixel_scale_arcsec,
            rotation_deg=req.rotation_deg,
            use_external=req.use_external,
            blind=req.blind,
            fit_sip=req.fit_sip,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    doc.header = new_header
    annotations = compute_annotations(doc.header, doc.width, doc.height)
    return {"document": doc.summary(), "solve": solve_info, "annotations": annotations}


@router.get("/astrometry/annotations/{doc_id}")
def get_doc_annotations(
    doc_id: str,
    grid: bool = Query(default=True),
    dso: bool = Query(default=True),
    stars: bool = Query(default=True),
    catalogs: str | None = Query(default=None),
    compass: bool = Query(default=True),
) -> dict[str, Any]:
    try:
        doc = workspace.get_doc(doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    cat_list = [c.strip() for c in catalogs.split(",") if c.strip()] if catalogs is not None else None
    return compute_annotations(
        doc.header,
        doc.width,
        doc.height,
        show_grid=grid,
        show_dso=dso,
        show_stars=stars,
        catalogs=cat_list,
        show_compass=compass,
    )


@router.post("/astrometry/gaia-query/{doc_id}")
def query_gaia_for_doc(doc_id: str, radius_deg: float = Query(default=0.8)) -> dict[str, Any]:
    try:
        doc = workspace.get_doc(doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if "CRVAL1" not in doc.header or "CRVAL2" not in doc.header:
        raise HTTPException(status_code=400, detail="请先求解 WCS 天球中心坐标后再查询 Gaia 星表")
    ra = float(doc.header["CRVAL1"])
    dec = float(doc.header["CRVAL2"])
    return query_online_gaia_cone(ra, dec, radius_deg=radius_deg)


@router.post("/mosaic/stitch")
async def stitch_mosaic_upload(
    panels: list[UploadFile] = File(...),
    feather_px: int = Form(default=48),
    match_gradients: bool = Form(default=True),
    blend_mode: str = Form(default="feather"),
    output_name: str = Form(default="Mosaic_Stitched.fits"),
) -> dict[str, Any]:
    decoded: list[tuple[str, Any]] = []
    for f in panels:
        raw = await f.read()
        if not raw:
            continue
        fname = f.filename or "panel.fits"
        arr, _ = load_image_bytes(fname, raw)
        decoded.append((fname, arr))
    try:
        mosaic, info = stitch_mosaic(
            decoded, feather_px=feather_px, match_gradients=match_gradients, blend_mode=blend_mode
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    doc = workspace.create_document(
        name=output_name or "Mosaic_Stitched.fits",
        data=mosaic,
        header={"OBJECT": "AstroLab Mosaic", "NPANELS": str(info["panels_placed"])},
        stf_enabled=True,
        stf_linked=True,
    )
    return {"document": doc.summary(), "mosaic_info": info}


@router.post("/mosaic/demo")
def run_mosaic_demo(
    feather_px: int = Query(default=48),
    match_gradients: bool = Query(default=True),
    blend_mode: str = Query(default="feather"),
) -> dict[str, Any]:
    """Generate 2 overlapping synthetic panels and stitch them into a seamless wide-field mosaic."""
    panels = generate_synthetic_mosaic_panels()
    panel_docs = []
    for fname, arr in panels:
        d = workspace.create_document(fname, arr, stf_enabled=True, stf_linked=True)
        panel_docs.append(d.summary())
    mosaic, info = stitch_mosaic(
        panels, feather_px=feather_px, match_gradients=match_gradients, blend_mode=blend_mode
    )
    mos_doc = workspace.create_document(
        "Mosaic_WideField_Stitched.fits",
        mosaic,
        header={"OBJECT": "Mosaic Demo", "NPANELS": "2"},
        stf_enabled=True,
        stf_linked=True,
    )
    return {"document": mos_doc.summary(), "panel_docs": panel_docs, "mosaic_info": info}


class BatchApplyRequest(BaseModel):
    doc_ids: list[str]
    steps: list[dict[str, Any]]


@router.post("/batch/apply")
def run_batch_container(req: BatchApplyRequest) -> dict[str, Any]:
    """Apply a processing recipe sequence to multiple open documents in one batch container."""
    from backend.engine.pipeline import apply_single_step

    if not req.doc_ids:
        raise HTTPException(status_code=400, detail="请选择至少 1 个目标图像")
    if not req.steps:
        raise HTTPException(status_code=400, detail="请配置至少 1 个处理步骤")

    updated = []
    for did in req.doc_ids:
        try:
            doc = workspace.get_doc(did)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        for step in req.steps:
            op = str(step.get("op", ""))
            params = step.get("params") or {}
            out, meta = apply_single_step(doc.data, op, params)
            workspace.apply_with_mask(
                doc,
                str(step.get("label") or op),
                params,
                out,
                respect_mask=False,
                op=op,
                meta=meta,
            )
        if doc.stf_enabled:
            doc.refresh_auto_stf()
        updated.append(doc.summary())
    return {"documents": updated, "processed_count": len(updated)}


class HDRComposeRequest(BaseModel):
    doc_ids: list[str]
    binarizing_threshold: float = 0.80
    mask_smoothness: float = 3.0
    output_name: str = "HDR_Composite.fits"


@router.post("/hdr/compose")
def compose_hdr_docs(req: HDRComposeRequest) -> dict[str, Any]:
    if len(req.doc_ids) < 2:
        raise HTTPException(status_code=400, detail="HDRComposition 至少需要 2 个已打开的图像文档")
    frames = []
    hdr0: dict[str, Any] = {}
    for idx, did in enumerate(req.doc_ids):
        try:
            doc = workspace.get_doc(did)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if idx == 0:
            hdr0 = dict(doc.header)
        frames.append(doc.data)
    try:
        out, info = hdr_composition(
            frames,
            binarizing_threshold=req.binarizing_threshold,
            mask_smoothness=req.mask_smoothness,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    hdr0["OBJECT"] = "AstroLab HDRComposite"
    out_doc = workspace.create_document(
        req.output_name or "HDR_Composite.fits",
        out,
        header=hdr0,
        stf_enabled=True,
        stf_linked=True,
    )
    return {"document": out_doc.summary(), "hdr_info": info}


@router.post("/hdr/demo")
def run_hdr_demo() -> dict[str, Any]:
    long_exp, short_exp, _ = generate_synthetic_hdr_pair()
    d_long = workspace.create_document("M42_Long_Clipped.fits", long_exp, stf_enabled=True, stf_linked=True)
    d_short = workspace.create_document("M42_Short_Core.fits", short_exp, stf_enabled=True, stf_linked=True)
    out, info = hdr_composition([long_exp, short_exp], exposures=[300.0, 75.0])
    d_out = workspace.create_document(
        "M42_HDR_Composite.fits",
        out,
        header={"OBJECT": "M42 HDRComposite"},
        stf_enabled=True,
        stf_linked=True,
    )
    return {
        "document": d_out.summary(),
        "source_docs": [d_long.summary(), d_short.summary()],
        "hdr_info": info,
    }


class CometAlignRequest(BaseModel):
    doc_ids: list[str]
    start_xy: list[float] | None = None
    end_xy: list[float] | None = None
    comet_positions: list[list[float]] | None = None
    star_subtract: bool = True


@router.post("/comet/align")
def align_comet_docs(req: CometAlignRequest) -> dict[str, Any]:
    if len(req.doc_ids) < 3:
        raise HTTPException(status_code=400, detail="CometAlignment 至少需要 3 帧")
    frames = []
    for did in req.doc_ids:
        try:
            doc = workspace.get_doc(did)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        frames.append((doc.name, doc.data))

    res = comet_alignment(
        frames,
        comet_positions=[(float(p[0]), float(p[1])) for p in req.comet_positions] if req.comet_positions else None,
        start_xy=(float(req.start_xy[0]), float(req.start_xy[1])) if req.start_xy and len(req.start_xy) >= 2 else None,
        end_xy=(float(req.end_xy[0]), float(req.end_xy[1])) if req.end_xy and len(req.end_xy) >= 2 else None,
        star_subtract=req.star_subtract,
    )
    d_stars = workspace.create_document("Comet_StarsOnly.fits", res["stars_only"], stf_enabled=True, stf_linked=True)
    d_comet = workspace.create_document("Comet_Only.fits", res["comet_only"], stf_enabled=True, stf_linked=True)
    d_comb = workspace.create_document("Comet_Combined.fits", res["combined"], stf_enabled=True, stf_linked=True)
    return {
        "document": d_comb.summary(),
        "stars_doc": d_stars.summary(),
        "comet_doc": d_comet.summary(),
        "comet_info": {"positions": res["positions"], "n_frames": res["n_frames"]},
    }


@router.post("/comet/demo")
def run_comet_demo() -> dict[str, Any]:
    frames, true_pos, _ = generate_synthetic_comet_sequence()
    res = comet_alignment(
        frames,
        start_xy=true_pos[0],
        end_xy=true_pos[-1],
        star_subtract=True,
    )
    d_stars = workspace.create_document("Comet_StarsOnly.fits", res["stars_only"], stf_enabled=True, stf_linked=True)
    d_comet = workspace.create_document("Comet_Only.fits", res["comet_only"], stf_enabled=True, stf_linked=True)
    d_comb = workspace.create_document("Comet_Combined.fits", res["combined"], stf_enabled=True, stf_linked=True)
    return {
        "document": d_comb.summary(),
        "stars_doc": d_stars.summary(),
        "comet_doc": d_comet.summary(),
        "comet_info": {"positions": res["positions"], "n_frames": res["n_frames"]},
    }


class DynamicAlignRequest(BaseModel):
    target_doc_id: str
    reference_doc_id: str
    src_points: list[list[float]]
    dst_points: list[list[float]]
    mode: str = "similarity"


@router.post("/align/dynamic")
def run_dynamic_align(req: DynamicAlignRequest) -> dict[str, Any]:
    try:
        tgt = workspace.get_doc(req.target_doc_id)
        ref = workspace.get_doc(req.reference_doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    try:
        aligned, info = dynamic_alignment(tgt.data, ref.data, req.src_points, req.dst_points, mode=req.mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    base = tgt.name.rsplit(".", 1)[0]
    out_doc = workspace.create_document(
        f"{base}_DynAligned.fits",
        aligned,
        header=dict(ref.header),
        stf_enabled=tgt.stf_enabled,
        stf_linked=tgt.stf_linked,
    )
    return {"document": out_doc.summary(), "align_info": info}


class MeasureRequest(BaseModel):
    doc_id: str
    x1: float
    y1: float
    x2: float
    y2: float


@router.post("/astrometry/measure")
def measure_sky_distance(req: MeasureRequest) -> dict[str, Any]:
    try:
        doc = workspace.get_doc(req.doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    dx = float(req.x2 - req.x1)
    dy = float(req.y2 - req.y1)
    pix_dist = math.hypot(dx, dy)
    wcs = parse_wcs(doc.header, doc.width, doc.height)
    if wcs is None:
        return {
            "has_wcs": False,
            "pixel_dist": round(pix_dist, 2),
            "dx": round(dx, 2),
            "dy": round(dy, 2),
        }
    c1 = SkyCoord.from_pixel(req.x1, req.y1, wcs, origin=0)
    c2 = SkyCoord.from_pixel(req.x2, req.y2, wcs, origin=0)
    sep = c1.separation(c2)
    pa = c1.position_angle(c2)
    return {
        "has_wcs": True,
        "pixel_dist": round(pix_dist, 2),
        "arcsec": round(float(sep.arcsec), 2),
        "arcmin": round(float(sep.arcmin), 3),
        "pa_deg": round(float(pa.deg), 2),
        "ra1": round(float(c1.ra.deg), 5),
        "dec1": round(float(c1.dec.deg), 5),
        "ra2": round(float(c2.ra.deg), 5),
        "dec2": round(float(c2.dec.deg), 5),
    }


@router.get("/system/cache")
def get_system_cache_stats() -> dict[str, Any]:
    return workspace.cache_stats()


@router.post("/diagnostics/aberration/{doc_id}")
def run_aberration_inspector_api(doc_id: str, tile_size: int = Query(default=128, ge=32, le=256)) -> dict[str, Any]:
    try:
        doc = workspace.get_doc(doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    mosaic, info = aberration_inspector(doc.data, tile_size=tile_size)
    base = doc.name.rsplit(".", 1)[0]
    ab_doc = workspace.create_document(
        f"{base}_Aberration3x3.fits",
        mosaic,
        header={"OBJECT": f"{doc.name} 3x3 Aberration"},
        stf_enabled=doc.stf_enabled,
        stf_linked=doc.stf_linked,
    )
    return {"document": ab_doc.summary(), "aberration": info}


@router.get("/diagnostics/tilt-heatmap/{doc_id}")
def get_tilt_heatmap_api(doc_id: str) -> Response:
    try:
        doc = workspace.get_doc(doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    png_bytes, _ = render_tilt_heatmap_png(doc.data)
    return Response(content=png_bytes, media_type="image/png")


@router.get("/diagnostics/advisor/{doc_id}")
def get_smart_advisor_api(doc_id: str) -> dict[str, Any]:
    try:
        doc = workspace.get_doc(doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return smart_advisor_diagnose(doc.data, doc.header)


@router.get("/ai/status")
def get_ai_status_api() -> dict[str, Any]:
    return get_onnx_runtime_info()


@router.post("/ai/models/upload")
async def upload_onnx_model_api(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        meta = save_onnx_model(file.filename or "model.onnx", raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"ONNX 模型加载失败: {exc}") from exc
    return {"model": meta, "status": get_onnx_runtime_info()}


class AIRunRequest(BaseModel):
    doc_id: str
    task: str = "starless"
    model_name: str = "builtin"
    profile: str | None = None
    tile_size: int | None = None
    overlap: int | None = None
    blend_amount: float = 1.0
    prefer_coreml: bool = True
    pre_stretch: bool = False
    target_bg: float = 0.22
    cond_vec: list[float] | None = None
    guard_margin: int | None = None
    auto_linear_norm: bool | None = None
    create_new: bool = False


@router.delete("/ai/models/{model_name}")
def delete_onnx_model_api(model_name: str) -> dict[str, Any]:
    try:
        res = delete_onnx_model(model_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {**res, "status": get_onnx_runtime_info()}


@router.post("/ai/run")
def run_ai_api(req: AIRunRequest) -> dict[str, Any]:
    try:
        doc = workspace.get_doc(req.doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    try:
        out, info = run_ai_task(
            doc.data,
            task=req.task,
            model_name=req.model_name,
            tile_size=req.tile_size,
            overlap=req.overlap,
            blend_amount=req.blend_amount,
            prefer_coreml=req.prefer_coreml,
            pre_stretch=req.pre_stretch,
            profile=req.profile,
            target_bg=req.target_bg,
            cond_vec=req.cond_vec,
            guard_margin=req.guard_margin,
            auto_linear_norm=req.auto_linear_norm,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"AI 分块推理失败: {exc}") from exc

    if req.create_new:
        base = doc.name.rsplit(".", 1)[0]
        nd = workspace.create_document(
            f"{base}_AI_{req.task}.fits",
            out,
            header=dict(doc.header),
            stf_enabled=doc.stf_enabled,
            stf_linked=doc.stf_linked,
        )
        return {"document": nd.summary(), "ai_info": info, "created_new": True}

    workspace.apply_with_mask(
        doc,
        f"AI 推理 ({req.model_name}:{req.task})",
        req.model_dump(exclude={"doc_id"}),
        out,
        op="ai_onnx" if req.model_name != "builtin" else "",
    )
    if doc.stf_enabled:
        doc.refresh_auto_stf()
    return {"document": doc.summary(), "ai_info": info, "created_new": False}


class StarAlignRequest(BaseModel):
    target_doc_id: str
    reference_doc_id: str
    distortion_correction: bool = False


@router.post("/align/star")
def run_star_align_api(req: StarAlignRequest) -> dict[str, Any]:
    try:
        tgt = workspace.get_doc(req.target_doc_id)
        ref = workspace.get_doc(req.reference_doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    aligned, info = star_align_standalone(
        tgt.data, ref.data, distortion_correction=req.distortion_correction
    )
    base = tgt.name.rsplit(".", 1)[0]
    nd = workspace.create_document(
        f"{base}_StarAligned.fits",
        aligned,
        header=dict(ref.header),
        stf_enabled=tgt.stf_enabled,
        stf_linked=tgt.stf_linked,
    )
    return {"document": nd.summary(), "align_info": info}


class NSGRequest(BaseModel):
    target_doc_id: str
    reference_doc_id: str
    grid_n: int = 3


@router.post("/align/nsg")
def run_nsg_api(req: NSGRequest) -> dict[str, Any]:
    try:
        tgt = workspace.get_doc(req.target_doc_id)
        ref = workspace.get_doc(req.reference_doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    try:
        out, info = normalized_scale_gradient(tgt.data, ref.data, grid_n=req.grid_n)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    base = tgt.name.rsplit(".", 1)[0]
    nd = workspace.create_document(
        f"{base}_NSG.fits",
        out,
        header=dict(tgt.header),
        stf_enabled=tgt.stf_enabled,
        stf_linked=tgt.stf_linked,
    )
    return {"document": nd.summary(), "nsg_info": info}


class LocalBlinkRequest(BaseModel):
    directory: str


@router.post("/blink/inspect-local")
def inspect_blink_local(req: LocalBlinkRequest) -> dict[str, Any]:
    """Inspect all frames inside a local macOS directory for Blink without browser uploads."""
    d = Path(req.directory).expanduser().resolve()
    if not d.is_dir():
        raise HTTPException(status_code=404, detail=f"本地目录不存在: {d}")
    frames_out: list[dict[str, Any]] = []
    for f in sorted(d.iterdir()):
        if not (f.is_file() and f.suffix.lower() in SUPPORTED_IMAGE_EXTS):
            continue
        arr, _ = load_image_bytes(f.name, f.read_bytes())
        q = measure_subframe_quality(arr)
        stf = compute_auto_stf(arr, linked=True)
        png = render_preview_png(arr, stf_enabled=True, stf_params=stf, max_dim=900)
        b64 = base64.b64encode(png).decode("ascii")
        frames_out.append(
            {
                "filename": f.name,
                "path": str(f),
                "width": int(arr.shape[1]),
                "height": int(arr.shape[0]),
                "quality": q,
                "keep": True,
                "preview_data_url": f"data:image/png;base64,{b64}",
            }
        )
    return {"frames": frames_out, "count": len(frames_out)}


@router.get("/catalog/db/stats")
def get_catalog_db_stats_api() -> dict[str, Any]:
    return get_catalog_db_stats()


@router.get("/catalog/db/cone")
def query_catalog_db_cone_api(
    ra_deg: float = Query(...),
    dec_deg: float = Query(...),
    radius_deg: float = Query(default=2.0, ge=0.05, le=45.0),
    max_mag: float = Query(default=16.0),
    limit: int = Query(default=200, ge=1, le=2000),
) -> dict[str, Any]:
    stars = query_stars_cone(ra_deg, dec_deg, radius_deg=radius_deg, max_mag=max_mag, limit=limit)
    return {"count": len(stars), "stars": stars}


class ImportCsvTextRequest(BaseModel):
    csv_text: str
    catalog_name: str = "custom"
    kind: str = "stars"


@router.post("/catalog/db/import-csv-text")
def import_catalog_csv_text_api(req: ImportCsvTextRequest) -> dict[str, Any]:
    try:
        res = import_custom_csv(req.csv_text, catalog_name=req.catalog_name, kind=req.kind)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    invalidate_quad_cache()
    return res


@router.post("/catalog/db/import-csv")
async def import_catalog_csv_file_api(
    file: UploadFile = File(...),
    catalog_name: str = Form(default="custom"),
    kind: str = Form(default="stars"),
) -> dict[str, Any]:
    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    try:
        res = import_custom_csv(text, catalog_name=catalog_name, kind=kind)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    invalidate_quad_cache()
    return res


@router.delete("/catalog/db/custom")
def clear_custom_catalog_api(catalog_name: str = Query(default="custom")) -> dict[str, Any]:
    try:
        res = clear_custom_catalog(catalog_name=catalog_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    invalidate_quad_cache()
    return res


@router.get("/system/accel")
def get_system_accel_api() -> dict[str, Any]:
    return {**get_accel_info(), "cache": workspace.cache_stats()}


class PickPathRequest(BaseModel):
    mode: str = "file"
    prompt: str = "选择天文图像文件"


@router.post("/system/pick-path")
def pick_system_path_api(req: PickPathRequest) -> dict[str, Any]:
    try:
        return pick_local_path_macos(mode=req.mode, prompt=req.prompt)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class BuildAppRequest(BaseModel):
    output_dir: str | None = None
    app_name: str = "AstroLab"


@router.post("/system/build-app")
def build_macos_app_api(req: BuildAppRequest | None = None) -> dict[str, Any]:
    cfg = req or BuildAppRequest()
    return build_macos_app(output_dir=cfg.output_dir, app_name=cfg.app_name)


class BlinkTimelapseRequest(BaseModel):
    doc_ids: list[str] | None = None
    directory: str | None = None
    paths: list[str] | None = None
    duration_ms: int = 350
    max_dim: int = 720
    apply_stf: bool = True


@router.post("/blink/timelapse")
def export_blink_timelapse_api(req: BlinkTimelapseRequest) -> Response:
    frames_arr = []
    if req.paths:
        for p_str in req.paths:
            p = Path(p_str).expanduser().resolve()
            if p.is_file():
                arr, _ = load_image_bytes(p.name, p.read_bytes())
                frames_arr.append(arr)
    elif req.directory:
        d = Path(req.directory).expanduser().resolve()
        if not d.is_dir():
            raise HTTPException(status_code=404, detail=f"本地目录不存在: {d}")
        for f in sorted(d.iterdir()):
            if f.is_file() and f.suffix.lower() in SUPPORTED_IMAGE_EXTS:
                arr, _ = load_image_bytes(f.name, f.read_bytes())
                frames_arr.append(arr)
    elif req.doc_ids:
        for did in req.doc_ids:
            try:
                doc = workspace.get_doc(did)
                frames_arr.append(doc.data)
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc

    if len(frames_arr) < 2:
        raise HTTPException(status_code=400, detail="延时 GIF 导出至少需要 2 帧图像")
    gif_bytes = render_timelapse_gif(
        frames_arr,
        duration_ms=req.duration_ms,
        max_dim=req.max_dim,
        apply_stf=req.apply_stf,
    )
    headers = {"Content-Disposition": 'attachment; filename="astrolab_timelapse.gif"'}
    return Response(content=gif_bytes, media_type="image/gif", headers=headers)


class SPFCRequest(BaseModel):
    doc_id: str
    white_ref: str = "G2V"
    sensor_profile: str = "generic_osc"
    bg_upper_limit: float = 0.25
    target_flux_scale: float = 1.0


@router.post("/processes/spfc")
def run_spfc_api(req: SPFCRequest) -> dict[str, Any]:
    try:
        doc = workspace.get_doc(req.doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    out, spfc_info = spfc_calibrate(
        doc.data,
        header=doc.header,
        white_ref=req.white_ref,
        sensor_profile=req.sensor_profile,
        bg_upper_limit=req.bg_upper_limit,
        target_flux_scale=req.target_flux_scale,
    )
    doc.header.update(spfc_info.get("header_updates", {}))
    workspace.apply_with_mask(
        doc,
        f"SPFC 光谱通量定标 ({spfc_info['calibration_mode']})",
        req.model_dump(exclude={"doc_id"}),
        out,
        op="spfc",
    )
    if doc.stf_enabled:
        doc.refresh_auto_stf()
    return {"document": doc.summary(), "spfc": spfc_info}


@router.get("/mgc/surveys")
def list_mgc_surveys_api() -> dict[str, Any]:
    return {"surveys": SURVEY_PRESETS}


class MGCRequest(BaseModel):
    doc_id: str
    reference_doc_id: str | None = None
    survey: str | None = "dss2_color"
    gradient_scale: float = 0.35
    structure_separation: float = 0.65
    amount: float = 1.0
    edge_protect: bool = True
    create_gradient_doc: bool = False


@router.post("/processes/mgc")
def run_mgc_api(req: MGCRequest) -> dict[str, Any]:
    try:
        doc = workspace.get_doc(req.doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    ref_hdr: dict[str, Any] | None = None
    if req.reference_doc_id:
        try:
            ref_doc = workspace.get_doc(req.reference_doc_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        ref_arr = ref_doc.data
        ref_hdr = dict(ref_doc.header)
        ref_source = f"doc:{ref_doc.name}"
    else:
        sv = req.survey or "dss2_color"
        try:
            ref_arr, ref_hdr = fetch_hips_reference_survey(doc.header, doc.width, doc.height, survey=sv)
            ref_source = f"hips:{sv}"
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        out, grad_vis, info = multiscale_gradient_correction(
            doc.data,
            ref_arr,
            target_header=doc.header,
            ref_header=ref_hdr,
            gradient_scale=req.gradient_scale,
            structure_separation=req.structure_separation,
            amount=req.amount,
            edge_protect=req.edge_protect,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"MGC 梯度提取失败: {exc}") from exc

    info["reference_source"] = ref_source
    workspace.apply_with_mask(
        doc,
        f"MGC 参考巡天去光害 ({ref_source})",
        req.model_dump(exclude={"doc_id"}),
        out,
    )
    if doc.stf_enabled:
        doc.refresh_auto_stf()

    grad_summary = None
    if req.create_gradient_doc:
        base = doc.name.rsplit(".", 1)[0]
        g_doc = workspace.create_document(
            f"{base}_MGC_Gradient.fits",
            grad_vis,
            header={"OBJECT": f"{doc.name} MGC Gradient Model"},
            stf_enabled=False,
            stf_linked=True,
        )
        grad_summary = g_doc.summary()

    return {"document": doc.summary(), "mgc_info": info, "gradient_doc": grad_summary}


class ContinuumBlendRequest(BaseModel):
    rgb_doc_id: str
    ha_doc_id: str
    k_scale: float = 0.0
    ha_boost: float = 0.85
    hb_ratio: float = 0.15
    bg_threshold_sigma: float = 1.2
    protect_stars: bool = True
    create_ha_pure_doc: bool = False


@router.post("/processes/continuum-blend")
def run_continuum_blend_api(req: ContinuumBlendRequest) -> dict[str, Any]:
    try:
        rgb_doc = workspace.get_doc(req.rgb_doc_id)
        ha_doc = workspace.get_doc(req.ha_doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    try:
        out, ha_pure, info = continuum_subtract_blend(
            rgb_doc.data,
            ha_doc.data,
            k_scale=req.k_scale,
            ha_boost=req.ha_boost,
            hb_ratio=req.hb_ratio,
            bg_threshold_sigma=req.bg_threshold_sigma,
            protect_stars=req.protect_stars,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    workspace.apply_with_mask(
        rgb_doc,
        f"Ha 连续谱扣除与注入 (k={info['k_used']})",
        req.model_dump(exclude={"rgb_doc_id"}),
        out,
    )
    if rgb_doc.stf_enabled:
        rgb_doc.refresh_auto_stf()

    pure_summary = None
    if req.create_ha_pure_doc:
        base = ha_doc.name.rsplit(".", 1)[0]
        p_doc = workspace.create_document(
            f"{base}_PureHa.fits",
            ha_pure,
            header=dict(ha_doc.header),
            stf_enabled=True,
            stf_linked=True,
        )
        pure_summary = p_doc.summary()

    return {"document": rgb_doc.summary(), "ha_pure_doc": pure_summary, "info": info}


class ImageBlendRequest(BaseModel):
    base_doc_id: str
    blend_doc_id: str
    mode: str = "screen"
    opacity: float = 0.75
    invert_top: bool = False
    protect_bg: bool = False
    create_new: bool = False


@router.post("/processes/image-blend")
def run_image_blend_api(req: ImageBlendRequest) -> dict[str, Any]:
    try:
        base_doc = workspace.get_doc(req.base_doc_id)
        top_doc = workspace.get_doc(req.blend_doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    out = blend_images(
        base_doc.data,
        top_doc.data,
        mode=req.mode,
        opacity=req.opacity,
        invert_top=req.invert_top,
        protect_bg=req.protect_bg,
    )
    if req.create_new:
        bname = base_doc.name.rsplit(".", 1)[0]
        nd = workspace.create_document(
            f"{bname}_Blend_{req.mode}.fits",
            out,
            header=dict(base_doc.header),
            stf_enabled=base_doc.stf_enabled,
            stf_linked=base_doc.stf_linked,
        )
        return {"document": nd.summary(), "created_new": True}

    workspace.apply_with_mask(
        base_doc,
        f"ImageBlend ({req.mode} · {int(req.opacity * 100)}%)",
        req.model_dump(exclude={"base_doc_id"}),
        out,
    )
    if base_doc.stf_enabled:
        base_doc.refresh_auto_stf()
    return {"document": base_doc.summary(), "created_new": False}


class StarProbeRequest(BaseModel):
    doc_id: str
    x: float
    y: float
    box_radius: int = 15


@router.post("/diagnostics/star-probe")
def star_psf_probe_api(req: StarProbeRequest) -> dict[str, Any]:
    try:
        doc = workspace.get_doc(req.doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return probe_single_star_psf(doc.data, req.x, req.y, header=doc.header, box_radius=req.box_radius)


@router.get("/ai/hub")
def get_ai_model_hub_api() -> dict[str, Any]:
    return {"hub": OPEN_SOURCE_MODEL_HUB, "status": get_onnx_runtime_info()}


class DownloadModelRequest(BaseModel):
    model_id: str | None = None
    url: str | None = None
    filename: str | None = None


@router.post("/ai/models/download")
def download_onnx_model_api(req: DownloadModelRequest) -> dict[str, Any]:
    try:
        res = download_onnx_model(model_id=req.model_id, url=req.url, filename=req.filename)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"开源模型下载/加载失败: {exc}") from exc
    return {**res, "status": get_onnx_runtime_info()}
