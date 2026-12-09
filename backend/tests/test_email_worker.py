from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import CheckConstraint, MetaData, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import JSON

from app.core.config import Settings
from app.models import (
    Base,
    ChangeEvent,
    Check,
    EmailDailyQuota,
    Monitor,
    Notification,
    User,
)
from app.workers.email_worker import (
    process_due_digests,
    require_email_settings,
    retry_delay_seconds,
)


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


def _add_notification(
    session_factory: sessionmaker[Session],
    *,
    created_at: datetime,
    cadence: str = "hourly",
    notification_type: str = "monitor_status_changed",
    change: bool = False,
    user_id: UUID | None = None,
    monitor_id: UUID | None = None,
) -> tuple[UUID, UUID, UUID]:
    user_id = user_id or uuid4()
    monitor_id = monitor_id or uuid4()
    notification_id = uuid4()
    with session_factory.begin() as session:
        user = session.get(User, user_id)
        if user is None:
            user = User(
                id=user_id,
                email=f"{user_id}@example.test",
                email_digest_cadence=cadence,
                created_at=created_at,
            )
            session.add(user)
        monitor = session.get(Monitor, monitor_id)
        if monitor is None:
            monitor = Monitor(
                id=monitor_id,
                user_id=user_id,
                url="https://example.test/item?title=<sale>",
                frequency_seconds=3600,
                use_js=False,
                status="active",
                next_check_at=created_at,
            )
            session.add(monitor)
        event_id = None
        if change:
            check = Check(
                monitor_id=monitor_id,
                started_at=created_at,
                status="succeeded",
            )
            session.add(check)
            session.flush()
            event = ChangeEvent(
                id=uuid4(),
                monitor_id=monitor_id,
                check_id=check.id,
                report={
                    "summary": "Added: 1 paragraph.",
                    "minor_changes": [
                        {
                            "operation": "added",
                            "kind": "paragraph",
                            "before": None,
                            "after": "New <announcement>",
                        }
                    ],
                },
                typed_changes=[
                    {
                        "type": "price",
                        "before": "12.00",
                        "after": "10.00",
                        "currency": "USD",
                    }
                ],
            )
            session.add(event)
            session.flush()
            event_id = event.id
        payload: dict[str, object] = (
            {
                "type": "change_event",
                "change_event_id": str(event_id),
            }
            if change
            else {
                "type": notification_type,
                "monitor_id": str(monitor_id),
                "previous_status": "active",
                "new_status": "blocked",
                "reason": "HTTP response returned status 403",
            }
        )
        session.add(
            Notification(
                id=notification_id,
                monitor_id=monitor_id,
                change_event_id=event_id,
                channel="email",
                status="pending",
                payload=payload,
                created_at=created_at,
                next_attempt_at=created_at,
            )
        )
    return user_id, monitor_id, notification_id


def _mock_client(
    statuses: list[int],
    requests: list[tuple[httpx.Request, dict[str, object]]],
) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append((request, json.loads(request.content)))
        status = statuses.pop(0)
        return httpx.Response(status, json={"id": "mock-email-id"})

    return httpx.Client(transport=httpx.MockTransport(handler))


def _send(
    session_factory: sessionmaker[Session],
    client: httpx.Client,
    *,
    now: datetime,
) -> int:
    return process_due_digests(
        session_factory,
        client,
        api_key="test-resend-key",
        from_email="Sitewatch <notifications@example.test>",
        app_base_url="https://app.example.test/",
        now=now,
    )


