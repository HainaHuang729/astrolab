"""Pre-processing & Stacking (WBPP 2.x) endpoints."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from backend.engine.io_handler import (
    SUPPORTED_IMAGE_EXTS,
    generate_synthetic_stack_dataset,
    load_image_bytes,
)
from backend.engine.preprocess import (
    drizzle_integrate_drop_shrink,
    run_wbpp_grouped_pipeline,
    run_wbpp_pipeline,
)
from backend.state import workspace

router = APIRouter(prefix="/api/stacking", tags=["stacking"])


async def _decode_uploads(
    files: list[UploadFile] | None,
    raw_cfa: bool = False,
) -> list[tuple[str, Any, dict[str, Any]]]:
    items: list[tuple[str, Any, dict[str, Any]]] = []
    if not files:
        return items
    for f in files:
        raw = await f.read()
        if not raw:
            continue
        fname = f.filename or "frame.fits"
        arr, hdr = load_image_bytes(fname, raw, raw_cfa=raw_cfa)
        items.append((fname, arr, hdr))
    return items


@router.post("/run")
async def run_stacking(
    lights: list[UploadFile] = File(...),
    darks: list[UploadFile] | None = File(default=None),
    flats: list[UploadFile] | None = File(default=None),
    flat_darks: list[UploadFile] | None = File(default=None),
    biases: list[UploadFile] | None = File(default=None),
    do_cosmetic: bool = Form(default=True),
    debayer_pattern: str = Form(default="NONE"),
    do_align: bool = Form(default=True),
    distortion_correction: bool = Form(default=False),
    dark_optimization: bool = Form(default=False),
    pedestal: float = Form(default=0.0),
    do_local_norm: bool = Form(default=False),
    drizzle_scale: int = Form(default=1),
    cfa_drizzle: bool = Form(default=False),
    auto_group_filters: bool = Form(default=False),
    use_quality_weights: bool = Form(default=True),
    max_fwhm: float = Form(default=0.0),
    max_eccentricity: float = Form(default=0.0),
    excluded_filenames: str = Form(default=""),
    integration_method: str = Form(default="winsorized_sigma"),
    sigma_low: float = Form(default=2.8),
    sigma_high: float = Form(default=2.8),
    weight_formula: str | None = Form(default=None),
    output_name: str = Form(default="Master_Light.fits"),
) -> dict[str, Any]:
    try:
        pattern = None if debayer_pattern.upper() == "NONE" else debayer_pattern.upper()
        use_cfa = pattern is not None or cfa_drizzle
        light_entries = await _decode_uploads(lights, raw_cfa=use_cfa)
        dark_entries = await _decode_uploads(darks, raw_cfa=use_cfa)
        flat_entries = await _decode_uploads(flats, raw_cfa=use_cfa)
        fd_entries = await _decode_uploads(flat_darks, raw_cfa=use_cfa)
        bias_entries = await _decode_uploads(biases, raw_cfa=use_cfa)
        excl_set = {s.strip() for s in excluded_filenames.split(",") if s.strip()}

        if auto_group_filters:
            groups = run_wbpp_grouped_pipeline(
                light_entries=light_entries,
                dark_entries=dark_entries or None,
                flat_entries=flat_entries or None,
                flat_dark_entries=fd_entries or None,
                bias_entries=bias_entries or None,
                do_cosmetic=do_cosmetic,
                debayer_pattern=pattern,
                do_align=do_align,
                distortion_correction=distortion_correction,
                dark_optimization=dark_optimization,
                pedestal=pedestal,
                do_local_norm=do_local_norm,
                drizzle_scale=drizzle_scale,
                cfa_drizzle=cfa_drizzle,
                use_quality_weights=use_quality_weights,
                max_fwhm=max_fwhm,
                max_eccentricity=max_eccentricity,
                excluded_filenames=excl_set or None,
                integration_method=integration_method,
                sigma_low=sigma_low,
                sigma_high=sigma_high,
                weight_formula=weight_formula,
            )
            created_docs = []
            combined_diag: list[dict[str, Any]] = []
            for filt, (master, diag) in groups.items():
                d = workspace.create_document(
                    name=f"Master_{filt}.fits",
                    data=master,
                    header={
                        "OBJECT": "Stacked Master",
                        "FILTER": filt,
                        "NFRAMES": str(len(diag)),
                        "DRIZZLE": f"{drizzle_scale}x",
                        "CFADRIZ": str(cfa_drizzle),
                    },
                    stf_enabled=True,
                    stf_linked=True,
                )
                created_docs.append(d.summary())
                combined_diag.extend(diag)
            return {
                "document": created_docs[0],
                "created_documents": created_docs,
                "filter_groups": list(groups.keys()),
                "diagnostics": combined_diag,
            }

        master, diagnostics = run_wbpp_pipeline(
            light_items=[(fn, arr) for fn, arr, _ in light_entries],
            darks=[arr for _, arr, _ in dark_entries] or None,
            flats=[arr for _, arr, _ in flat_entries] or None,
            flat_darks=[arr for _, arr, _ in fd_entries] or None,
            biases=[arr for _, arr, _ in bias_entries] or None,
            do_cosmetic=do_cosmetic,
            debayer_pattern=pattern,
            do_align=do_align,
            distortion_correction=distortion_correction,
            dark_optimization=dark_optimization,
            pedestal=pedestal,
            do_local_norm=do_local_norm,
            drizzle_scale=drizzle_scale,
            cfa_drizzle=cfa_drizzle,
            use_quality_weights=use_quality_weights,
            max_fwhm=max_fwhm,
            max_eccentricity=max_eccentricity,
            excluded_filenames=excl_set or None,
            integration_method=integration_method,
            sigma_low=sigma_low,
            sigma_high=sigma_high,
            weight_formula=weight_formula,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"叠加处理失败: {exc}") from exc

    doc = workspace.create_document(
        name=output_name or "Master_Light.fits",
        data=master,
        header={
            "OBJECT": "Stacked Master",
            "NFRAMES": str(len(light_entries)),
            "DRIZZLE": f"{drizzle_scale}x",
            "CFADRIZ": str(cfa_drizzle),
            "LOCALNORM": str(do_local_norm),
        },
        stf_enabled=True,
        stf_linked=True,
    )
    return {"document": doc.summary(), "diagnostics": diagnostics}


class LocalWBPPRequest(BaseModel):
    lights_dir: str
    darks_dir: str | None = None
    flats_dir: str | None = None
    biases_dir: str | None = None
    debayer_pattern: str = "NONE"
    cfa_drizzle: bool = False
    integration_method: str = "winsorized_sigma"
    sigma_low: float = 2.8
    sigma_high: float = 2.8
    drizzle_scale: int = 1
    drop_size: float = 1.0
    distortion_correction: bool = False
    dark_optimization: bool = False
    do_local_norm: bool = False
    use_quality_weights: bool = True
    weight_formula: str | None = None
    output_name: str = "Local_Master_Light.fits"


def _load_dir_entries(
    directory: str | None,
    raw_cfa: bool = False,
) -> list[tuple[str, Any, dict[str, Any]]]:
    if not directory:
        return []
    d = Path(directory).expanduser().resolve()
    if not d.is_dir():
        raise HTTPException(status_code=404, detail=f"本地目录不存在: {d}")
    entries = []
    for f in sorted(d.iterdir()):
        if f.is_file() and f.suffix.lower() in SUPPORTED_IMAGE_EXTS:
            arr, hdr = load_image_bytes(f.name, f.read_bytes(), raw_cfa=raw_cfa)
            entries.append((f.name, arr, hdr))
    return entries


@router.post("/wbpp-local")
def run_wbpp_local(req: LocalWBPPRequest) -> dict[str, Any]:
    """Run WBPP directly from local macOS disk directories without browser file uploads."""
    pattern = None if req.debayer_pattern.upper() == "NONE" else req.debayer_pattern.upper()
    use_cfa = pattern is not None or req.cfa_drizzle
    light_entries = _load_dir_entries(req.lights_dir, raw_cfa=use_cfa)
    if not light_entries:
        raise HTTPException(status_code=400, detail="亮场目录内未找到可用图像文件")
    dark_entries = _load_dir_entries(req.darks_dir, raw_cfa=use_cfa)
    flat_entries = _load_dir_entries(req.flats_dir, raw_cfa=use_cfa)
    bias_entries = _load_dir_entries(req.biases_dir, raw_cfa=use_cfa)

    if req.drizzle_scale >= 2 and req.drop_size < 0.99 and not dark_entries and not flat_entries:
        master, d_info = drizzle_integrate_drop_shrink(
            [arr for _, arr, _ in light_entries],
            scale=req.drizzle_scale,
            drop_size=req.drop_size,
        )
        diag = [{"filename": fn, "status": "OK", **d_info} for fn, _, _ in light_entries]
    else:
        master, diag = run_wbpp_pipeline(
            light_items=[(fn, arr) for fn, arr, _ in light_entries],
            darks=[arr for _, arr, _ in dark_entries] or None,
            flats=[arr for _, arr, _ in flat_entries] or None,
            biases=[arr for _, arr, _ in bias_entries] or None,
            debayer_pattern=pattern,
            cfa_drizzle=req.cfa_drizzle,
            distortion_correction=req.distortion_correction,
            dark_optimization=req.dark_optimization,
            do_local_norm=req.do_local_norm,
            drizzle_scale=req.drizzle_scale,
            use_quality_weights=req.use_quality_weights,
            integration_method=req.integration_method,
            sigma_low=req.sigma_low,
            sigma_high=req.sigma_high,
            weight_formula=req.weight_formula,
        )
        if req.drizzle_scale >= 2 and req.drop_size < 0.99:
            master, _ = drizzle_integrate_drop_shrink(
                [arr for _, arr, _ in light_entries],
                scale=req.drizzle_scale,
                drop_size=req.drop_size,
            )

    doc = workspace.create_document(
        name=req.output_name or "Local_Master_Light.fits",
        data=master,
        header={"OBJECT": "Local Zero-Copy Master", "NFRAMES": str(len(light_entries))},
        stf_enabled=True,
        stf_linked=True,
    )
    return {"document": doc.summary(), "diagnostics": diag, "local_dir": req.lights_dir}


@router.post("/demo")
def run_stacking_demo(
    integration_method: str = "winsorized_sigma",
    sigma_low: float = 2.8,
    sigma_high: float = 2.8,
    dark_optimization: bool = False,
    do_local_norm: bool = False,
    drizzle_scale: int = 1,
    use_quality_weights: bool = True,
) -> dict[str, Any]:
    """Generate a synthetic 5-light + calibration dataset (with satellite trail) and stack it."""
    ds = generate_synthetic_stack_dataset()
    light_items = [(fname, arr) for fname, arr, _ in ds["lights"]]

    sat_name, sat_arr, _ = ds["lights"][2]
    sat_doc = workspace.create_document(
        name=f"Raw_{sat_name}_WithSatellite",
        data=sat_arr,
        header={"NOTE": "Single raw light with satellite trail & vignetting"},
        stf_enabled=True,
        stf_linked=True,
    )

    master, diagnostics = run_wbpp_pipeline(
        light_items=light_items,
        darks=ds["darks"],
        flats=ds["flats"],
        biases=ds["biases"],
        do_cosmetic=True,
        debayer_pattern=None,
        do_align=True,
        dark_optimization=dark_optimization,
        do_local_norm=do_local_norm,
        drizzle_scale=drizzle_scale,
        use_quality_weights=use_quality_weights,
        integration_method=integration_method,
        sigma_low=sigma_low,
        sigma_high=sigma_high,
    )
    suffix = "_2xDrizzle" if drizzle_scale > 1 else ""
    master_doc = workspace.create_document(
        name=f"Master_Stacked_Clean{suffix}.fits",
        data=master,
        header={
            "OBJECT": "Synthetic Stacked",
            "METHOD": integration_method,
            "NFRAMES": "5",
            "DRIZZLE": f"{drizzle_scale}x",
        },
        stf_enabled=True,
        stf_linked=True,
    )
    return {
        "document": master_doc.summary(),
        "raw_comparison_doc": sat_doc.summary(),
        "diagnostics": diagnostics,
    }
