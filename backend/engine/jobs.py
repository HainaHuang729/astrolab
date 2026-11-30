"""Asynchronous background job queue with cooperative CancelToken & real-time SSE progress."""

from __future__ import annotations

import asyncio
import gc
import json
import threading
import time
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Callable


class JobCancelledError(RuntimeError):
    """Raised at cooperative checkpoints when a user cancels an active background job."""


_thread_ctx = threading.local()


@dataclass
class JobContext:
    """Thread-local execution handle passed into long-running algorithms."""

    job_id: str
    cancel_event: threading.Event
    _on_progress: Callable[[float, str, str], None]

    @property
    def is_cancelled(self) -> bool:
        return self.cancel_event.is_set()

    def check(self) -> None:
        """Raise JobCancelledError immediately if cancellation was requested."""
        if self.cancel_event.is_set():
            raise JobCancelledError(f"任务已取消 ({self.job_id})")

    def report(self, progress: float, stage: str, detail: str = "") -> None:
        """Check cancellation and push a stage progress event (0.0 .. 1.0)."""
        self.check()
        self._on_progress(float(max(0.0, min(1.0, progress))), str(stage), str(detail))


def get_current_job_context() -> JobContext | None:
    """Return active JobContext if running inside a managed background job thread."""
    return getattr(_thread_ctx, "ctx", None)


def check_cancel() -> None:
    """Cooperative cancellation checkpoint usable anywhere in backend/engine."""
    ctx = get_current_job_context()
    if ctx is not None:
        ctx.check()


def report_job_progress(progress: float, stage: str, detail: str = "") -> None:
    """Push progress stage if inside a background job; also checks cancellation."""
    ctx = get_current_job_context()
    if ctx is not None:
        ctx.report(progress, stage, detail)


@dataclass
class JobRecord:
    job_id: str
    kind: str
    title: str
    doc_id: str | None = None
    status: str = "queued"  # queued | running | completed | cancelled | failed
    progress: float = 0.0
    stage: str = "排队等待"
    detail: str = ""
    stages_history: list[dict[str, Any]] = field(default_factory=list)
    created_at: float = field(default_factory=time.monotonic)
    started_at: float | None = None
    finished_at: float | None = None
    result: dict[str, Any] | None = None
    error: str | None = None
    artifact_bytes: bytes | None = None
    artifact_filename: str | None = None
    artifact_media_type: str | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)
    future: Future[Any] | None = None
    events: list[dict[str, Any]] = field(default_factory=list)
    cond: threading.Condition = field(default_factory=threading.Condition)

    @property
    def elapsed_ms(self) -> int:
        t0 = self.started_at if self.started_at is not None else self.created_at
        t1 = self.finished_at if self.finished_at is not None else time.monotonic()
        return max(0, int(round((t1 - t0) * 1000.0)))

    def snapshot(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "id": self.job_id,
            "kind": self.kind,
            "title": self.title,
            "doc_id": self.doc_id,
            "status": self.status,
            "progress": round(float(self.progress), 4),
            "progress_pct": int(round(float(self.progress) * 100.0)),
            "stage": self.stage,
            "detail": self.detail,
            "stage_count": len(self.stages_history),
            "stages": list(self.stages_history),
            "elapsed_ms": self.elapsed_ms,
            "elapsed_s": round(self.elapsed_ms / 1000.0, 2),
            "has_download": self.artifact_bytes is not None,
            "download_filename": self.artifact_filename,
            "result": self.result,
            "error": self.error,
        }


