"""FastAPI routes for AstroLab v10.5: Continuous Polar-Zernike BXT-Lite, Interactive FFT Spectrum/Notch & External AI Manifests."""

from __future__ import annotations

import base64
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.engine.ai_onnx import discover_external_ai_manifests, register_external_ai_manifest
from backend.engine.bxt_radial import bxt_radial_continuous_deconvolution
from backend.engine.fft_filter import fft_notch_filter, render_fft_spectrum_png
from backend.state import workspace

router = APIRouter(prefix="/api/v105", tags=["v105"])


class BXTRadialRequest(BaseModel):
    doc_id: str
    correct_only: bool = False
    sharpen_stars: float = 0.50
    adjust_halos: float = 0.25
    sharpen_nonstellar: float = 0.40
    l0_sparsity: float = 0.010
    radial_nodes: int = 4
    iterations: int = 12
    align_channels: bool = True


class FFTInteractiveNotchRequest(BaseModel):
    doc_id: str
    custom_notches: list[list[float]] = Field(default_factory=list)
    auto_detect: bool = True
    threshold_sigma: float = 5.5
    notch_radius: float = 4.0
    dc_protect_radius: int = 12
    strength: float = 1.0


class ExternalAIManifestRequest(BaseModel):
    id: str
    name: str
    onnx_file: str
    task: str = "custom"
    tile_size: int = 256
    overlap: int = 48
    pre_stretch: bool = False
    target_bg: float = 0.22
    residual_mode: str = "direct"
    version: str = "1.0.0"


@router.post("/bxt-radial")
def run_bxt_radial_endpoint(req: BXTRadialRequest) -> dict[str, Any]:
    doc = workspace.get_doc(req.doc_id)
    out, meta = bxt_radial_continuous_deconvolution(
        doc.data,
        correct_only=req.correct_only,
        sharpen_stars=req.sharpen_stars,
        adjust_halos=req.adjust_halos,
        sharpen_nonstellar=req.sharpen_nonstellar,
        l0_sparsity=req.l0_sparsity,
        radial_nodes=req.radial_nodes,
        iterations=req.iterations,
        align_channels=req.align_channels,
    )
    workspace.apply_with_mask(doc, "BXT-Lite 连续极坐标复原", req.model_dump(), out, op="bxt_radial")
    return {"document": doc.summary(), "bxt_meta": meta}


@router.get("/fft/spectrum/{doc_id}")
def get_fft_spectrum_preview(doc_id: str, max_dim: int = 512) -> dict[str, Any]:
    doc = workspace.get_doc(doc_id)
    png_bytes = render_fft_spectrum_png(doc.data, max_dim=max_dim)
    b64_png = base64.b64encode(png_bytes).decode("ascii")
    return {
        "width": int(doc.data.shape[1]),
        "height": int(doc.data.shape[0]),
        "spectrum_png_base64": f"data:image/png;base64,{b64_png}",
    }


@router.post("/fft/notch")
def apply_fft_interactive_notch_endpoint(req: FFTInteractiveNotchRequest) -> dict[str, Any]:
    doc = workspace.get_doc(req.doc_id)
    out, meta = fft_notch_filter(
        doc.data,
        auto_detect=req.auto_detect,
        threshold_sigma=req.threshold_sigma,
        notch_radius=req.notch_radius,
        dc_protect_radius=req.dc_protect_radius,
        strength=req.strength,
        custom_notches=req.custom_notches,
    )
    workspace.apply_with_mask(doc, "FFT 频域交互陷波", req.model_dump(), out, op="fft_notch")
    return {"document": doc.summary(), "fft_meta": meta}


@router.get("/ai/manifests")
def list_external_ai_manifests() -> dict[str, Any]:
    return {"manifests": discover_external_ai_manifests()}


@router.post("/ai/manifests/register")
def register_external_ai_manifest_endpoint(req: ExternalAIManifestRequest) -> dict[str, Any]:
    spec = register_external_ai_manifest(req.model_dump())
    return {"registered": spec}
