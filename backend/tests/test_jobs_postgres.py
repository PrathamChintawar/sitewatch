from __future__ import annotations

import os
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.engine.jobs import claim_jobs
from app.models import (
    Base,
    DomainRateLimit,
    EmailDailyQuota,
    Job,
    Monitor,
    Notification,
    User,
)
from app.workers import scheduler
from app.workers.domain_rate_limit import reserve_host_slot
from app.workers.scheduler import schedule_due_monitors
from app.workers.email_worker import _claim_user_notifications


@pytest.fixture
def postgres_session_factory() -> Iterator[sessionmaker[Session]]:
    database_url = os.environ.get("SITEWATCH_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set SITEWATCH_TEST_DATABASE_URL to a dedicated test database")

    url = make_url(database_url)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    admin_engine = create_engine(url)
    schema = f"sitewatch_queue_test_{uuid4().hex}"
    test_engine = None
    try:
        with admin_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))

        test_engine = create_engine(
            url,
            connect_args={"options": f"-csearch_path={schema}"},
            pool_size=4,
            max_overflow=0,
        )
        with test_engine.begin() as connection:
            Base.metadata.create_all(connection)

        yield sessionmaker(
            bind=test_engine,
            autoflush=False,
            expire_on_commit=False,
        )
    finally:
        if test_engine is not None:
            test_engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin_engine.dispose()


def _insert_monitor(
    session: Session,
    monitor_id: UUID,
    *,
    status: str = "active",
    next_check_at: datetime | None = None,
) -> None:
    user_id = uuid4()
    session.execute(
        text("INSERT INTO users (id, email) VALUES (:id, :email)"),
        {"id": user_id, "email": f"{user_id}@example.test"},
    )
    session.execute(
        text(
            "INSERT INTO monitors "
            "(id, user_id, url, frequency_seconds, use_js, status, next_check_at) "
            "VALUES (:id, :user_id, :url, :frequency, :use_js, :status, :next_check_at)"
        ),
        {
            "id": monitor_id,
            "user_id": user_id,
            "url": "https://example.test/",
            "frequency": 300,
            "use_js": False,
            "status": status,
            "next_check_at": next_check_at or datetime.now(timezone.utc),
        },
    )


def test_two_workers_claim_distinct_jobs_without_double_processing(
    postgres_session_factory: sessionmaker[Session],
) -> None:
    monitor_id = uuid4()
    run_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    with postgres_session_factory.begin() as session:
        _insert_monitor(session, monitor_id, next_check_at=run_at)
        jobs = [
            Job(monitor_id=monitor_id, queue="http", run_at=run_at),
            Job(monitor_id=monitor_id, queue="http", run_at=run_at),
        ]
        session.add_all(jobs)
    expected_ids = {job.id for job in jobs}
    barrier = threading.Barrier(2)

    def claim_one() -> list:
        with postgres_session_factory() as session:
            barrier.wait(timeout=10)
            with session.begin():
                claimed = claim_jobs(session, queue="http", limit=1)
                claimed_ids = [job.id for job in claimed]
                time.sleep(0.1)
            return claimed_ids

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: claim_one(), range(2)))

    processed_ids = [job_id for result in results for job_id in result]
    assert len(processed_ids) == 2
    assert len(set(processed_ids)) == 2
    assert set(processed_ids) == expected_ids


def test_postgres_worker_reclaims_expired_lock(
    postgres_session_factory: sessionmaker[Session],
) -> None:
    monitor_id = uuid4()
    now = datetime.now(timezone.utc)
    expired = Job(
        monitor_id=monitor_id,
        queue="browser",
        status="running",
        run_at=now - timedelta(minutes=10),
        attempts=1,
        locked_at=now - timedelta(minutes=6),
    )
    with postgres_session_factory.begin() as session:
        _insert_monitor(session, monitor_id)
        session.add(expired)

    with postgres_session_factory.begin() as session:
        claimed = claim_jobs(
            session,
            queue="browser",
            visibility_timeout_minutes=5,
            now=now,
        )
        assert len(claimed) == 1
        assert claimed[0].id == expired.id
        assert claimed[0].attempts == 2
        assert claimed[0].locked_at == now


