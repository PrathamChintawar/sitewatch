from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import CheckConstraint, MetaData, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import JSON

from app.core.config import settings
from app.models import Base, Check, Job, Monitor, Notification, User
from app.workers import supervisor
from app.workers.supervisor import _JobLease, _failure_kind, _finalize_task
from app.workers.supervisor import _claim_jobs


@compiles(JSONB, "sqlite")
def _compile_jsonb_for_sqlite(type_, compiler, **kwargs) -> str:
    return "JSON"


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for source_table in Base.metadata.sorted_tables:
        table = source_table.to_metadata(metadata)
        for column in table.columns:
            column.server_default = None
            if isinstance(column.type, JSONB):
                column.type = JSON()
        for constraint in tuple(table.constraints):
            if (
                isinstance(constraint, CheckConstraint)
                and "jsonb_typeof" in str(constraint.sqltext)
            ):
                table.constraints.remove(constraint)
    metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


def _create_running_job(
    session_factory: sessionmaker[Session],
    *,
    attempts: int = 1,
) -> tuple[Monitor, Job, _JobLease]:
    now = datetime.now(timezone.utc)
    user = User(id=uuid4(), email=f"{uuid4()}@example.test", created_at=now)
    monitor = Monitor(
        id=uuid4(),
        user=user,
        url="https://example.test/",
        frequency_seconds=300,
        use_js=False,
        status="active",
        next_check_at=now,
    )
    job = Job(
        id=uuid4(),
        monitor=monitor,
        queue="http",
        status="running",
        run_at=now,
        attempts=attempts,
        locked_at=now,
    )
    with session_factory.begin() as session:
        session.add(job)
    lease = _JobLease(
        job_id=job.id,
        monitor_id=monitor.id,
        locked_at=now,
        attempts=attempts,
        started_at=now,
    )
    return monitor, job, lease


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        ("HTTP response returned status 403", "blocked"),
        ("HTTP response returned status 429", "blocked"),
        ("CAPTCHA challenge detected", "blocked"),
        ("HTTP response returned status 404", "permanent"),
        ("HTTP response returned status 503", "retryable"),
        ("TimeoutError: page load timed out", "retryable"),
    ],
)
def test_failure_classification(error: str, kind: str) -> None:
    assert _failure_kind(error) == kind


def test_retry_delay_is_exponential_and_capped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "job_retry_base_seconds", 5)
    monkeypatch.setattr(settings, "job_retry_max_seconds", 30)

    assert [supervisor.retry_delay_seconds(attempt) for attempt in range(1, 6)] == [
        5,
        10,
        20,
        30,
        30,
    ]


def test_blocked_transition_creates_one_monitor_notification(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monitor, job, lease = _create_running_job(session_factory)
    with session_factory.begin() as session:
        session.add(
            Check(
                monitor_id=monitor.id,
                job_id=job.id,
                started_at=lease.started_at,
                status="failed",
                error="HTTP response returned status 403",
            )
        )
    monkeypatch.setattr(supervisor, "SessionLocal", session_factory)

    outcome = {
        "status": "failed",
        "error": "HTTP response returned status 403",
        "check_recorded": True,
    }
    _finalize_task(lease, outcome=outcome)
    _finalize_task(lease, outcome=outcome)

    with session_factory() as session:
        persisted_monitor = session.get(Monitor, monitor.id)
        persisted_job = session.get(Job, job.id)
        notifications = list(
            session.scalars(
                select(Notification).where(Notification.monitor_id == monitor.id)
            )
        )
        assert persisted_monitor is not None
        assert persisted_monitor.status == "blocked"
        assert persisted_job is not None
        assert persisted_job.status == "failed"
        assert {notification.channel for notification in notifications} == {
            "in_app",
            "email",
        }
        assert all(notification.change_event_id is None for notification in notifications)
        assert all(
            notification.payload["new_status"] == "blocked"
            for notification in notifications
        )


def test_transient_failure_requeues_and_exhaustion_breaks_monitor(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(supervisor, "SessionLocal", session_factory)
    monkeypatch.setattr(settings, "job_max_attempts", 2)

    monitor, job, first_lease = _create_running_job(session_factory, attempts=1)
    with session_factory.begin() as session:
        session.add(
            Check(
                monitor_id=monitor.id,
                job_id=job.id,
                started_at=first_lease.started_at,
                status="failed",
                error="HTTP response returned status 503",
            )
        )

    _finalize_task(
        first_lease,
        outcome={
            "status": "failed",
            "error": "HTTP response returned status 503",
            "check_recorded": True,
        },
    )
    with session_factory() as session:
        retried_job = session.get(Job, job.id)
        assert retried_job is not None
        assert retried_job.status == "queued"
        assert retried_job.run_at.replace(tzinfo=timezone.utc) > first_lease.locked_at
        retried_job.status = "running"
        retried_job.locked_at = datetime.now(timezone.utc)
        retried_job.attempts = 2
        second_lease = _JobLease(
            job_id=job.id,
            monitor_id=monitor.id,
            locked_at=retried_job.locked_at,
            attempts=2,
            started_at=datetime.now(timezone.utc),
        )
        session.commit()

    with session_factory.begin() as session:
        session.add(
            Check(
                monitor_id=monitor.id,
                job_id=job.id,
                started_at=second_lease.started_at,
                status="failed",
                error="HTTP response returned status 503",
            )
        )
    _finalize_task(
        second_lease,
        outcome={
            "status": "failed",
            "error": "HTTP response returned status 503",
            "check_recorded": True,
        },
    )

    with session_factory() as session:
        persisted_monitor = session.get(Monitor, monitor.id)
        persisted_job = session.get(Job, job.id)
        notifications = list(
            session.scalars(
                select(Notification).where(Notification.monitor_id == monitor.id)
            )
        )
        assert persisted_monitor is not None
        assert persisted_monitor.status == "broken"
        assert persisted_job is not None
        assert persisted_job.status == "failed"
        assert {notification.channel for notification in notifications} == {
            "in_app",
            "email",
        }


def test_blocked_jobs_are_suppressed_but_paused_jobs_drain(
    session_factory: sessionmaker[Session],
) -> None:
    now = datetime.now(timezone.utc)
    user = User(id=uuid4(), email=f"{uuid4()}@example.test", created_at=now)
    monitors = [
        Monitor(
            id=uuid4(),
            user=user,
            url=f"https://example.test/{status}",
            frequency_seconds=300,
            use_js=use_js,
            status=status,
            next_check_at=now,
        )
        for status, use_js in (
            ("blocked", False),
            ("paused", False),
            ("active", True),
        )
    ]
    jobs = [
        Job(
            id=uuid4(),
            monitor=monitor,
            queue="http",
            status="queued",
            run_at=now,
            attempts=0,
        )
        for monitor in monitors
    ]
    with session_factory.begin() as session:
        session.add_all(jobs)

    leases = _claim_jobs("http", limit=3, session_factory=session_factory)

    with session_factory() as session:
        persisted = [session.get(Job, job.id) for job in jobs]
        assert len(leases) == 1
        assert leases[0].monitor_id == monitors[1].id
        assert persisted[0] is not None and persisted[0].status == "failed"
        assert persisted[1] is not None and persisted[1].status == "running"
        assert persisted[2] is not None
        assert persisted[2].status == "queued"
        assert persisted[2].queue == "browser"