def test_digest_batches_status_and_change_email_with_safe_order(
    session_factory: sessionmaker[Session],
) -> None:
    now = datetime(2026, 3, 5, 12, 1, tzinfo=timezone.utc)
    user_id, monitor_id, status_id = _add_notification(
        session_factory,
        created_at=now - timedelta(minutes=45),
    )
    _add_notification(
        session_factory,
        created_at=now - timedelta(minutes=30),
        change=True,
        user_id=user_id,
        monitor_id=monitor_id,
    )

    requests: list[tuple[httpx.Request, dict[str, object]]] = []
    with _mock_client([200], requests) as client:
        assert _send(session_factory, client, now=now) == 1

    request, body = requests[0]
    html = str(body["html"])
    text = str(body["text"])
    assert str(request.url) == "https://api.resend.com/emails"
    assert request.headers["Authorization"] == "Bearer test-resend-key"
    assert body["to"] == [f"{user_id}@example.test"]
    assert "Monitor status alerts" in html
    assert html.index("Monitor status alerts") < html.index("Typed changes")
    assert html.index("Typed changes") < html.index("<details>")
    assert html.index("<details>") < html.index("View full diff")
    assert "1 minor changes" in html
    assert "New &lt;announcement&gt;" in html
    assert "title=&lt;sale&gt;" in html
    assert text.index("Monitor status alerts") < text.index("Typed changes")
    assert text.index("Typed changes") < text.index("1 minor changes")
    assert text.index("1 minor changes") < text.index("Full diff:")

    with session_factory() as session:
        notifications = session.scalars(
            select(Notification).where(Notification.channel == "email")
        ).all()
        quota = session.get(
            EmailDailyQuota,
            (user_id, now.date()),
        )
        assert len(notifications) == 2
        assert all(notification.status == "sent" for notification in notifications)
        assert quota is not None
        assert quota.attempts == 1


def test_daily_digest_waits_for_next_utc_day(
    session_factory: sessionmaker[Session],
) -> None:
    created_at = datetime(2026, 3, 5, 23, 30, tzinfo=timezone.utc)
    user_id, _, notification_id = _add_notification(
        session_factory,
        created_at=created_at,
        cadence="daily",
    )
    requests: list[tuple[httpx.Request, dict[str, object]]] = []
    with _mock_client([200], requests) as client:
        assert _send(
            session_factory,
            client,
            now=datetime(2026, 3, 5, 23, 59, tzinfo=timezone.utc),
        ) == 0
        assert _send(
            session_factory,
            client,
            now=datetime(2026, 3, 6, 0, 1, tzinfo=timezone.utc),
        ) == 1

    assert len(requests) == 1
    with session_factory() as session:
        notification = session.get(Notification, notification_id)
        assert notification is not None
        assert notification.status == "sent"
        assert session.get(EmailDailyQuota, (user_id, created_at.date())) is None
        assert session.get(
            EmailDailyQuota,
            (user_id, datetime(2026, 3, 6, tzinfo=timezone.utc).date()),
        ) is not None


def test_daily_cap_defers_notifications_until_utc_day_resets(
    session_factory: sessionmaker[Session],
) -> None:
    day = datetime(2026, 3, 5, tzinfo=timezone.utc)
    user_id: UUID | None = None
    monitor_id: UUID | None = None
    notification_ids: list[UUID] = []
    requests: list[tuple[httpx.Request, dict[str, object]]] = []
    with _mock_client([200] * 6, requests) as client:
        for hour in range(2, 8):
            created_at = day.replace(hour=hour - 1, minute=59)
            user_id, monitor_id, notification_id = _add_notification(
                session_factory,
                created_at=created_at,
                user_id=user_id,
                monitor_id=monitor_id,
            )
            notification_ids.append(notification_id)
            _send(
                session_factory,
                client,
                now=day.replace(hour=hour, minute=1),
            )
        with session_factory() as session:
            deferred = session.get(Notification, notification_ids[-1])
            assert deferred is not None
            assert deferred.status == "pending"
            assert deferred.next_attempt_at.date() == (day + timedelta(days=1)).date()
            assert deferred.next_attempt_at.hour == 0
            daily_quota = session.get(EmailDailyQuota, (user_id, day.date()))
            assert daily_quota is not None
            assert daily_quota.attempts == 5
        assert _send(
            session_factory,
            client,
            now=datetime(2026, 3, 6, 0, 1, tzinfo=timezone.utc),
        ) == 1

    assert len(requests) == 6
    assert user_id is not None
    with session_factory() as session:
        # All rows are associated with the same digest recipient after setup.
        statuses = [
            session.get(Notification, notification_id).status
            for notification_id in notification_ids
        ]
        assert statuses == ["sent"] * 6
        quota = session.get(EmailDailyQuota, (user_id, day.date()))
        next_day_quota = session.get(
            EmailDailyQuota,
            (user_id, (day + timedelta(days=1)).date()),
        )
        assert quota is not None
        assert quota.attempts == 5
        assert next_day_quota is not None
        assert next_day_quota.attempts == 1


