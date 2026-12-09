from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import MetaData, create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Job, Monitor, User
from app.workers.scheduler import schedule_due_monitors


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


def _new_monitor(
    session: Session,
    *,
    now: datetime,
    frequency_seconds: int = 300,
    use_js: bool = False,
    status: str = "active",
    next_check_at: datetime | None = None,
) -> Monitor:
    user = User(id=uuid4(), email=f"{uuid4()}@example.test", created_at=now)
    monitor = Monitor(
        id=uuid4(),
        user=user,
        url="https://example.test/",
        frequency_seconds=frequency_seconds,
        use_js=use_js,
        status=status,
        next_check_at=next_check_at or now,
    )
    session.add(monitor)
    session.flush()
    return monitor


def test_schedules_due_active_monitors_with_queue_and_bounded_jitter(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(
        "app.engine.scheduling.random.uniform",
        lambda lower, upper: upper,
    )
    with session_factory() as session:
        http_monitor = _new_monitor(
            session,
            now=now,
            next_check_at=now - timedelta(seconds=1),
        )
        browser_monitor = _new_monitor(
            session,
            now=now,
            frequency_seconds=600,
            use_js=True,
            next_check_at=now - timedelta(seconds=2),
        )
        paused_monitor = _new_monitor(
            session,
            now=now,
            status="paused",
            next_check_at=now - timedelta(seconds=3),
        )
        future_monitor = _new_monitor(
            session,
            now=now,
            next_check_at=now + timedelta(seconds=30),
        )
        session.commit()

        with session.begin():
            scheduled_count = schedule_due_monitors(session, now=now, limit=2)

        jobs = list(session.scalars(select(Job)))
        jobs_by_monitor = {job.monitor_id: job for job in jobs}
        assert scheduled_count == 2
        assert set(jobs_by_monitor) == {http_monitor.id, browser_monitor.id}
        assert jobs_by_monitor[http_monitor.id].queue == "http"
        assert jobs_by_monitor[browser_monitor.id].queue == "browser"
        assert all(
            job.status == "queued"
            and job.run_at.replace(tzinfo=timezone.utc) == now
            for job in jobs
        )
        assert http_monitor.next_check_at == now + timedelta(seconds=330)
        assert browser_monitor.next_check_at == now + timedelta(seconds=660)
        assert paused_monitor.next_check_at == now - timedelta(seconds=3)
        assert future_monitor.next_check_at == now + timedelta(seconds=30)


def test_schedule_due_monitors_requires_transaction_and_positive_limit(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        with pytest.raises(RuntimeError, match="inside a transaction"):
            schedule_due_monitors(session)
        with session.begin():
            with pytest.raises(ValueError, match="at least 1"):
                schedule_due_monitors(session, limit=0)
