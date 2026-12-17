"""Queue-based AI resource manager with batching, cancellation, and memory monitoring."""
from __future__ import annotations

import os
import queue
import threading
import uuid
import psutil

from flask import Flask

_AI_JOBS: dict[str, dict] = {}
_JOB_LOCK = threading.Lock()


def get_system_memory_status() -> dict:
    vm = psutil.virtual_memory()
    proc = psutil.Process(os.getpid())
    return {
        "system_memory_percent": vm.percent,
        "system_available_mb": round(vm.available / (1024 * 1024), 1),
        "process_rss_mb": round(proc.memory_info().rss / (1024 * 1024), 1),
    }


def get_ai_job_status(job_id: str) -> dict | None:
    with _JOB_LOCK:
        st = _AI_JOBS.get(job_id)
        return dict(st) if st else None


def cancel_ai_job(job_id: str) -> bool:
    with _JOB_LOCK:
        if job_id in _AI_JOBS:
            _AI_JOBS[job_id]["cancel_requested"] = True
            return True
    return False


def submit_ai_batch_job(app: Flask, file_ids: list[int], task_fn, batch_size: int = 5) -> str:
    """Process file IDs in bounded batches via a queue with cancellation and memory checks."""
    job_id = str(uuid.uuid4())
    work_q: queue.Queue[int] = queue.Queue()
    for fid in file_ids:
        work_q.put(fid)

    with _JOB_LOCK:
        _AI_JOBS[job_id] = {
            "job_id": job_id,
            "status": "running",
            "total": len(file_ids),
            "processed": 0,
            "errors": 0,
            "cancel_requested": False,
        }

    def _worker():
        with app.app_context():
            while not work_q.empty():
                with _JOB_LOCK:
                    if _AI_JOBS[job_id]["cancel_requested"]:
                        _AI_JOBS[job_id]["status"] = "cancelled"
                        return
                mem = get_system_memory_status()
                if mem["system_memory_percent"] > 92.0:
                    with _JOB_LOCK:
                        _AI_JOBS[job_id]["status"] = "paused_high_memory"
                    return
                batch: list[int] = []
                for _ in range(batch_size):
                    if not work_q.empty():
                        batch.append(work_q.get_nowait())
                for fid in batch:
                    try:
                        task_fn(fid)
                    except Exception:
                        with _JOB_LOCK:
                            _AI_JOBS[job_id]["errors"] += 1
                    finally:
                        with _JOB_LOCK:
                            _AI_JOBS[job_id]["processed"] += 1
            with _JOB_LOCK:
                if _AI_JOBS[job_id]["status"] == "running":
                    _AI_JOBS[job_id]["status"] = "completed"

    t = threading.Thread(target=_worker, daemon=True, name=f"sei-ai-{job_id[:8]}")
    t.start()
    return job_id
