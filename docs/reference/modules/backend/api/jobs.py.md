# AstroLab reference for `backend/api/jobs.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/api/jobs.py)

## `_get_doc_or_raise`

```python
def _get_doc_or_raise(doc_id: str | None)
```

[Source](../../../../../backend/api/jobs.py#L38-L41)

## `list_recent_jobs`

```python
def list_recent_jobs() -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L45-L49)

## `get_job_status`

```python
def get_job_status(job_id: str) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L53-L57)

## `stream_job_events`

```python
async def stream_job_events(job_id: str) -> StreamingResponse
```

[Source](../../../../../backend/api/jobs.py#L61-L75)

## `cancel_job`

```python
def cancel_job(job_id: str) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L79-L85)

## `download_job_artifact`

```python
def download_job_artifact(job_id: str) -> Response
```

[Source](../../../../../backend/api/jobs.py#L89-L98)

## `submit_async_job`

```python
def submit_async_job(req: JobSubmitRequest) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L102-L348)

## `submit_async_job._run_proc`

```python
def _run_proc(ctx: JobContext) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L118-L127)

## `submit_async_job._run_pipe`

```python
def _run_pipe(ctx: JobContext) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L142-L154)

## `submit_async_job._run_ai`

```python
def _run_ai(ctx: JobContext) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L167-L204)

## `submit_async_job._run_exp`

```python
def _run_exp(ctx: JobContext) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L222-L242)

## `submit_async_job._run_wbpp_demo`

```python
def _run_wbpp_demo(ctx: JobContext) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L250-L290)

## `submit_async_job._run_mos_demo`

```python
def _run_mos_demo(ctx: JobContext) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L298-L319)

## `submit_async_job._run_sim`

```python
def _run_sim(ctx: JobContext) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L330-L343)

## `submit_stacking_upload_job`

```python
async def submit_stacking_upload_job( lights: list[UploadFile] = File(...), darks: list[UploadFile] | None = File(default=None), flats: list[UploadFile] | None = File(default=None), flat_darks: list[UploadFile] | None = File(default=None), biases: list[UploadFile] | None = File(default=None), debayer_pattern: str = Form(default="NONE"), cfa_drizzle: bool = Form(default=False), drizzle_scale: int = Form(default=1), integration_method: str = Form(default="winsorized_sigma"), sigma_low: float = Form(default=2.8), sigma_high: float = Form(default=2.8), pedestal: float = Form(default=0.0), max_fwhm: float = Form(default=0.0), max_eccentricity: float = Form(default=0.0), do_cosmetic: bool = Form(default=True), do_align: bool = Form(default=True), distortion_correction: bool = Form(default=False), dark_optimization: bool = Form(default=False), do_local_norm: bool = Form(default=False), use_quality_weights: bool = Form(default=True), weight_formula: str | None = Form(default=None), excluded_filenames: str | None = Form(default=None), output_name: str = Form(default="Master_Light.fits"), ) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L352-L443)

## `submit_stacking_upload_job._run_stack`

```python
def _run_stack(ctx: JobContext) -> dict[str, Any]
```

[Source](../../../../../backend/api/jobs.py#L392-L435)
