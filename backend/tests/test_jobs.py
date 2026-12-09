from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import MetaData, create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.engine.jobs import (
    JobLeaseLostError,
    claim_jobs,
    complete_job,
    enqueue_job,
    fail_job,
)
from app.models import Job, Monitor, User


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (User, Monitor, Job):
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            column.server_default = None
    metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


def _new_monitor(session: Session, *, use_js: bool = False) -> Monitor:
    user = User(
        id=uuid4(),
        email=f"{uuid4()}@example.test",
        created_at=datetime.now(timezone.utc),
    )
    monitor = Monitor(
        id=uuid4(),
        user=user,
        url="https://example.test/",
        css_selector=None,
        frequency_seconds=300,
        use_js=use_js,
        status="active",
        next_check_at=datetime.now(timezone.utc),
    )
    session.add(monitor)
    session.commit()
    return monitor


def test_enqueue_uses_the_rendering_queue_and_starts_queued(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        http_monitor = _new_monitor(session)
        browser_monitor = _new_monitor(session, use_js=True)
        http_job = enqueue_job(session, http_monitor)
        browser_job = enqueue_job(session, browser_monitor)
        session.commit()

        assert (http_job.queue, http_job.status, http_job.attempts) == (
            "http",
            "queued",
            0,
        )
        assert (browser_job.queue, browser_job.status, browser_job.attempts) == (
            "browser",
            "queued",
            0,
        )


def test_claims_due_and_expired_jobs_but_not_future_jobs(
    session_factory: sessionmaker[Session],
) -> None:
    now = datetime.now(timezone.utc)
    with session_factory() as session:
        monitor = _new_monitor(session)
        due = Job(
            monitor_id=monitor.id,
            queue="http",
            run_at=now - timedelta(minutes=1),
        )
        future = Job(
            monitor_id=monitor.id,
            queue="http",
            run_at=now + timedelta(minutes=1),
        )
        expired = Job(
            monitor_id=monitor.id,
            queue="http",
            status="running",
            run_at=now - timedelta(minutes=10),
            attempts=1,
            locked_at=now - timedelta(minutes=6),
            error="previous attempt failed",
        )
        session.add_all([due, future, expired])
        session.commit()

        with session.begin():
            claimed = claim_jobs(
                session,
                queue="http",
                limit=3,
                visibility_timeout_minutes=5,
                now=now,
            )

        assert {job.id for job in claimed} == {due.id, expired.id}
        assert all(job.status == "running" for job in claimed)
        assert {job.attempts for job in claimed} == {1, 2}
        assert all(job.locked_at == now for job in claimed)
        assert all(job.error is None for job in claimed)
        assert session.get(Job, future.id).status == "queued"


def test_claim_requires_transaction_and_positive_visibility_timeout(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        with pytest.raises(RuntimeError, match="inside a transaction"):
            claim_jobs(session, queue="http")
        with session.begin():
            with pytest.raises(ValueError, match="at least 1 minute"):
                claim_jobs(
                    session,
                    queue="http",
                    visibility_timeout_minutes=0,
                )


def test_completion_failure_and_stale_lease_guard(
    session_factory: sessionmaker[Session],
) -> None:
    now = datetime.now(timezone.utc)
    with session_factory() as session:
        monitor = _new_monitor(session)
        completed = Job(
            monitor_id=monitor.id,
            queue="http",
            status="running",
            run_at=now,
            attempts=1,
            locked_at=now,
        )
        failed = Job(
            monitor_id=monitor.id,
            queue="http",
            status="running",
            run_at=now,
            attempts=1,
            locked_at=now,
        )
        session.add_all([completed, failed])
        session.commit()

        with session.begin():
            complete_job(session, completed.id, locked_at=now)
            fail_job(
                session,
                failed.id,
                locked_at=now,
                error="fetch failed",
            )

        session.refresh(completed)
        session.refresh(failed)
        assert completed.status == "succeeded"
        assert completed.locked_at is None
        assert failed.status == "failed"
        assert failed.error == "fetch failed"

        session.rollback()
        with session.begin():
            reclaimed = claim_jobs(
                session,
                queue="http",
                now=now + timedelta(minutes=6),
                visibility_timeout_minutes=5,
            )
        assert reclaimed == []
        with pytest.raises(JobLeaseLostError):
            with session.begin():
                complete_job(session, failed.id, locked_at=now)
