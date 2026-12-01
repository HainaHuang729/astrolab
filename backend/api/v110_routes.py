"""FastAPI routes for AstroLab v11.0: Row-Strip Streaming WBPP, Offline XPSD Spectral Packs & Dirty-Data Guard."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from backend.engine.dirty_guard import DirtyDataDiagnosticError, decode_dirty_sample
from backend.engine.wbpp_streaming import benchmark_300frame_60mp_streaming
from backend.engine.xpsd_catalog import (
    FILTER_CURVES,
    SENSOR_QE_PROFILES,
    build_offline_xpsd_pack,
    xpsd_manager,
)

router = APIRouter(prefix="/api/v110", tags=["v110"])


class MountXPSDRequest(BaseModel):
    pack_id: str
    path: str


class BuildXPSDRequest(BaseModel):
    pack_id: str = "allsky_gaia_xpsd_v1"
    dest_path: str
    n_allsky_background: int = 8000


@router.get("/xpsd/profiles")
def get_xpsd_profiles() -> dict[str, Any]:
    return {
        "sensors": {k: v["name"] for k, v in SENSOR_QE_PROFILES.items()},
        "filters": sorted(FILTER_CURVES.keys()),
        "mounted_packs": xpsd_manager.list_mounted(),
    }


@router.post("/xpsd/build-and-mount")
def build_and_mount_xpsd_endpoint(req: BuildXPSDRequest) -> dict[str, Any]:
    built = build_offline_xpsd_pack(req.dest_path, n_allsky_background=req.n_allsky_background)
    mounted = xpsd_manager.mount_pack(req.pack_id, req.dest_path)
    return {"built": built, "mounted": mounted}


@router.post("/xpsd/mount")
def mount_xpsd_endpoint(req: MountXPSDRequest) -> dict[str, Any]:
    return xpsd_manager.mount_pack(req.pack_id, req.path)


@router.get("/xpsd/query")
def query_xpsd_cone_endpoint(
    ra: float,
    dec: float,
    fov_deg: float = 2.0,
    mag_limit: float = 16.0,
    sensor_id: str = "sony_imx455",
    filter_id: str = "uv_ir_cut",
) -> dict[str, Any]:
    return xpsd_manager.query_cone(
        ra_deg=ra,
        dec_deg=dec,
        fov_deg=fov_deg,
        mag_limit=mag_limit,
        sensor_id=sensor_id,
        filter_id=filter_id,
    )


@router.post("/wbpp/stream-benchmark")
def run_stream_benchmark_endpoint(
    n_frames: int = 300,
    height: int = 512,
    width: int = 9504,
    method: str = "winsorized_sigma",
) -> dict[str, Any]:
    return benchmark_300frame_60mp_streaming(n_frames=n_frames, height=height, width=width, method=method)


@router.post("/dirty/inspect")
async def inspect_dirty_file_endpoint(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        res = decode_dirty_sample(file.filename or "sample.fits", raw)
        arr = res["data"]
        return {
            "ok": True,
            "brand": res["brand"],
            "shape": list(arr.shape),
            "dtype": str(arr.dtype),
            "warnings": res["warnings"],
            "anomalies": res["anomalies"],
        }
    except DirtyDataDiagnosticError as exc:
        raise HTTPException(status_code=422, detail=exc.to_dict()) from exc
