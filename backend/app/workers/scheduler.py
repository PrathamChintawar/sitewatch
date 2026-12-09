from __future__ import annotations

import argparse
import time
from datetime import datetime, timezone
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import SessionLocal
from app.engine.scheduling import scheduled_next_check_at
from app.engine.jobs import enqueue_job
from app.models import Job, Monitor

IDLE_POLL_SECONDS = 1.0
SCHEDULER_BATCH_SIZE = 100


def schedule_due_monitors(
    session: Session,
    *,
    now: datetime | None = None,
    limit: int = SCHEDULER_BATCH_SIZE,
) -> int:
    if limit < 1:
        raise ValueError("limit must be at least 1")
    if not session.in_transaction():
        raise RuntimeError("schedule_due_monitors must be called inside a transaction")

    current_time = now or datetime.now(timezone.utc)
    if current_time.utcoffset() is None:
        raise ValueError("now must be timezone-aware")

    monitors = list(
        session.scalars(
            select(Monitor)
            .where(
                Monitor.status == "active",
                Monitor.next_check_at <= current_time,
                ~select(Job.id)
                .where(
                    Job.monitor_id == Monitor.id,
                    Job.status.in_(("queued", "running")),
                )
                .exists(),
            )
            .order_by(Monitor.next_check_at, Monitor.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    for monitor in monitors:
        enqueue_job(session, monitor, run_at=current_time)
        monitor.next_check_at = scheduled_next_check_at(
            monitor.frequency_seconds,
            now=current_time,
        )

    session.flush()
    return len(monitors)


def schedule_once(
    *,
    now: datetime | None = None,
    batch_size: int = SCHEDULER_BATCH_SIZE,
    session_factory: sessionmaker[Session] = SessionLocal,
) -> int:
    with session_factory.begin() as session:
        return schedule_due_monitors(session, now=now, limit=batch_size)


def run_scheduler(
    *,
    poll_interval_seconds: float = IDLE_POLL_SECONDS,
    batch_size: int = SCHEDULER_BATCH_SIZE,
    session_factory: sessionmaker[Session] = SessionLocal,
) -> None:
    if poll_interval_seconds <= 0:
        raise ValueError("poll interval must be greater than zero")

    while True:
        scheduled = schedule_once(
            batch_size=batch_size,
            session_factory=session_factory,
        )
        if scheduled == 0:
            time.sleep(poll_interval_seconds)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)
    if args.once:
        schedule_once()
        return 0

    run_scheduler()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
