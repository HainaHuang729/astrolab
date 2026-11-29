"""Document management, preview rendering, histogram, STF, probe, undo/redo, and export routes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.engine.io_handler import (
    export_image_bytes,
    generate_synthetic_nebula,
    load_image_bytes,
)
from backend.engine.preprocess import measure_subframe_quality
from backend.engine.project import load_project_bytes, save_project_bytes
from backend.engine.stf import (
    apply_stf_params,
    compute_auto_stf,
    compute_histogram,
    render_preview_png,
)
from backend.state import workspace

router = APIRouter(prefix="/api/documents", tags=["documents"])


class STFUpdateRequest(BaseModel):
    enabled: bool | None = None
    linked: bool | None = None
    auto: bool = False
    shadows_clipping: float = -2.8
    target_bg: float = 0.25
    stf_params: dict[str, list[float]] | None = None


def _get_doc_or_404(doc_id: str):
    try:
        return workspace.get_doc(doc_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("")
def list_documents() -> dict[str, Any]:
    return {"documents": [d.summary() for d in workspace.documents.values()]}


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    filename = file.filename or "untitled.fits"
    try:
        data, header = load_image_bytes(filename, raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"图像解析失败: {exc}") from exc
    doc = workspace.create_document(name=filename, data=data, header=header, stf_enabled=True)
    return {"document": doc.summary()}


@router.post("/demo")
def create_demo_document() -> dict[str, Any]:
    data, header = generate_synthetic_nebula()
    doc = workspace.create_document(
        name="M42_Synthetic_Linear.fits",
        data=data,
        header=header,
        stf_enabled=True,
        stf_linked=True,
    )
    return {"document": doc.summary()}


@router.get("/{doc_id}")
def get_document(doc_id: str) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    hist = compute_histogram(doc.data)
    return {"document": doc.summary(), "header": doc.header, "stats": hist["stats"]}


@router.get("/{doc_id}/quality")
def get_document_quality(doc_id: str) -> dict[str, Any]:
    from backend.engine.denoise_sharpen import measure_psf_moffat, noise_evaluation

    doc = _get_doc_or_404(doc_id)
    quality = measure_subframe_quality(doc.data)
    quality.update(noise_evaluation(doc.data))
    moffat = measure_psf_moffat(doc.data, max_stars=12)
    quality["moffat_beta"] = moffat.get("median_beta", 3.0)
    quality["corner_tilt_pct"] = moffat.get("corner_tilt_pct", 0.0)
    return {
        "doc_id": doc.id,
        "name": doc.name,
        "width": doc.width,
        "height": doc.height,
        "channels": doc.channels,
        "quality": quality,
        "header": doc.header,
    }


@router.get("/{doc_id}/project/save")
def save_document_project(doc_id: str) -> Response:
    doc = _get_doc_or_404(doc_id)
    raw = save_project_bytes(doc)
    base = doc.name.rsplit(".", 1)[0]
    headers = {"Content-Disposition": f'attachment; filename="{base}.astrolab"'}
    return Response(content=raw, media_type="application/octet-stream", headers=headers)


@router.post("/project/load")
async def load_document_project(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        doc = load_project_bytes(raw, workspace)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"工程加载失败: {exc}") from exc
    return {"document": doc.summary()}


@router.get("/{doc_id}/recipe")
def get_document_recipe(doc_id: str) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    return doc.export_recipe()


@router.delete("/{doc_id}")
def delete_document(doc_id: str) -> dict[str, str]:
    _get_doc_or_404(doc_id)
    workspace.delete_doc(doc_id)
    return {"deleted": doc_id}


@router.post("/{doc_id}/duplicate")
def duplicate_document(doc_id: str) -> dict[str, Any]:
    src = _get_doc_or_404(doc_id)
    clone = workspace.create_document(
        name=f"{src.name}_copy",
        data=src.data.copy(),
        header=dict(src.header),
        stf_enabled=src.stf_enabled,
        stf_linked=src.stf_linked,
    )
    return {"document": clone.summary()}


@router.post("/{doc_id}/undo")
def undo_document(doc_id: str) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    ok = doc.undo()
    if doc.stf_enabled:
        doc.refresh_auto_stf()
    return {"changed": ok, "document": doc.summary()}


@router.post("/{doc_id}/redo")
def redo_document(doc_id: str) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    ok = doc.redo()
    if doc.stf_enabled:
        doc.refresh_auto_stf()
    return {"changed": ok, "document": doc.summary()}


@router.post("/{doc_id}/history/{index}")
def jump_history(doc_id: str, index: int) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    if not doc.jump_history(index):
        raise HTTPException(status_code=400, detail="无效的历史索引")
    if doc.stf_enabled:
        doc.refresh_auto_stf()
    return {"document": doc.summary()}


@router.post("/{doc_id}/history/{index}/toggle")
def toggle_history_step(doc_id: str, index: int) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    if not doc.toggle_step(index):
        raise HTTPException(status_code=400, detail="该历史节点不支持非破坏式切换")
    if doc.stf_enabled:
        doc.refresh_auto_stf()
    return {"document": doc.summary()}


@router.post("/{doc_id}/history/{index}/edit")
def edit_history_step(doc_id: str, index: int, body: dict[str, Any]) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    params = body.get("params")
    if not isinstance(params, dict):
        raise HTTPException(status_code=400, detail="参数格式错误")
    try:
        if not doc.edit_step(index, params):
            raise HTTPException(status_code=400, detail="该历史节点不支持参数重编辑")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if doc.stf_enabled:
        doc.refresh_auto_stf()
    return {"document": doc.summary()}


@router.delete("/{doc_id}/history/{index}")
def delete_history_step(doc_id: str, index: int) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    if not doc.delete_step(index):
        raise HTTPException(status_code=400, detail="无法删除原始图像节点")
    if doc.stf_enabled:
        doc.refresh_auto_stf()
    return {"document": doc.summary()}


@router.get("/{doc_id}/preview")
def get_preview(
    doc_id: str,
    stf: int | None = Query(default=None),
    version: str = Query(default="current"),
    show_mask: int | None = Query(default=None),
    max_dim: int = Query(default=1600, ge=64, le=4096),
) -> Response:
    doc = _get_doc_or_404(doc_id)
    arr = doc.get_version_data(version)
    use_stf = doc.stf_enabled if stf is None else bool(stf)
    stf_params = (
        compute_auto_stf(arr, linked=doc.stf_linked)
        if version != "current" and use_stf
        else doc.stf_params
    )
    mask_arr = workspace.resolve_mask(doc)
    show_m = doc.mask_show_overlay if show_mask is None else bool(show_mask)
    png_bytes = render_preview_png(
        arr,
        stf_enabled=use_stf,
        stf_params=stf_params,
        mask_data=mask_arr,
        show_mask_overlay=show_m,
        max_dim=max_dim,
    )
    return Response(content=png_bytes, media_type="image/png")


@router.get("/{doc_id}/histogram")
def get_histogram(
    doc_id: str,
    bins: int = Query(default=256, ge=32, le=512),
    x_min: float = Query(default=0.0, ge=0.0, lt=1.0),
    x_max: float = Query(default=1.0, gt=0.0, le=1.0),
) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    return compute_histogram(doc.data, bins=bins, x_min=x_min, x_max=x_max)


@router.get("/{doc_id}/probe")
def probe_pixel(doc_id: str, x: int = Query(...), y: int = Query(...)) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    if x < 0 or x >= doc.width or y < 0 or y >= doc.height:
        return {"in_bounds": False, "x": x, "y": y}
    px = doc.data[y, x]
    if doc.channels == 1:
        val = float(px)
        return {
            "in_bounds": True,
            "x": x,
            "y": y,
            "channels": 1,
            "linear": [round(val, 6)],
            "adu16": [int(round(val * 65535))],
        }
    vals = [round(float(px[c]), 6) for c in range(3)]
    return {
        "in_bounds": True,
        "x": x,
        "y": y,
        "channels": 3,
        "linear": vals,
        "adu16": [int(round(v * 65535)) for v in vals],
    }


@router.post("/{doc_id}/stf")
def update_stf(doc_id: str, body: STFUpdateRequest) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    if body.enabled is not None:
        doc.stf_enabled = body.enabled
    if body.linked is not None:
        doc.stf_linked = body.linked
    if body.stf_params is not None:
        doc.stf_params = body.stf_params
    if body.auto or (body.linked is not None and body.stf_params is None):
        doc.stf_params = compute_auto_stf(
            doc.data,
            linked=doc.stf_linked,
            shadows_clipping=body.shadows_clipping,
            target_bg=body.target_bg,
        )
    return {"document": doc.summary()}


@router.post("/{doc_id}/stf/apply")
def bake_stf(doc_id: str) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    stretched = apply_stf_params(doc.data, doc.stf_params)
    workspace.apply_with_mask(
        doc,
        "固化 STF 拉伸",
        {"stf_params": doc.stf_params},
        stretched,
        op="stf_bake",
    )
    doc.stf_enabled = False
    doc.refresh_auto_stf()
    return {"document": doc.summary()}


@router.get("/{doc_id}/export")
def export_document(
    doc_id: str,
    fmt: str = Query(default="fits"),
    apply_stf: bool = Query(default=False),
    icc_profile: str = Query(default="srgb"),
) -> Response:
    doc = _get_doc_or_404(doc_id)
    try:
        raw, media_type, ext = export_image_bytes(
            doc.data,
            doc.header,
            fmt=fmt,
            stf_enabled=apply_stf and doc.stf_enabled,
            stf_params=doc.stf_params,
            icc_profile=icc_profile,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"导出失败: {exc}") from exc

    base = doc.name.rsplit(".", 1)[0]
    headers = {"Content-Disposition": f'attachment; filename="{base}_astrolab.{ext}"'}
    return Response(content=raw, media_type=media_type, headers=headers)


class HeaderEditRequest(BaseModel):
    set_keys: dict[str, str] = Field(default_factory=dict)
    delete_keys: list[str] = Field(default_factory=list)


@router.get("/{doc_id}/header")
def get_document_header(doc_id: str) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    return {"doc_id": doc.id, "header": dict(doc.header)}


@router.post("/{doc_id}/header")
def update_document_header(doc_id: str, req: HeaderEditRequest) -> dict[str, Any]:
    doc = _get_doc_or_404(doc_id)
    for k in req.delete_keys:
        doc.header.pop(str(k).strip().upper(), None)
    for k, v in req.set_keys.items():
        key = str(k).strip().upper()[:8]
        if key:
            doc.header[key] = str(v)[:68]
    return {"document": doc.summary(), "header": dict(doc.header)}


class LocalPathRequest(BaseModel):
    path: str


@router.post("/open-local")
def open_local_document(req: LocalPathRequest) -> dict[str, Any]:
    """Open an image file directly from macOS local disk without browser upload copy."""
    p = Path(req.path).expanduser().resolve()
    if not p.is_file():
        raise HTTPException(status_code=404, detail=f"本地文件不存在: {p}")
    try:
        data, header = load_image_bytes(p.name, p.read_bytes())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"本地图像解析失败: {exc}") from exc
    doc = workspace.create_document(name=p.name, data=data, header=header, stf_enabled=True)
    return {"document": doc.summary(), "local_path": str(p)}


class ScanDirRequest(BaseModel):
    directory: str


@router.post("/scan-local-dir")
def scan_local_directory(req: ScanDirRequest) -> dict[str, Any]:
    """List supported astrophotography files inside a local macOS directory."""
    d = Path(req.directory).expanduser().resolve()
    if not d.is_dir():
        raise HTTPException(status_code=404, detail=f"本地目录不存在: {d}")
    exts = {".fit", ".fits", ".fts", ".xisf", ".tif", ".tiff", ".png", ".jpg", ".jpeg", ".cr2", ".cr3", ".nef", ".arw", ".dng"}
    files = [
        {"name": f.name, "path": str(f), "size_mb": round(f.stat().st_size / (1024 * 1024), 2)}
        for f in sorted(d.iterdir())
        if f.is_file() and f.suffix.lower() in exts
    ]
    return {"directory": str(d), "count": len(files), "files": files}


@router.get("/{doc_id}/export-annotated")
def export_annotated_document(
    doc_id: str,
    catalogs: str | None = Query(default=None),
    grid: bool = Query(default=True),
    stars: bool = Query(default=True),
    compass: bool = Query(default=True),
    nameplate: bool = Query(default=False),
    title: str | None = Query(default=None),
    subtitle: str | None = Query(default=None),
) -> Response:
    from backend.engine.astrometry import render_annotated_png

    doc = _get_doc_or_404(doc_id)
    cat_list = [c.strip() for c in catalogs.split(",") if c.strip()] if catalogs is not None else None
    png_bytes = render_annotated_png(
        doc.data,
        doc.header,
        stf_enabled=doc.stf_enabled,
        stf_params=doc.stf_params,
        catalogs=cat_list,
        show_grid=grid,
        show_stars=stars,
        show_compass=compass,
        nameplate=nameplate,
        title=title,
        subtitle=subtitle,
    )
    base = doc.name.rsplit(".", 1)[0]
    headers = {"Content-Disposition": f'attachment; filename="{base}_annotated.png"'}
    return Response(content=png_bytes, media_type="image/png", headers=headers)