def test_transient_resend_failure_retries_after_backoff(
    session_factory: sessionmaker[Session],
) -> None:
    now = datetime(2026, 3, 5, 12, 1, tzinfo=timezone.utc)
    _, _, notification_id = _add_notification(
        session_factory,
        created_at=now - timedelta(minutes=2),
    )
    requests: list[tuple[httpx.Request, dict[str, object]]] = []
    with _mock_client([503, 200], requests) as client:
        assert _send(session_factory, client, now=now) == 1
        assert _send(
            session_factory,
            client,
            now=now + timedelta(seconds=4),
        ) == 0
        assert _send(
            session_factory,
            client,
            now=now + timedelta(seconds=5),
        ) == 1

    assert len(requests) == 2
    with session_factory() as session:
        notification = session.get(Notification, notification_id)
        assert notification is not None
        assert notification.status == "sent"
        assert notification.attempts == 2


def test_permanent_resend_failure_is_not_retried(
    session_factory: sessionmaker[Session],
) -> None:
    now = datetime(2026, 3, 5, 12, 1, tzinfo=timezone.utc)
    _, _, notification_id = _add_notification(
        session_factory,
        created_at=now - timedelta(minutes=2),
    )
    requests: list[tuple[httpx.Request, dict[str, object]]] = []
    with _mock_client([422], requests) as client:
        assert _send(session_factory, client, now=now) == 1
        assert _send(
            session_factory,
            client,
            now=now + timedelta(minutes=10),
        ) == 0

    assert len(requests) == 1
    with session_factory() as session:
        notification = session.get(Notification, notification_id)
        assert notification is not None
        assert notification.status == "failed"
        assert notification.error == "Resend returned HTTP 422"


def test_transient_failures_stop_after_maximum_attempts(
    session_factory: sessionmaker[Session],
) -> None:
    now = datetime(2026, 3, 5, 12, 1, tzinfo=timezone.utc)
    user_id, _, notification_id = _add_notification(
        session_factory,
        created_at=now - timedelta(minutes=2),
    )
    requests: list[tuple[httpx.Request, dict[str, object]]] = []
    with _mock_client([503] * 5, requests) as client:
        attempt_time = now
        for attempt in range(5):
            assert _send(session_factory, client, now=attempt_time) == 1
            attempt_time += timedelta(seconds=5 * (2**attempt))
        assert _send(
            session_factory,
            client,
            now=attempt_time,
        ) == 0

    assert len(requests) == 5
    with session_factory() as session:
        notification = session.get(Notification, notification_id)
        quota = session.get(EmailDailyQuota, (user_id, now.date()))
        assert notification is not None
        assert notification.status == "failed"
        assert notification.attempts == 5
        assert quota is not None
        assert quota.attempts == 5


def test_email_worker_requires_resend_and_public_url_settings() -> None:
    with pytest.raises(RuntimeError, match="RESEND_API_KEY"):
        require_email_settings(Settings(database_url="sqlite://"))

    config = Settings(
        database_url="sqlite://",
        resend_api_key=SecretStr("test-only-key"),
        resend_from_email="Sitewatch <notifications@example.test>",
        app_base_url="https://app.example.test/",
    )
    assert require_email_settings(config) == (
        "test-only-key",
        "Sitewatch <notifications@example.test>",
        "https://app.example.test",
    )
    assert retry_delay_seconds(4, base=5, maximum=30) == 30

