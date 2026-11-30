"""FastAPI routes for AstroLab v10.0: Apple Silicon Metal/MLX GPU Operators, Memory Guard & Release Gate."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from backend.engine.gpu_metal import (
    detect_compute_backend,
    gpu_atrous_wavelet,
    gpu_bxt_lite_deconv,
    gpu_linear_dehaze,
    gpu_multiscale_tgv_denoise,
    verify_gpu_cpu_parity_and_speedup,
)
from backend.engine.memory_guard import get_process_rss_mb, release_os_heap_arenas
from backend.state import workspace

router = APIRouter(prefix="/api/v10", tags=["v10"])


class GPUDehazeRequest(BaseModel):
    doc_id: str
    strength: float = 0.85
    t_min: float = 0.20
    subsample: int = 4


class GPUBXTRequest(BaseModel):
    doc_id: str
    psf_sigma: float = 1.8
    iterations: int = 6
    damping: float = 0.08
    luminance_only: bool = True


class GPUTGVRequest(BaseModel):
    doc_id: str
    strength: float = 0.045
    iterations: int = 6


class GPUWaveletRequest(BaseModel):
    doc_id: str
    gains: list[float] = [1.6, 1.35, 1.15, 1.0]
    denoise_sigma: float = 0.5


@router.get("/gpu/info")
def get_gpu_backend_status() -> dict[str, Any]:
    return {
        "compute": asdict(detect_compute_backend()),
        "rss_mb": round(get_process_rss_mb(), 2),
        "version": "10.0.0",
    }


@router.post("/gpu/dehaze")
def apply_gpu_dehaze(req: GPUDehazeRequest) -> dict[str, Any]:
    doc = workspace.get_doc(req.doc_id)
    out, meta = gpu_linear_dehaze(doc.data, strength=req.strength, t_min=req.t_min, subsample=req.subsample)
    workspace.apply_with_mask(doc, "LinearDehaze (GPU/Metal)", req.model_dump(), out, op="gpu_dehaze_fast")
    return {"document": doc.summary(), "gpu_meta": meta}


@router.post("/gpu/bxt-lite")
def apply_gpu_bxt(req: GPUBXTRequest) -> dict[str, Any]:
    doc = workspace.get_doc(req.doc_id)
    out, meta = gpu_bxt_lite_deconv(
        doc.data,
        psf_sigma=req.psf_sigma,
        iterations=req.iterations,
        damping=req.damping,
        luminance_only=req.luminance_only,
    )
    workspace.apply_with_mask(doc, "BXT-Lite (GPU/Metal)", req.model_dump(), out, op="gpu_bxt_fast")
    return {"document": doc.summary(), "gpu_meta": meta}


@router.post("/gpu/tgv")
def apply_gpu_tgv(req: GPUTGVRequest) -> dict[str, Any]:
    doc = workspace.get_doc(req.doc_id)
    out, meta = gpu_multiscale_tgv_denoise(doc.data, strength=req.strength, iterations=req.iterations)
    workspace.apply_with_mask(doc, "MultiscaleTGV (GPU/Metal)", req.model_dump(), out, op="multiscale_tgv")
    return {"document": doc.summary(), "gpu_meta": meta}


@router.post("/gpu/wavelet")
def apply_gpu_wavelet(req: GPUWaveletRequest) -> dict[str, Any]:
    doc = workspace.get_doc(req.doc_id)
    out, meta = gpu_atrous_wavelet(doc.data, gains=tuple(req.gains), denoise_sigma=req.denoise_sigma)
    workspace.apply_with_mask(doc, "AtrousWavelet (GPU/Metal)", req.model_dump(), out, op="planetary_wavelet")
    return {"document": doc.summary(), "gpu_meta": meta}


@router.post("/memory/gc")
def trigger_memory_relief() -> dict[str, Any]:
    before = get_process_rss_mb()
    release_os_heap_arenas()
    after = get_process_rss_mb()
    return {"before_rss_mb": round(before, 2), "after_rss_mb": round(after, 2)}


@router.post("/gpu/self-test")
def run_gpu_self_test(full_42mp: bool = False) -> dict[str, Any]:
    return verify_gpu_cpu_parity_and_speedup(full_scale_42mp=full_42mp)
