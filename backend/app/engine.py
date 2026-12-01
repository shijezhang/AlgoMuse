"""Bounded background jobs and deterministic experiment replays."""

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import StrEnum
from threading import Event, Lock
from time import monotonic, perf_counter
from uuid import uuid4

from .core import SCHEMA_VERSION, Exhibit, InputError, RunCancelled, RunLimit, Trace

logger = logging.getLogger(__name__)


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


_TERMINAL = {JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED}


def execute(exhibit: Exhibit, params: dict, seed: int, run_id: str = "", cancel: Event | None = None) -> dict:
    return _execute_config(exhibit, exhibit.config(params), seed, run_id, cancel)


def _execute_config(
    exhibit: Exhibit, config: dict, seed: int, run_id: str, cancel: Event | None,
) -> dict:
    trace = Trace(seed, cancel)
    trace.check()
    start = perf_counter()
    result = exhibit.run(config, trace)
    trace.check()
    result = trace.snapshot_result(result)
    return {
        "schema_version": SCHEMA_VERSION, "algorithm_id": exhibit.id, "run_id": run_id,
        "seed": seed, "params": config, "events": trace.events, "result": result,
        "elapsed_ms": round((perf_counter() - start) * 1000, 3),
    }


@dataclass
class Job:
    id: str
    algorithm_id: str
    cancel: Event = field(default_factory=Event)
    status: JobStatus = JobStatus.QUEUED
    result: dict | None = None
    error: dict | None = None
    finished_at: float = 0

    def public(self) -> dict:
        return {"run_id": self.id, "algorithm_id": self.algorithm_id, "status": self.status,
                "result": self.result, "error": self.error}


class JobStore:
    def __init__(self):
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="museum")
        self._jobs: dict[str, Job] = {}
        self._lock = Lock()
        self._closed = False

    def submit(self, exhibit: Exhibit, configs: list[dict], seed: int) -> dict:
        validated = [exhibit.config(params) for params in configs]
        with self._lock:
            if self._closed:
                raise RunLimit("实验服务正在停止。")
            for key, job in list(self._jobs.items()):
                if job.finished_at and monotonic() - job.finished_at > 1_800:
                    del self._jobs[key]
            if sum(job.status not in _TERMINAL for job in self._jobs.values()) >= 6:
                raise RunLimit("实验队列已满，请等待已有实验结束。")
            while len(self._jobs) >= 12:
                finished = next(key for key, job in self._jobs.items() if job.status in _TERMINAL)
                del self._jobs[finished]
            job = Job(uuid4().hex, exhibit.id)
            self._jobs[job.id] = job
            self._pool.submit(self._run, job, exhibit, validated, seed)
            return job.public()

    def _run(self, job: Job, exhibit: Exhibit, configs: list[dict], seed: int) -> None:
        with self._lock:
            if job.cancel.is_set():
                job.status, job.finished_at = JobStatus.CANCELLED, monotonic()
                return
            job.status = JobStatus.RUNNING
        try:
            runs = [_execute_config(exhibit, config, seed, job.id, job.cancel) for config in configs]
            result = runs[0] if len(runs) == 1 else {"runs": runs}
            status, error = JobStatus.COMPLETED, None
        except RunCancelled:
            status, result, error = JobStatus.CANCELLED, None, None
        except (InputError, RunLimit) as exc:
            status, result, error = JobStatus.FAILED, None, {"code": exc.code, "message": str(exc)}
        except Exception:
            logger.exception("Experiment %s failed for exhibit %s", job.id, exhibit.id)
            status, result, error = JobStatus.FAILED, None, {"code": "internal_error", "message": "实验计算遇到错误。"}
        with self._lock:
            if job.cancel.is_set():
                status, result, error = JobStatus.CANCELLED, None, None
            job.status, job.result, job.error = status, result, error
            job.finished_at = monotonic()

    def get(self, run_id: str, *, cancel: bool = False) -> dict | None:
        with self._lock:
            job = self._jobs.get(run_id)
            if not job:
                return None
            if cancel and job.status not in _TERMINAL:
                job.cancel.set()
            return job.public()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            for job in self._jobs.values():
                if job.status not in _TERMINAL:
                    job.cancel.set()
        self._pool.shutdown(wait=True)
