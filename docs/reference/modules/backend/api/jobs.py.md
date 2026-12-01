# AstroLab reference for `backend/api/jobs.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/jobs.py)

## `_get_doc_or_raise`

```python
def _get_doc_or_raise(doc_id: str | None)
```

Implementation excerpt

~~~python
if not doc_id:
    raise ValueError("缺少 doc_id")
return workspace.get_doc(doc_id)
~~~

[Source](../../../../../backend/api/jobs.py#L38-L41)

## `list_recent_jobs`

```python
def list_recent_jobs() -> dict[str, Any]
```

Implementation excerpt

~~~python
return {
    "jobs": job_manager.list_jobs(),
    "active_workers": job_manager.active_worker_count(),
}
~~~

[Source](../../../../../backend/api/jobs.py#L45-L49)

## `get_job_status`

```python
def get_job_status(job_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    return job_manager.get(job_id).snapshot()
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
~~~

[Source](../../../../../backend/api/jobs.py#L53-L57)

## `stream_job_events`

```python
async def stream_job_events(job_id: str) -> StreamingResponse
```

Implementation excerpt

~~~python
try:
    job_manager.get(job_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/jobs.py#L61-L75)

## `cancel_job`

```python
def cancel_job(job_id: str) -> dict[str, Any]
```

Implementation excerpt

~~~python
try:
    snap = job_manager.cancel(job_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/jobs.py#L79-L85)

## `download_job_artifact`

```python
def download_job_artifact(job_id: str) -> Response
```

Implementation excerpt

~~~python
try:
    raw, media_type, fname = job_manager.get_artifact(job_id)
except KeyError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
…
~~~

[Source](../../../../../backend/api/jobs.py#L89-L98)

## `submit_async_job`

```python
def submit_async_job(req: JobSubmitRequest) -> dict[str, Any]
```

Implementation excerpt

~~~python
kind = req.kind.strip().lower()

if kind == "process":
    if not req.doc_id or not req.op:
…
~~~

[Source](../../../../../backend/api/jobs.py#L102-L345)

## `submit_async_job._run_proc`

```python
def _run_proc(ctx: JobContext) -> dict[str, Any]
```

Implementation excerpt

~~~python
ctx.report(0.12, f"准备执行 {spec.name}", f"{doc.width}×{doc.height}")
out, meta = run_registered_process(spec.id, input_copy, params_copy)
ctx.report(0.88, "应用遮罩并写入非破坏式历史栈", doc.name)
if spec.disables_stf:
…
~~~

[Source](../../../../../backend/api/jobs.py#L118-L127)

## `submit_async_job._run_pipe`

```python
def _run_pipe(ctx: JobContext) -> dict[str, Any]
```

Implementation excerpt

~~~python
steps = preset["steps"]
for idx, step in enumerate(steps, start=1):
    ctx.report(idx / (len(steps) + 1), f"执行预设第 {idx}/{len(steps)} 步", step["label"])
    op = step["op"]
…
~~~

[Source](../../../../../backend/api/jobs.py#L142-L154)

## `submit_async_job._run_ai`

```python
def _run_ai(ctx: JobContext) -> dict[str, Any]
```

Implementation excerpt

~~~python
ctx.report(0.10, "初始化 ONNX / CoreML 推理会话", str(p.get("model_name", "builtin")))
out, info = run_ai_task(
    input_copy,
    task=str(p.get("task", "starless")),
…
~~~

[Source](../../../../../backend/api/jobs.py#L167-L201)

## `submit_async_job._run_exp`

```python
def _run_exp(ctx: JobContext) -> dict[str, Any]
```

Implementation excerpt

~~~python
ctx.report(0.25, "准备全分辨率浮点矩阵与色彩配置", f"{doc.width}×{doc.height} ({icc})")
raw, media_type, ext = export_image_bytes(
    snap_data,
    snap_hdr,
…
~~~

[Source](../../../../../backend/api/jobs.py#L219-L239)

## `submit_async_job._run_wbpp_demo`

```python
def _run_wbpp_demo(ctx: JobContext) -> dict[str, Any]
```

Implementation excerpt

~~~python
ctx.report(0.10, "生成合成亮场与暗平偏置校准集", "5 Lights + Satellite")
ds = generate_synthetic_stack_dataset()
light_items = [(fname, arr) for fname, arr, _ in ds["lights"]]
sat_name, sat_arr, _ = ds["lights"][2]
…
~~~

[Source](../../../../../backend/api/jobs.py#L247-L287)

## `submit_async_job._run_mos_demo`

```python
def _run_mos_demo(ctx: JobContext) -> dict[str, Any]
```

Implementation excerpt

~~~python
ctx.report(0.10, "生成双视野重叠星云面板", "2 Panels")
panels = generate_synthetic_mosaic_panels()
panel_docs = [
    workspace.create_document(fn, arr, stf_enabled=True, stf_linked=True).summary()
…
~~~

[Source](../../../../../backend/api/jobs.py#L295-L316)

## `submit_async_job._run_sim`

```python
def _run_sim(ctx: JobContext) -> dict[str, Any]
```

Implementation excerpt

~~~python
import numpy as np

scratch = np.ones((alloc_mb * 256, 1024), dtype=np.float32) if alloc_mb > 0 else None
try:
…
~~~

[Source](../../../../../backend/api/jobs.py#L327-L340)

## `submit_stacking_upload_job`

```python
async def submit_stacking_upload_job( lights: list[UploadFile] = File(...), darks: list[UploadFile] | None = File(default=None), flats: list[UploadFile] | None = File(default=None), flat_darks: list[UploadFile] | None = File(default=None), biases: list[UploadFile] | None = File(default=None), debayer_pattern: str = Form(default="NONE"), cfa_drizzle: bool = Form(default=False), drizzle_scale: int = Form(default=1), integration_method: str = Form(default="winsorized_sigma"), sigma_low: float = Form(default=2.8), sigma_high: float = Form(default=2.8), pedestal: float = Form(default=0.0), max_fwhm: float = Form(default=0.0), max_eccentricity: float = Form(default=0.0), do_cosmetic: bool = Form(default=True), do_align: bool = Form(default=True), distortion_correction: bool = Form(default=False), dark_optimization: bool = Form(default=False), do_local_norm: bool = Form(default=False), use_quality_weights: bool = Form(default=True), weight_formula: str | None = Form(default=None), excluded_filenames: str | None = Form(default=None), output_name: str = Form(default="Master_Light.fits"), ) -> dict[str, Any]
```

Implementation excerpt

~~~python
pattern = None if debayer_pattern.upper() == "NONE" else debayer_pattern.upper()
use_cfa = pattern is not None or cfa_drizzle
excl_set = {s.strip() for s in (excluded_filenames or "").split(",") if s.strip()}
…
~~~

[Source](../../../../../backend/api/jobs.py#L349-L440)

## `submit_stacking_upload_job._run_stack`

```python
def _run_stack(ctx: JobContext) -> dict[str, Any]
```

Implementation excerpt

~~~python
ctx.report(0.08, "解码上传亮场与校准帧", f"{len(l_paths)} 亮场")
l_entries = staging.stage(((name, path) for name, path in l_paths if name not in excl_set), raw_cfa=use_cfa)
if not l_entries:
    raise ValueError("所有亮场均被手动剔除，至少保留 1 帧")
…
~~~

[Source](../../../../../backend/api/jobs.py#L389-L432)
