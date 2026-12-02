"""Asynchronous job submission, SSE real-time progress stream, cancellation, and artifact download API."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from backend.api.downloads import attachment_headers
from backend.api.stacking import spool_wbpp_uploads
from backend.engine.ai_onnx import run_ai_task
from backend.engine.io_handler import (
    export_image_bytes,
    generate_synthetic_stack_dataset,
)
from backend.engine.jobs import JobContext, job_manager
from backend.engine.mosaic import generate_synthetic_mosaic_panels, stitch_mosaic
from backend.engine.pipeline import AUTO_PRESETS, apply_single_step
from backend.engine.preprocess import run_wbpp_pipeline
from backend.engine.wbpp_inputs import WBPPStaging
from backend.registry import get_process, run_registered_process
from backend.state import workspace

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class JobSubmitRequest(BaseModel):
    kind: str  # process | auto_pipeline | ai_run | export | wbpp_demo | mosaic_demo | benchmark_delay
    doc_id: str | None = None
    op: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    title: str | None = None


def _get_doc_or_raise(doc_id: str | None):
    if not doc_id:
        raise ValueError("缺少 doc_id")
    return workspace.get_doc(doc_id)


@router.get("")
def list_recent_jobs() -> dict[str, Any]:
    return {
        "jobs": job_manager.list_jobs(),
        "active_workers": job_manager.active_worker_count(),
    }


@router.get("/{job_id}")
def get_job_status(job_id: str) -> dict[str, Any]:
    try:
        return job_manager.get(job_id).snapshot()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{job_id}/events")
async def stream_job_events(job_id: str) -> StreamingResponse:
    try:
        job_manager.get(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return StreamingResponse(
        job_manager.stream_sse(job_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{job_id}/cancel")
def cancel_job(job_id: str) -> dict[str, Any]:
    try:
        snap = job_manager.cancel(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    snap["active_workers"] = job_manager.active_worker_count()
    return snap


@router.get("/{job_id}/download")
def download_job_artifact(job_id: str) -> Response:
    try:
        raw, media_type, fname = job_manager.get_artifact(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    headers = attachment_headers(fname)
    return Response(content=raw, media_type=media_type, headers=headers)


@router.post("/submit")
def submit_async_job(req: JobSubmitRequest) -> dict[str, Any]:
    kind = req.kind.strip().lower()

    if kind == "process":
        if not req.doc_id or not req.op:
            raise HTTPException(status_code=400, detail="process 任务需要提供 doc_id 与 op")
        try:
            doc = workspace.get_doc(req.doc_id)
            spec = get_process(req.op)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        title = req.title or spec.name
        input_copy = doc.data.copy()
        params_copy = dict(req.params)

        def _run_proc(ctx: JobContext) -> dict[str, Any]:
            ctx.report(0.12, f"准备执行 {spec.name}", f"{doc.width}×{doc.height}")
            out, meta = run_registered_process(spec.id, input_copy, params_copy)
            ctx.report(0.88, "应用遮罩并写入非破坏式历史栈", doc.name)
            if spec.disables_stf:
                doc.stf_enabled = False
            workspace.apply_with_mask(doc, spec.name, params_copy, out, op=spec.id, meta=meta)
            if doc.stf_enabled:
                doc.refresh_auto_stf()
            return {"document": doc.summary(), "meta": meta}

        rec = job_manager.submit(kind="process", title=title, fn=_run_proc, doc_id=doc.id)
        return rec.snapshot()

    if kind == "auto_pipeline":
        try:
            doc = _get_doc_or_raise(req.doc_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        preset_key = str(req.params.get("preset", "broadband_nebula"))
        preset = AUTO_PRESETS.get(preset_key)
        if preset is None:
            raise HTTPException(status_code=400, detail=f"未知的一键预设: {preset_key}")

        def _run_pipe(ctx: JobContext) -> dict[str, Any]:
            steps = preset["steps"]
            for idx, step in enumerate(steps, start=1):
                ctx.report(idx / (len(steps) + 1), f"执行预设第 {idx}/{len(steps)} 步", step["label"])
                op = step["op"]
                s_params = step.get("params") or {}
                out, meta = apply_single_step(doc.data, op, s_params)
                ctx.check()
                workspace.apply_with_mask(doc, step["label"], s_params, out, respect_mask=False, op=op, meta=meta)
                if op in ("mas", "arcsinh", "ghs", "histogram"):
                    doc.stf_enabled = False
            doc.refresh_auto_stf()
            return {"document": doc.summary(), "preset": preset["name"]}

        rec = job_manager.submit(kind="auto_pipeline", title=req.title or f"一键预设：{preset['name']}", fn=_run_pipe, doc_id=doc.id)
        return rec.snapshot()

    if kind == "ai_run":
        try:
            doc = _get_doc_or_raise(req.doc_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        p = dict(req.params)
        input_copy = doc.data.copy()

        def _run_ai(ctx: JobContext) -> dict[str, Any]:
            ctx.report(0.10, "初始化 ONNX / CoreML 推理会话", str(p.get("model_name", "builtin")))
            out, info = run_ai_task(
                input_copy,
                task=str(p.get("task", "starless")),
                model_name=str(p.get("model_name", "builtin")),
                tile_size=int(p["tile_size"]) if p.get("tile_size") is not None else None,
                overlap=int(p["overlap"]) if p.get("overlap") is not None else None,
                blend_amount=float(p.get("blend_amount", 1.0)),
                prefer_coreml=bool(p.get("prefer_coreml", True)),
                pre_stretch=bool(p.get("pre_stretch", False)),
                profile=p.get("profile"),
                target_bg=float(p.get("target_bg", 0.22)),
                cond_vec=p.get("cond_vec"),
                guard_margin=int(p["guard_margin"]) if p.get("guard_margin") is not None else None,
                auto_linear_norm=p.get("auto_linear_norm"),
            )
            ctx.report(0.92, "合并推理分块并提交历史", doc.name)
            if p.get("create_new"):
                base = doc.name.rsplit(".", 1)[0]
                nd = workspace.create_document(
                    f"{base}_AI_{p.get('task', 'starless')}.fits",
                    out,
                    header=dict(doc.header),
                    stf_enabled=doc.stf_enabled,
                    stf_linked=doc.stf_linked,
                )
                return {"document": nd.summary(), "ai_info": info, "created_new": True}
            workspace.apply_with_mask(
                doc,
                f"AI 推理 ({p.get('model_name', 'builtin')}:{p.get('task', 'starless')})",
                p,
                out,
                op="ai_onnx" if p.get("model_name", "builtin") != "builtin" else "",
            )
            if doc.stf_enabled:
                doc.refresh_auto_stf()
            return {"document": doc.summary(), "ai_info": info, "created_new": False}

        rec = job_manager.submit(kind="ai_run", title=req.title or "AI 分块推理", fn=_run_ai, doc_id=doc.id)
        return rec.snapshot()

    if kind == "export":
        try:
            doc = _get_doc_or_raise(req.doc_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        fmt = str(req.params.get("fmt", "tiff16"))
        apply_stf = bool(req.params.get("apply_stf", False))
        icc = str(req.params.get("icc_profile", "srgb"))
        snap_data = doc.data.copy()
        snap_hdr = dict(doc.header)
        stf_en = apply_stf and doc.stf_enabled
        stf_p = dict(doc.stf_params)

        def _run_exp(ctx: JobContext) -> dict[str, Any]:
            ctx.report(0.25, "准备全分辨率浮点矩阵与色彩配置", f"{doc.width}×{doc.height} ({icc})")
            raw, media_type, ext = export_image_bytes(
                snap_data,
                snap_hdr,
                fmt=fmt,
                stf_enabled=stf_en,
                stf_params=stf_p,
                icc_profile=icc,
            )
            ctx.report(0.85, "完成编码封装，准备下载载荷", f"{round(len(raw) / 1024, 1)} KB")
            base = doc.name.rsplit(".", 1)[0]
            fname = f"{base}_astrolab.{ext}"
            return {
                "filename": fname,
                "size_bytes": len(raw),
                "format": fmt,
                "_artifact_bytes": raw,
                "_artifact_filename": fname,
                "_artifact_media_type": media_type,
            }

        rec = job_manager.submit(kind="export", title=req.title or f"全尺寸导出 ({fmt.upper()})", fn=_run_exp, doc_id=doc.id)
        return rec.snapshot()

    if kind == "wbpp_demo":
        p = dict(req.params)

        def _run_wbpp_demo(ctx: JobContext) -> dict[str, Any]:
            ctx.report(0.10, "生成合成亮场与暗平偏置校准集", "5 Lights + Satellite")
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
                do_align=True,
                dark_optimization=bool(p.get("dark_optimization", False)),
                do_local_norm=bool(p.get("do_local_norm", False)),
                drizzle_scale=int(p.get("drizzle_scale", 1)),
                use_quality_weights=bool(p.get("use_quality_weights", True)),
                integration_method=str(p.get("method", "winsorized_sigma")),
                sigma_low=float(p.get("sigma_low", 2.8)),
                sigma_high=float(p.get("sigma_high", 2.8)),
            )
            ctx.report(0.92, "生成叠加主图文档", "Master_Stacked_Clean")
            suffix = "_2xDrizzle" if int(p.get("drizzle_scale", 1)) > 1 else ""
            master_doc = workspace.create_document(
                name=f"Master_Stacked_Clean{suffix}.fits",
                data=master,
                header={"OBJECT": "Synthetic Stacked", "NFRAMES": "5"},
                stf_enabled=True,
                stf_linked=True,
            )
            return {
                "document": master_doc.summary(),
                "raw_comparison_doc": sat_doc.summary(),
                "diagnostics": diagnostics,
            }

        rec = job_manager.submit(kind="wbpp_demo", title=req.title or "WBPP 3.0 校准配准叠加", fn=_run_wbpp_demo)
        return rec.snapshot()

    if kind == "mosaic_demo":
        p = dict(req.params)

        def _run_mos_demo(ctx: JobContext) -> dict[str, Any]:
            ctx.report(0.10, "生成双视野重叠星云面板", "2 Panels")
            panels = generate_synthetic_mosaic_panels()
            panel_docs = [
                workspace.create_document(fn, arr, stf_enabled=True, stf_linked=True).summary()
                for fn, arr in panels
            ]
            mosaic, info = stitch_mosaic(
                panels,
                feather_px=int(p.get("feather_px", 48)),
                match_gradients=bool(p.get("match_gradients", True)),
                blend_mode=str(p.get("blend_mode", "feather")),
            )
            ctx.report(0.92, "写入广域马赛克主文档", f"{info['width']}×{info['height']}")
            mos_doc = workspace.create_document(
                "Mosaic_WideField_Stitched.fits",
                mosaic,
                header={"OBJECT": "Mosaic Demo", "NPANELS": "2"},
                stf_enabled=True,
                stf_linked=True,
            )
            return {"document": mos_doc.summary(), "panel_docs": panel_docs, "mosaic_info": info}

        rec = job_manager.submit(kind="mosaic_demo", title=req.title or "多面板无缝马赛克拼接", fn=_run_mos_demo)
        return rec.snapshot()

    if kind == "benchmark_delay":
        # Multi-stage controllable heavy buffer task for concurrent cancellation & memory reclamation stress tests
        steps = max(4, min(100, int(req.params.get("steps", 20))))
        step_ms = max(10, min(500, int(req.params.get("step_ms", 60))))
        alloc_mb = max(0, min(128, int(req.params.get("alloc_mb", 16))))

        def _run_sim(ctx: JobContext) -> dict[str, Any]:
            import numpy as np

            scratch = np.ones((alloc_mb * 256, 1024), dtype=np.float32) if alloc_mb > 0 else None
            try:
                for i in range(1, steps + 1):
                    ctx.report(i / (steps + 1), f"阶段演算 ({i}/{steps})", f"缓冲 {alloc_mb}MB")
                    deadline = time.monotonic() + (step_ms / 1000.0)
                    while time.monotonic() < deadline:
                        ctx.check()
                        time.sleep(min(0.015, max(0.002, deadline - time.monotonic())))
                return {"steps_completed": steps, "scratch_sum": float(scratch[0, 0]) if scratch is not None else 0.0}
            finally:
                del scratch

        rec = job_manager.submit(kind="benchmark_delay", title=req.title or "多阶段并发压测任务", fn=_run_sim)
        return rec.snapshot()

    raise HTTPException(status_code=400, detail=f"不支持的异步任务类型: {req.kind}")


@router.post("/stacking-upload")
async def submit_stacking_upload_job(
    lights: list[UploadFile] = File(...),
    darks: list[UploadFile] | None = File(default=None),
    flats: list[UploadFile] | None = File(default=None),
    flat_darks: list[UploadFile] | None = File(default=None),
    biases: list[UploadFile] | None = File(default=None),
    debayer_pattern: str = Form(default="NONE"),
    cfa_drizzle: bool = Form(default=False),
    drizzle_scale: int = Form(default=1),
    integration_method: str = Form(default="winsorized_sigma"),
    sigma_low: float = Form(default=2.8),
    sigma_high: float = Form(default=2.8),
    pedestal: float = Form(default=0.0),
    max_fwhm: float = Form(default=0.0),
    max_eccentricity: float = Form(default=0.0),
    do_cosmetic: bool = Form(default=True),
    do_align: bool = Form(default=True),
    distortion_correction: bool = Form(default=False),
    dark_optimization: bool = Form(default=False),
    do_local_norm: bool = Form(default=False),
    use_quality_weights: bool = Form(default=True),
    weight_formula: str | None = Form(default=None),
    excluded_filenames: str | None = Form(default=None),
    output_name: str = Form(default="Master_Light.fits"),
) -> dict[str, Any]:
    pattern = None if debayer_pattern.upper() == "NONE" else debayer_pattern.upper()
    use_cfa = pattern is not None or cfa_drizzle
    excl_set = {s.strip() for s in (excluded_filenames or "").split(",") if s.strip()}

    staging = WBPPStaging()
    try:
        l_paths = await spool_wbpp_uploads(lights, staging.root)
        d_paths = await spool_wbpp_uploads(darks, staging.root)
        f_paths = await spool_wbpp_uploads(flats, staging.root)
        fd_paths = await spool_wbpp_uploads(flat_darks, staging.root)
        b_paths = await spool_wbpp_uploads(biases, staging.root)
    except BaseException:
        staging.cleanup()
        raise

    def _run_stack(ctx: JobContext) -> dict[str, Any]:
        ctx.report(0.08, "解码上传亮场与校准帧", f"{len(l_paths)} 亮场")
        l_entries = staging.stage(((name, path) for name, path in l_paths if name not in excl_set), raw_cfa=use_cfa)
        if not l_entries:
            raise ValueError("所有亮场均被手动剔除，至少保留 1 帧")
        d_entries = staging.stage(d_paths, raw_cfa=use_cfa)
        f_entries = staging.stage(f_paths, raw_cfa=use_cfa)
        fd_entries = staging.stage(fd_paths, raw_cfa=use_cfa)
        b_entries = staging.stage(b_paths, raw_cfa=use_cfa)
        staging.prepare()

        master, diagnostics = run_wbpp_pipeline(
            light_items=[(name, path) for name, path, _ in l_entries],
            darks=[path for _, path, _ in d_entries],
            flats=[path for _, path, _ in f_entries],
            flat_darks=[path for _, path, _ in fd_entries],
            biases=[path for _, path, _ in b_entries],
            scratch_dir=staging.root,
            debayer_pattern=pattern,
            drizzle_scale=drizzle_scale,
            cfa_drizzle=cfa_drizzle,
            integration_method=integration_method,
            sigma_low=sigma_low,
            sigma_high=sigma_high,
            pedestal=pedestal,
            max_fwhm=max_fwhm,
            max_eccentricity=max_eccentricity,
            do_cosmetic=do_cosmetic,
            do_align=do_align,
            distortion_correction=distortion_correction,
            dark_optimization=dark_optimization,
            do_local_norm=do_local_norm,
            use_quality_weights=use_quality_weights,
            weight_formula=weight_formula,
        )
        ctx.report(0.94, "创建叠加主图文档", output_name)
        doc = workspace.create_document(
            name=output_name or "Master_Light.fits",
            data=master,
            header={**staging.master_header(), "OBJECT": "Stacked Master", "NFRAMES": str(len(l_entries))},
            stf_enabled=True,
            stf_linked=True,
        )
        return {"document": doc.summary(), "diagnostics": diagnostics}

    try:
        rec = job_manager.submit(kind="wbpp_upload", title=f"WBPP 叠加 ({len(l_paths)} 帧)", fn=_run_stack)
    except Exception:
        staging.cleanup()
        raise
    rec.future.add_done_callback(lambda _: staging.cleanup())
    return rec.snapshot()
