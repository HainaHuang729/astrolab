# AstroLab reference for `backend/engine/jobs.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/jobs.py)

## `JobContext.is_cancelled`

```python
def is_cancelled(self) -> bool
```

[Source](../../../../../backend/engine/jobs.py#L32-L33)

## `JobContext.check`

```python
def check(self) -> None
```

> Raise JobCancelledError immediately if cancellation was requested.

[Source](../../../../../backend/engine/jobs.py#L35-L38)

## `JobContext.report`

```python
def report(self, progress: float, stage: str, detail: str = "") -> None
```

> Check cancellation and push a stage progress event (0.0 .. 1.0).

[Source](../../../../../backend/engine/jobs.py#L40-L43)

## `get_current_job_context`

```python
def get_current_job_context() -> JobContext | None
```

> Return active JobContext if running inside a managed background job thread.

[Source](../../../../../backend/engine/jobs.py#L46-L48)

## `check_cancel`

```python
def check_cancel() -> None
```

> Cooperative cancellation checkpoint usable anywhere in backend/engine.

[Source](../../../../../backend/engine/jobs.py#L51-L55)

## `report_job_progress`

```python
def report_job_progress(progress: float, stage: str, detail: str = "") -> None
```

> Push progress stage if inside a background job; also checks cancellation.

[Source](../../../../../backend/engine/jobs.py#L58-L62)

## `JobRecord.elapsed_ms`

```python
def elapsed_ms(self) -> int
```

[Source](../../../../../backend/engine/jobs.py#L90-L93)

## `JobRecord.snapshot`

```python
def snapshot(self) -> dict[str, Any]
```

[Source](../../../../../backend/engine/jobs.py#L95-L115)

## `JobManager.__init__`

```python
def __init__(self, max_workers: int = 4) -> None
```

[Source](../../../../../backend/engine/jobs.py#L123-L131)

## `JobManager.active_worker_count`

```python
def active_worker_count(self) -> int
```

[Source](../../../../../backend/engine/jobs.py#L133-L135) · [Call site in test_v90.py](../../../../../backend/tests/test_v90.py#L205)

## `JobManager._emit_event`

```python
def _emit_event(self, rec: JobRecord, event_type: str) -> None
```

[Source](../../../../../backend/engine/jobs.py#L137-L142)

## `JobManager._record_stage`

```python
def _record_stage(self, rec: JobRecord, progress: float, stage: str, detail: str = "") -> None
```

[Source](../../../../../backend/engine/jobs.py#L144-L156)

## `JobManager.submit`

```python
def submit( self, kind: str, title: str, fn: Callable[[JobContext], dict[str, Any]], doc_id: str | None = None, ) -> JobRecord
```

[Source](../../../../../backend/engine/jobs.py#L158-L248)

## `JobManager.submit._worker`

```python
def _worker() -> None
```

[Source](../../../../../backend/engine/jobs.py#L181-L245)

## `JobManager.get`

```python
def get(self, job_id: str) -> JobRecord
```

[Source](../../../../../backend/engine/jobs.py#L250-L255) · [Call site in process_registry_demo.py](../../../../../examples/process_registry_demo.py#L41) · [Call site in test_all.py](../../../../../backend/tests/test_all.py#L210) · [Call site in test_dehaze.py](../../../../../backend/tests/test_dehaze.py#L74)

## `JobManager.list_jobs`

```python
def list_jobs(self, limit: int = 20) -> list[dict[str, Any]]
```

[Source](../../../../../backend/engine/jobs.py#L257-L261)

## `JobManager.cancel`

```python
def cancel(self, job_id: str, wait_timeout_s: float = 1.4) -> dict[str, Any]
```

[Source](../../../../../backend/engine/jobs.py#L263-L288)

## `JobManager.get_artifact`

```python
def get_artifact(self, job_id: str) -> tuple[bytes, str, str]
```

[Source](../../../../../backend/engine/jobs.py#L290-L298)

## `JobManager.stream_sse`

```python
async def stream_sse(self, job_id: str) -> AsyncIterator[str]
```

> Yield Server-Sent Events (SSE) frames from event index 0 through terminal state.

[Source](../../../../../backend/engine/jobs.py#L300-L320)
