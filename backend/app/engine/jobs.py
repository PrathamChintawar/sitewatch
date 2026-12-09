from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from app.models import Job, Monitor

JobQueue = Literal["http", "browser"]
VISIBILITY_TIMEOUT_MINUTES = 5


class JobLeaseLostError(RuntimeError):
    pass


def enqueue_job(
    session: Session,
    monitor: Monitor,
    *,
    run_at: datetime | None = None,
) -> Job:
    job = Job(
        monitor_id=monitor.id,
        queue="browser" if monitor.use_js else "http",
        status="queued",
        run_at=run_at or datetime.now(timezone.utc),
        attempts=0,
    )
    session.add(job)
    session.flush()
    return job


def claim_jobs(
    session: Session,
    *,
    queue: JobQueue,
    limit: int = 1,
    visibility_timeout_minutes: int = VISIBILITY_TIMEOUT_MINUTES,
    now: datetime | None = None,
) -> list[Job]:
    if queue not in {"http", "browser"}:
        raise ValueError("queue must be 'http' or 'browser'")
    if limit < 1:
        raise ValueError("limit must be at least 1")
    if visibility_timeout_minutes < 1:
        raise ValueError("visibility timeout must be at least 1 minute")
    if not session.in_transaction():
        raise RuntimeError("claim_jobs must be called inside a transaction")

    current_time = now or datetime.now(timezone.utc)
    expired_before = current_time - timedelta(minutes=visibility_timeout_minutes)
    statement = (
        select(Job)
        .where(
            Job.queue == queue,
            or_(
                and_(
                    Job.status == "queued",
                    Job.run_at <= current_time,
                ),
                and_(
                    Job.status == "running",
                    Job.locked_at.is_not(None),
                    Job.locked_at <= expired_before,
                ),
            ),
        )
        .order_by(Job.run_at.asc(), Job.id.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    jobs = list(session.scalars(statement))
    for job in jobs:
        job.status = "running"
        job.locked_at = current_time
        job.attempts += 1
        job.error = None
    session.flush()
    return jobs


def _update_claimed_job(
    session: Session,
    job_id: UUID,
    locked_at: datetime,
    values: dict[str, object],
) -> None:
    result = session.execute(
        update(Job)
        .where(
            Job.id == job_id,
            Job.status == "running",
            Job.locked_at == locked_at,
        )
        .values(**values)
    )
    if result.rowcount != 1:
        raise JobLeaseLostError("Job lease expired or was claimed by another worker")


def complete_job(
    session: Session,
    job_id: UUID,
    *,
    locked_at: datetime,
) -> None:
    _update_claimed_job(
        session,
        job_id,
        locked_at,
        {"status": "succeeded", "locked_at": None, "error": None},
    )


def fail_job(
    session: Session,
    job_id: UUID,
    *,
    locked_at: datetime,
    error: str,
) -> None:
    if not error.strip():
        raise ValueError("error cannot be empty")
    _update_claimed_job(
        session,
        job_id,
        locked_at,
        {"status": "failed", "locked_at": None, "error": error},
    )


def requeue_job(
    session: Session,
    job_id: UUID,
    *,
    locked_at: datetime,
    queue: JobQueue,
    run_at: datetime | None = None,
    error: str | None = None,
) -> None:
    _update_claimed_job(
        session,
        job_id,
        locked_at,
        {
            "status": "queued",
            "queue": queue,
            "run_at": run_at or datetime.now(timezone.utc),
            "locked_at": None,
            "error": error,
        },
    )
