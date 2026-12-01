"""Bounded background jobs and deterministic experiment replays."""

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from threading import Event, Lock
from time import monotonic, perf_counter
from uuid import uuid4

from .core import SCHEMA_VERSION, Exhibit, InputError, RunCancelled, RunLimit, Trace

TERMINAL = {"completed", "failed", "cancelled"}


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
    status: str = "queued"
    result: dict | None = None
    error: dict | None = None
    finished_at: float = 0

    def public(self) -> dict:
        return {"run_id": self.id, "algorithm_id": self.algorithm_id, "status": self.status,
                "result": self.result, "error": self.error}


class JobStore:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="museum")
        self.jobs: dict[str, Job] = {}
        self.lock = Lock()

    def submit(self, exhibit: Exhibit, configs: list[dict], seed: int) -> dict:
        validated = [exhibit.config(params) for params in configs]
        with self.lock:
            for key, job in list(self.jobs.items()):
                if job.finished_at and monotonic() - job.finished_at > 1_800:
                    del self.jobs[key]
            if sum(job.status not in TERMINAL for job in self.jobs.values()) >= 6:
                raise RunLimit("实验队列已满，请等待已有实验结束。")
            while len(self.jobs) >= 12:
                finished = next(key for key, job in self.jobs.items() if job.status in TERMINAL)
                del self.jobs[finished]
            job = Job(uuid4().hex, exhibit.id)
            self.jobs[job.id] = job
            self.pool.submit(self._run, job, exhibit, validated, seed)
            return job.public()

    def _run(self, job: Job, exhibit: Exhibit, configs: list[dict], seed: int) -> None:
        with self.lock:
            if job.cancel.is_set():
                job.status, job.finished_at = "cancelled", monotonic()
                return
            job.status = "running"
        try:
            runs = [_execute_config(exhibit, config, seed, job.id, job.cancel) for config in configs]
            result = runs[0] if len(runs) == 1 else {"runs": runs}
            status, error = "completed", None
        except RunCancelled:
            status, result, error = "cancelled", None, None
        except (InputError, RunLimit) as exc:
            code = "invalid_input" if isinstance(exc, InputError) else "run_limit"
            status, result, error = "failed", None, {"code": code, "message": str(exc)}
        except Exception:
            logging.getLogger(__name__).exception("Experiment failed: %s", exhibit.id)
            status, result, error = "failed", None, {"code": "internal_error", "message": "实验计算遇到错误。"}
        with self.lock:
            if job.cancel.is_set():
                status, result, error = "cancelled", None, None
            job.status, job.result, job.error = status, result, error
            job.finished_at = monotonic()

    def get(self, run_id: str, *, cancel: bool = False) -> dict | None:
        with self.lock:
            job = self.jobs.get(run_id)
            if not job:
                return None
            if cancel and job.status not in TERMINAL:
                job.cancel.set()
            return job.public()
