from __future__ import annotations

import argparse
import re
from typing import Sequence
from uuid import UUID

from app.core.database import SessionLocal
from app.engine.jobs import (
    JobQueue,
    claim_jobs,
    complete_job,
    fail_job,
    requeue_job,
)
from app.models import Monitor

_URL_IN_ERROR = re.compile(r"https?://\S+", re.IGNORECASE)


def _safe_error(exc: Exception) -> str:
    message = _URL_IN_ERROR.sub("[URL]", str(exc)).strip() or "Job failed"
    return f"{type(exc).__name__}: {message}"[:1000]


def run_worker_once(queue: JobQueue) -> UUID | None:
    with SessionLocal() as session:
        with session.begin():
            jobs = claim_jobs(session, queue=queue, limit=1)
            if not jobs:
                return None
            job = jobs[0]
            job_id = job.id
            monitor_id = job.monitor_id
            locked_at = job.locked_at
            if locked_at is None:
                raise RuntimeError("Claimed job is missing its lock timestamp")

    try:
        with SessionLocal() as session:
            monitor = session.get(Monitor, monitor_id)
            if monitor is None:
                raise RuntimeError("Job monitor no longer exists")
            expected_queue = "browser" if monitor.use_js else "http"
            if expected_queue != queue:
                with SessionLocal.begin() as update_session:
                    requeue_job(
                        update_session,
                        job_id,
                        locked_at=locked_at,
                        queue=expected_queue,
                    )
                return job_id

            from app.engine.pipeline import run_check

            check = run_check(monitor)
            check_status = check.status
            check_error = check.error
    except Exception as exc:
        with SessionLocal.begin() as update_session:
            fail_job(
                update_session,
                job_id,
                locked_at=locked_at,
                error=_safe_error(exc),
            )
        return job_id

    with SessionLocal.begin() as update_session:
        if check_status == "failed":
            fail_job(
                update_session,
                job_id,
                locked_at=locked_at,
                error=check_error or "Monitor check failed",
            )
        else:
            complete_job(
                update_session,
                job_id,
                locked_at=locked_at,
            )
    return job_id


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", choices=("http", "browser"), required=True)
    parser.add_argument("--once", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _argument_parser().parse_args(argv)
    worker_args = ["--once"] if args.once else []
    if args.queue == "http":
        from app.workers.http_worker import main as http_worker_main

        return http_worker_main(worker_args)

    from app.workers.browser_worker import main as browser_worker_main

    return browser_worker_main(worker_args)


if __name__ == "__main__":
    raise SystemExit(main())