def test_two_schedulers_enqueue_a_due_monitor_only_once(
    postgres_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monitor_id = uuid4()
    now = datetime.now(timezone.utc)
    with postgres_session_factory.begin() as session:
        _insert_monitor(
            session,
            monitor_id,
            next_check_at=now - timedelta(seconds=1),
        )
    first_scheduler_locked = threading.Event()
    second_scheduler_finished = threading.Event()
    original_enqueue = scheduler.enqueue_job

    def signal_lock_then_enqueue(
        session: Session,
        monitor: Monitor,
        *,
        run_at: datetime,
    ) -> Job:
        first_scheduler_locked.set()
        if not second_scheduler_finished.wait(timeout=10):
            raise TimeoutError("second scheduler did not finish while the row was locked")
        return original_enqueue(session, monitor, run_at=run_at)

    monkeypatch.setattr(scheduler, "enqueue_job", signal_lock_then_enqueue)

    def first_scheduler() -> int:
        with postgres_session_factory() as session:
            with session.begin():
                return schedule_due_monitors(session, now=now, limit=1)

    def second_scheduler() -> int:
        if not first_scheduler_locked.wait(timeout=10):
            raise TimeoutError("first scheduler did not lock a due monitor")
        with postgres_session_factory() as session:
            with session.begin():
                count = schedule_due_monitors(session, now=now, limit=1)
        second_scheduler_finished.set()
        return count

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(first_scheduler)
        second = executor.submit(second_scheduler)
        scheduled_counts = [first.result(timeout=15), second.result(timeout=15)]

    assert sorted(scheduled_counts) == [0, 1]
    with postgres_session_factory() as session:
        jobs = list(
            session.scalars(select(Job).where(Job.monitor_id == monitor_id))
        )
        monitor = session.get(Monitor, monitor_id)
        assert len(jobs) == 1
        assert monitor is not None
        assert monitor.next_check_at > now


def test_postgres_host_rate_limit_is_shared_between_workers(
    postgres_session_factory: sessionmaker[Session],
) -> None:
    now = datetime.now(timezone.utc)

    def reserve() -> float:
        return reserve_host_slot(
            "Example.Test.",
            min_delay_seconds=1,
            now=now,
            session_factory=postgres_session_factory,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        waits = list(executor.map(lambda _: reserve(), range(2)))

    assert sorted(waits) == [0, 1]
    with postgres_session_factory() as session:
        row = session.get(DomainRateLimit, "example.test")
        assert row is not None
        assert row.next_allowed_at.astimezone(timezone.utc) == now + timedelta(
            seconds=2
        )


def test_concurrent_email_workers_respect_user_daily_cap(
    postgres_session_factory: sessionmaker[Session],
) -> None:
    now = datetime.now(timezone.utc)
    window_start = now.replace(minute=0, second=0, microsecond=0)
    created_at = window_start - timedelta(minutes=1)
    user_id = uuid4()
    monitor_id = uuid4()
    notifications = [
        Notification(
            monitor_id=monitor_id,
            channel="email",
            status="pending",
            payload={"type": "monitor_status_changed", "new_status": "blocked"},
            created_at=created_at,
            next_attempt_at=created_at,
        )
        for _ in range(2)
    ]
    with postgres_session_factory.begin() as session:
        session.add(
            User(
                id=user_id,
                email=f"{user_id}@example.test",
                email_digest_cadence="hourly",
                created_at=now,
            )
        )
        session.flush()
        session.add(
            Monitor(
                id=monitor_id,
                user_id=user_id,
                url="https://example.test/",
                frequency_seconds=300,
                use_js=False,
                status="active",
                next_check_at=now,
            )
        )
        session.flush()
        session.add_all(notifications)
        session.add(
            EmailDailyQuota(
                user_id=user_id,
                utc_date=now.date(),
                attempts=4,
            )
        )

    barrier = threading.Barrier(2)

    def claim_digest() -> list[UUID]:
        barrier.wait(timeout=10)
        return _claim_user_notifications(
            postgres_session_factory,
            user_id,
            now=now,
            max_attempts=5,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: claim_digest(), range(2)))

    claimed_ids = [notification_id for result in results for notification_id in result]
    assert len(claimed_ids) == 2
    assert len(set(claimed_ids)) == 2
    assert sorted(len(result) for result in results) == [0, 2]
    with postgres_session_factory() as session:
        quota = session.get(EmailDailyQuota, (user_id, now.date()))
        persisted = session.scalars(
            select(Notification).where(Notification.monitor_id == monitor_id)
        ).all()
        assert quota is not None
        assert quota.attempts == 5
        assert len(persisted) == 2
        assert all(notification.status == "sending" for notification in persisted)
