"""Pre-processing & Stacking (WBPP 2.x) endpoints."""

from __future__ import annotations

import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from backend.engine.io_handler import (
    SUPPORTED_IMAGE_EXTS,
    generate_synthetic_stack_dataset,
)
from backend.engine.preprocess import (
    CalibrationShapeError,
    run_wbpp_grouped_pipeline,
    run_wbpp_pipeline,
)
from backend.engine.wbpp_inputs import StagedEntry, WBPPStaging
from backend.state import workspace

router = APIRouter(prefix="/api/stacking", tags=["stacking"])


async def spool_wbpp_uploads(
    files: list[UploadFile] | None,
    directory: Path,
) -> list[tuple[str, Path]]:
    paths = []
    for file in files or []:
        with NamedTemporaryFile(dir=directory, prefix="upload_", delete=False) as destination:
            await run_in_threadpool(shutil.copyfileobj, file.file, destination, 1024 * 1024)
            path = Path(destination.name)
            if destination.tell():
                paths.append((file.filename or "frame.fits", path))
    return paths


async def _decode_uploads(
    staging: WBPPStaging,
    files: list[UploadFile] | None,
    raw_cfa: bool,
) -> list[StagedEntry]:
    paths = await spool_wbpp_uploads(files, staging.root)
    return await run_in_threadpool(staging.stage, paths, raw_cfa=raw_cfa)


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
        staging = WBPPStaging()
        with staging:
            pattern = None if debayer_pattern.upper() == "NONE" else debayer_pattern.upper()
            use_cfa = pattern is not None or cfa_drizzle
            light_entries = await _decode_uploads(staging, lights, raw_cfa=use_cfa)
            dark_entries = await _decode_uploads(staging, darks, raw_cfa=use_cfa)
            flat_entries = await _decode_uploads(staging, flats, raw_cfa=use_cfa)
            fd_entries = await _decode_uploads(staging, flat_darks, raw_cfa=use_cfa)
            bias_entries = await _decode_uploads(staging, biases, raw_cfa=use_cfa)
            await run_in_threadpool(staging.prepare)
            excl_set = {s.strip() for s in excluded_filenames.split(",") if s.strip()}

            if auto_group_filters:
                groups = await run_in_threadpool(
                    run_wbpp_grouped_pipeline,
                    scratch_dir=staging.root,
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
                            **staging.master_header(),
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

            master, diagnostics = await run_in_threadpool(
                run_wbpp_pipeline,
                scratch_dir=staging.root,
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
            master_header = staging.master_header()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"叠加处理失败: {exc}") from exc

    doc = workspace.create_document(
        name=output_name or "Master_Light.fits",
        data=master,
        header={
            **master_header,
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


def _directory_paths(directory: str | None) -> list[tuple[str, Path]]:
    if not directory:
        return []
    path = Path(directory).expanduser().resolve()
    if not path.is_dir():
        raise HTTPException(status_code=404, detail=f"本地目录不存在: {path}")
    return [
        (file.name, file) for file in sorted(path.iterdir())
        if file.is_file() and file.suffix.lower() in SUPPORTED_IMAGE_EXTS
    ]


@router.post("/wbpp-local")
def run_wbpp_local(req: LocalWBPPRequest) -> dict[str, Any]:
    """Run WBPP directly from local macOS disk directories without browser file uploads."""
    pattern = None if req.debayer_pattern.upper() == "NONE" else req.debayer_pattern.upper()
    use_cfa = pattern is not None or req.cfa_drizzle
    staging = WBPPStaging()
    with staging:
        light_entries = staging.stage(_directory_paths(req.lights_dir), raw_cfa=use_cfa)
        if not light_entries:
            raise HTTPException(status_code=400, detail="亮场目录内未找到可用图像文件")
        dark_entries = staging.stage(_directory_paths(req.darks_dir), raw_cfa=use_cfa)
        flat_entries = staging.stage(_directory_paths(req.flats_dir), raw_cfa=use_cfa)
        bias_entries = staging.stage(_directory_paths(req.biases_dir), raw_cfa=use_cfa)

        staging.prepare()
        try:
            master, diag = run_wbpp_pipeline(
                scratch_dir=staging.root,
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
                drop_size=req.drop_size,
            )
        except CalibrationShapeError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    doc = workspace.create_document(
        name=req.output_name or "Local_Master_Light.fits",
        data=master,
        header={**staging.master_header(), "OBJECT": "Local Master", "NFRAMES": str(len(light_entries))},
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
