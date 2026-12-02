"""FastAPI routes for AstroLab v11.5: AST-Sandboxed Plugins (`~/.astrolab/plugins/`) & Differential Photometry."""

from __future__ import annotations

import base64
import math
from typing import Any

import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.engine.photometry import (
    observation_metadata,
    render_light_curve_png,
    run_differential_photometry_sequence,
)
from backend.engine.plugin_sandbox import (
    PluginSecurityError,
    default_plugin_dir,
    discover_and_register_plugins,
    validate_plugin_source_ast,
)
from backend.state import workspace

router = APIRouter(prefix="/api/v115", tags=["v115"])


class InstallPluginRequest(BaseModel):
    filename: str
    source_code: str


class PhotometryDocsRequest(BaseModel):
    doc_ids: list[str]
    target_xy: tuple[float, float]
    comp_xys: list[tuple[float, float]]
    comp_mags: list[float] | None = None
    check_xy: tuple[float, float] | None = None
    times_jd: list[float] | None = None
    target_name: str | None = None
    filter_band: str | None = None
    obscode: str | None = None
    chart: str | None = None
    comp_label: str | None = None
    check_label: str | None = None


@router.get("/plugins")
def list_plugins_endpoint() -> dict[str, Any]:
    return discover_and_register_plugins(force_reload=False)


@router.post("/plugins/reload")
def reload_plugins_endpoint() -> dict[str, Any]:
    return discover_and_register_plugins(force_reload=True)


@router.post("/plugins/install")
def install_plugin_endpoint(req: InstallPluginRequest) -> dict[str, Any]:
    try:
        validate_plugin_source_ast(req.source_code, filename=req.filename)
    except PluginSecurityError as exc:
        raise HTTPException(status_code=400, detail={"blocked": True, "reason": str(exc)}) from exc

    safe_name = "".join(c for c in req.filename if c.isalnum() or c in ("_", "-", "."))
    if not safe_name.endswith(".py"):
        safe_name += ".py"
    p_dir = default_plugin_dir()
    p_dir.mkdir(parents=True, exist_ok=True)
    (p_dir / safe_name).write_text(req.source_code, encoding="utf-8")
    return discover_and_register_plugins(plugin_dir=p_dir, force_reload=True)


@router.post("/photometry/run-docs")
def run_photometry_on_docs_endpoint(req: PhotometryDocsRequest) -> dict[str, Any]:
    try:
        docs = [workspace.get_doc(did) for did in req.doc_ids]
        times_jd, band = observation_metadata([doc.header for doc in docs], req.times_jd, req.filter_band)
        order = sorted(range(len(docs)), key=times_jd.__getitem__)
        res = run_differential_photometry_sequence(
            [docs[i].data for i in order],
            target_xy=req.target_xy,
            comp_xys=req.comp_xys,
            comp_mags=req.comp_mags,
            check_xy=req.check_xy,
            times_jd=[times_jd[i] for i in order],
            target_name=req.target_name,
            filter_band=band,
            obscode=req.obscode, chart=req.chart, comp_label=req.comp_label, check_label=req.check_label,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    png_b64 = base64.b64encode(render_light_curve_png(res)).decode("ascii")
    res["plot_png_base64"] = f"data:image/png;base64,{png_b64}"
    return res


@router.post("/photometry/demo-transit")
def run_demo_exoplanet_transit_endpoint(n_frames: int = 40) -> dict[str, Any]:
    """Synthesize a realistic 40-frame exoplanet transit sequence with seeing & thin clouds and measure it."""
    nf = max(12, min(80, int(n_frames)))
    rng = np.random.default_rng(1150)
    h, w = 96, 96
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)

    t_mag0 = 11.50
    c_mags = [11.20, 11.80, 12.10]
    k_mag0 = 11.95

    frames = []
    true_mags = []
    jds = []
    for i in range(nf):
        phase = (i / float(nf - 1)) * 2.0 - 1.0  # -1 .. +1 across transit window
        # Smooth box-like Mandel-Agol style 0.032 mag (3%) hot-Jupiter transit dip
        in_transit = 1.0 / (1.0 + math.exp((abs(phase) - 0.36) / 0.04))
        true_mag = t_mag0 + 0.032 * in_transit
        true_mags.append(true_mag)
        jds.append(2460645.5 + i * (180.0 / 86400.0))

        # Fluctuating seeing (sigma = 1.0..1.7 px => FWHM 2.35..4.0 px) & thin clouds (0.45..1.00 transmission)
        sig_see = float(rng.uniform(1.05, 1.65))
        cloud_tr = float(0.75 + 0.25 * math.cos(0.45 * i) - 0.18 * (0.3 < phase < 0.6))
        dx_drift = 0.04 * i + float(rng.normal(0.0, 0.12))
        dy_drift = -0.03 * i + float(rng.normal(0.0, 0.12))

        frame = np.full((h, w), 0.05 * (1.2 - 0.2 * cloud_tr), dtype=np.float64)
        stars_spec = [
            (48.0 + dx_drift, 48.0 + dy_drift, true_mag),
            (22.0 + dx_drift, 24.0 + dy_drift, c_mags[0]),
            (74.0 + dx_drift, 26.0 + dy_drift, c_mags[1]),
            (25.0 + dx_drift, 72.0 + dy_drift, c_mags[2]),
            (72.0 + dx_drift, 70.0 + dy_drift, k_mag0),
        ]
        norm_2d = 1.0 / (2.0 * math.pi * sig_see * sig_see)
        for sx, sy, mg in stars_spec:
            tot_f = 4.2 * (10.0 ** (-0.4 * (mg - 11.0))) * cloud_tr
            frame += tot_f * norm_2d * np.exp(-0.5 * (((xx - sx) ** 2 + (yy - sy) ** 2) / (sig_see ** 2)))

        frame += rng.normal(0.0, 0.00025, size=(h, w))
        frames.append(np.clip(frame, 0.0, 1.0).astype(np.float32))

    res = run_differential_photometry_sequence(
        frames,
        target_xy=(48.0, 48.0),
        comp_xys=[(22.0, 24.0), (74.0, 26.0), (25.0, 72.0)],
        comp_mags=c_mags,
        check_xy=(72.0, 70.0),
        times_jd=jds,
        target_name="HD-209458b-SIM", obscode="DEMO", chart="SYNTHETIC", check_label="SIM-CHECK",
        filter_band="V",
    )
    meas_mags = np.array([p["mag"] for p in res["points"]], dtype=np.float64)
    rms_err = float(np.sqrt(np.mean((meas_mags - np.asarray(true_mags)) ** 2)))
    res["true_mags"] = [round(m, 5) for m in true_mags]
    res["rms_error_mag"] = round(rms_err, 5)
    png_b64 = base64.b64encode(render_light_curve_png(res)).decode("ascii")
    res["plot_png_base64"] = f"data:image/png;base64,{png_b64}"
    return res
