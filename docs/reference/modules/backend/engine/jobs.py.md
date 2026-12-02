# AstroLab reference for `backend/engine/jobs.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/jobs.py)

## `JobContext.is_cancelled`

```python
def is_cancelled(self) -> bool
```

Implementation excerpt

~~~python
return self.cancel_event.is_set()
~~~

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

Implementation excerpt

~~~python
t0 = self.started_at if self.started_at is not None else self.created_at
t1 = self.finished_at if self.finished_at is not None else time.monotonic()
return max(0, int(round((t1 - t0) * 1000.0)))
~~~

[Source](../../../../../backend/engine/jobs.py#L90-L93)

## `JobRecord.snapshot`

```python
def snapshot(self) -> dict[str, Any]
```

Implementation excerpt

~~~python
return {
    "job_id": self.job_id,
    "id": self.job_id,
    "kind": self.kind,
…
~~~

[Source](../../../../../backend/engine/jobs.py#L95-L115)

## `JobManager.__init__`

```python
def __init__(self, max_workers: int = 4) -> None
```

Implementation excerpt

~~~python
self._lock = threading.Lock()
self._jobs: dict[str, JobRecord] = {}
self._order: list[str] = []
self._active_threads: set[int] = set()
…
~~~

[Source](../../../../../backend/engine/jobs.py#L123-L131)

## `JobManager.active_worker_count`

```python
def active_worker_count(self) -> int
```

Implementation excerpt

~~~python
with self._lock:
    return len(self._active_threads)
~~~

[Source](../../../../../backend/engine/jobs.py#L133-L135)

## `JobManager._emit_event`

```python
def _emit_event(self, rec: JobRecord, event_type: str) -> None
```

Implementation excerpt

~~~python
payload = rec.snapshot()
payload["event"] = event_type
with rec.cond:
    rec.events.append({"event": event_type, "data": payload})
…
~~~

[Source](../../../../../backend/engine/jobs.py#L137-L142)

## `JobManager._record_stage`

```python
def _record_stage(self, rec: JobRecord, progress: float, stage: str, detail: str = "") -> None
```

Implementation excerpt

~~~python
rec.progress = max(rec.progress, float(progress))
rec.stage = stage
rec.detail = detail
entry = {
…
~~~

[Source](../../../../../backend/engine/jobs.py#L144-L156)

## `JobManager.submit`

```python
def submit( self, kind: str, title: str, fn: Callable[[JobContext], dict[str, Any]], doc_id: str | None = None, ) -> JobRecord
```

Implementation excerpt

~~~python
job_id = uuid.uuid4().hex[:12]
rec = JobRecord(job_id=job_id, kind=kind, title=title, doc_id=doc_id)

with self._lock:
…
~~~

[Source](../../../../../backend/engine/jobs.py#L158-L248)

## `JobManager.submit._worker`

```python
def _worker() -> None
```

Implementation excerpt

~~~python
tid = threading.get_ident()
with self._lock:
    self._active_threads.add(tid)
rec.started_at = time.monotonic()
…
~~~

[Source](../../../../../backend/engine/jobs.py#L181-L245)

## `JobManager.get`

```python
def get(self, job_id: str) -> JobRecord
```

Implementation excerpt

~~~python
with self._lock:
    rec = self._jobs.get(job_id)
if rec is None:
    raise KeyError(f"任务不存在: {job_id}")
…
~~~

[Source](../../../../../backend/engine/jobs.py#L250-L255)

## `JobManager.list_jobs`

```python
def list_jobs(self, limit: int = 20) -> list[dict[str, Any]]
```

Implementation excerpt

~~~python
with self._lock:
    ids = list(self._order[-limit:])
    recs = [self._jobs[jid] for jid in reversed(ids) if jid in self._jobs]
return [r.snapshot() for r in recs]
~~~

[Source](../../../../../backend/engine/jobs.py#L257-L261)

## `JobManager.cancel`

```python
def cancel(self, job_id: str, wait_timeout_s: float = 1.4) -> dict[str, Any]
```

Implementation excerpt

~~~python
rec = self.get(job_id)
rec.cancel_event.set()
if rec.future is not None and rec.future.cancel():
    rec.status = "cancelled"
…
~~~

[Source](../../../../../backend/engine/jobs.py#L263-L288)

## `JobManager.get_artifact`

```python
def get_artifact(self, job_id: str) -> tuple[bytes, str, str]
```

Implementation excerpt

~~~python
rec = self.get(job_id)
if rec.artifact_bytes is None:
    raise ValueError("该任务不包含可下载文件或文件已释放")
return (
…
~~~

[Source](../../../../../backend/engine/jobs.py#L290-L298)

## `JobManager.stream_sse`

```python
async def stream_sse(self, job_id: str) -> AsyncIterator[str]
```

> Yield Server-Sent Events (SSE) frames from event index 0 through terminal state.

[Source](../../../../../backend/engine/jobs.py#L300-L320)