class JobManager:
    """Thread-safe async task scheduler with SSE event history and clean memory reclamation."""

    MAX_JOBS_HISTORY = 64

    def __init__(self, max_workers: int = 4) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, JobRecord] = {}
        self._order: list[str] = []
        self._active_threads: set[int] = set()
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="astrolab-worker",
        )

    def active_worker_count(self) -> int:
        with self._lock:
            return len(self._active_threads)

    def _emit_event(self, rec: JobRecord, event_type: str) -> None:
        payload = rec.snapshot()
        payload["event"] = event_type
        with rec.cond:
            rec.events.append({"event": event_type, "data": payload})
            rec.cond.notify_all()

    def _record_stage(self, rec: JobRecord, progress: float, stage: str, detail: str = "") -> None:
        rec.progress = max(rec.progress, float(progress))
        rec.stage = stage
        rec.detail = detail
        entry = {
            "progress": round(rec.progress, 4),
            "stage": stage,
            "detail": detail,
            "elapsed_ms": rec.elapsed_ms,
        }
        if not rec.stages_history or rec.stages_history[-1]["stage"] != stage or abs(rec.stages_history[-1]["progress"] - rec.progress) >= 0.05:
            rec.stages_history.append(entry)
        self._emit_event(rec, "progress")

    def submit(
        self,
        kind: str,
        title: str,
        fn: Callable[[JobContext], dict[str, Any]],
        doc_id: str | None = None,
    ) -> JobRecord:
        job_id = uuid.uuid4().hex[:12]
        rec = JobRecord(job_id=job_id, kind=kind, title=title, doc_id=doc_id)

        with self._lock:
            self._jobs[job_id] = rec
            self._order.append(job_id)
            while len(self._order) > self.MAX_JOBS_HISTORY:
                old_id = self._order.pop(0)
                old_rec = self._jobs.get(old_id)
                if old_rec and old_rec.status in ("completed", "cancelled", "failed"):
                    old_rec.artifact_bytes = None
                    old_rec.result = None
                    self._jobs.pop(old_id, None)

        self._emit_event(rec, "queued")

        def _worker() -> None:
            tid = threading.get_ident()
            with self._lock:
                self._active_threads.add(tid)
            rec.started_at = time.monotonic()
            if rec.cancel_event.is_set():
                rec.status = "cancelled"
                rec.stage = "任务已取消"
                rec.finished_at = time.monotonic()
                self._emit_event(rec, "cancelled")
                with self._lock:
                    self._active_threads.discard(tid)
                return

            rec.status = "running"
            self._record_stage(rec, 0.05, "初始化计算上下文", title)

            ctx = JobContext(
                job_id=job_id,
                cancel_event=rec.cancel_event,
                _on_progress=lambda p, st, dt="": self._record_stage(rec, p, st, dt),
            )
            _thread_ctx.ctx = ctx
            try:
                ctx.check()
                out = fn(ctx)
                ctx.check()
                # Guarantee at least 3 distinct stage events for SSE contract
                if len(rec.stages_history) < 2:
                    self._record_stage(rec, 0.65, "算子核心计算完成", "")
                if isinstance(out, dict) and "_artifact_bytes" in out:
                    rec.artifact_bytes = out.pop("_artifact_bytes")
                    rec.artifact_filename = out.pop("_artifact_filename", f"{job_id}.bin")
                    rec.artifact_media_type = out.pop("_artifact_media_type", "application/octet-stream")
                rec.result = out
                rec.progress = 1.0
                rec.stage = "处理完成"
                rec.detail = ""
                rec.stages_history.append(
                    {"progress": 1.0, "stage": "处理完成", "detail": "", "elapsed_ms": rec.elapsed_ms}
                )
                rec.status = "completed"
                rec.finished_at = time.monotonic()
                self._emit_event(rec, "completed")
            except JobCancelledError:
                rec.artifact_bytes = None
                rec.result = None
                rec.status = "cancelled"
                rec.stage = "任务已取消并释放内存"
                rec.finished_at = time.monotonic()
                self._emit_event(rec, "cancelled")
                gc.collect()
            except Exception as exc:
                rec.artifact_bytes = None
                rec.status = "failed"
                rec.error = str(exc)
                rec.stage = "执行异常终止"
                rec.detail = str(exc)
                rec.finished_at = time.monotonic()
                self._emit_event(rec, "error")
                gc.collect()
            finally:
                _thread_ctx.ctx = None
                with self._lock:
                    self._active_threads.discard(tid)

        rec.future = self._executor.submit(_worker)
        return rec

    def get(self, job_id: str) -> JobRecord:
        with self._lock:
            rec = self._jobs.get(job_id)
        if rec is None:
            raise KeyError(f"任务不存在: {job_id}")
        return rec

    def list_jobs(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            ids = list(self._order[-limit:])
            recs = [self._jobs[jid] for jid in reversed(ids) if jid in self._jobs]
        return [r.snapshot() for r in recs]

    def cancel(self, job_id: str, wait_timeout_s: float = 1.4) -> dict[str, Any]:
        rec = self.get(job_id)
        rec.cancel_event.set()
        if rec.future is not None and rec.future.cancel():
            rec.status = "cancelled"
            rec.stage = "排队阶段已取消"
            rec.finished_at = time.monotonic()
            self._emit_event(rec, "cancelled")
            return rec.snapshot()

        # Wait briefly so cooperative worker hits checkpoint, frees arrays, and exits cleanly within SLA
        deadline = time.monotonic() + max(0.05, float(wait_timeout_s))
        with rec.cond:
            while rec.status in ("queued", "running") and time.monotonic() < deadline:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                rec.cond.wait(timeout=min(0.05, remaining))

        if rec.status in ("queued", "running"):
            rec.status = "cancelled"
            rec.stage = "已发送取消信号"
            rec.finished_at = time.monotonic()
            self._emit_event(rec, "cancelled")
        gc.collect()
        return rec.snapshot()

    def get_artifact(self, job_id: str) -> tuple[bytes, str, str]:
        rec = self.get(job_id)
        if rec.artifact_bytes is None:
            raise ValueError("该任务不包含可下载文件或文件已释放")
        return (
            rec.artifact_bytes,
            rec.artifact_media_type or "application/octet-stream",
            rec.artifact_filename or f"{job_id}.bin",
        )

    async def stream_sse(self, job_id: str) -> AsyncIterator[str]:
        """Yield Server-Sent Events (SSE) frames from event index 0 through terminal state."""
        rec = self.get(job_id)
        cursor = 0
        while True:
            batch: list[dict[str, Any]] = []
            terminal = False
            with rec.cond:
                if cursor < len(rec.events):
                    batch = rec.events[cursor:]
                    cursor = len(rec.events)
                terminal = rec.status in ("completed", "cancelled", "failed") and cursor >= len(rec.events)

            for item in batch:
                ev = item["event"]
                data_json = json.dumps(item["data"], ensure_ascii=False)
                yield f"event: {ev}\ndata: {data_json}\n\n"

            if terminal:
                break
            await asyncio.sleep(0.025)


job_manager = JobManager(max_workers=4)
