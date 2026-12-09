from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.api.dependencies as auth_dependencies
import app.api.monitors as monitor_routes
from app.api import plan_limits
from app.core.config import Settings
from app.core.database import get_db
from app.main import app
from app.models import Check, Monitor, User

SECRET = "test-signing-key-that-is-not-used-outside-tests"
ISSUER = "https://auth.example.test"
AUDIENCE = "sitewatch-api"


def _token(user_id: UUID) -> str:
    return jwt.encode(
        {
            "sub": str(user_id),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            "iss": ISSUER,
            "aud": AUDIENCE,
        },
        SECRET,
        algorithm="HS256",
    )


@pytest.fixture
def api_context(monkeypatch) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    test_metadata = MetaData()
    for model in (User, Monitor, Check):
        table = model.__table__.to_metadata(test_metadata)
        for column in table.columns:
            column.server_default = None
    test_metadata.create_all(engine)
    test_session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    def override_get_db() -> Iterator[Session]:
        with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(monitor_routes, "validate_url", lambda url: None)
    monkeypatch.setattr(
        auth_dependencies,
        "settings",
        Settings(
            database_url="sqlite://",
            auth_secret=SecretStr(SECRET),
            auth_issuer=ISSUER,
            auth_audience=AUDIENCE,
        ),
    )

    try:
        with TestClient(app) as client:
            yield client, test_session_factory
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def _create_user(
    session_factory: sessionmaker[Session],
    email: str,
) -> User:
    user = User(id=uuid4(), email=email, created_at=datetime.now(timezone.utc))
    with session_factory() as session:
        session.add(user)
        session.commit()
    return user


def _authorization(user_id: UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_token(user_id)}"}


def test_user_cannot_list_read_or_modify_another_users_monitor(api_context) -> None:
    client, session_factory = api_context
    user_a = _create_user(session_factory, "a@example.test")
    user_b = _create_user(session_factory, "b@example.test")
    monitor = Monitor(
        id=uuid4(),
        user_id=user_b.id,
        url="https://example.test/other",
        css_selector=None,
        frequency_seconds=3600,
        use_js=False,
        status="active",
        next_check_at=datetime.now(timezone.utc),
    )
    with session_factory() as session:
        session.add(monitor)
        session.commit()

    headers = _authorization(user_a.id)

    assert client.get("/monitors", headers=headers).json()["items"] == []
    assert client.get(f"/monitors/{monitor.id}", headers=headers).status_code == 404
    assert (
        client.patch(
            f"/monitors/{monitor.id}",
            headers=headers,
            json={"url": "https://attacker.example.test"},
        ).status_code
        == 404
    )

    with session_factory() as session:
        persisted = session.get(Monitor, monitor.id)
        assert persisted is not None
        assert persisted.url == "https://example.test/other"


def test_create_monitor_assigns_current_user_and_rejects_server_fields(
    api_context,
) -> None:
    client, session_factory = api_context
    user = _create_user(session_factory, "owner@example.test")
    headers = _authorization(user.id)

    response = client.post(
        "/monitors",
        headers=headers,
        json={
            "url": "https://example.test/item",
            "frequency_seconds": 600,
            "use_js": True,
        },
    )

    assert response.status_code == 201
    assert response.json()["user_id"] == str(user.id)
    assert response.json()["status"] == "active"

    with session_factory() as session:
        created = session.get(Monitor, UUID(response.json()["id"]))
        assert created is not None
        assert created.user_id == user.id

    forbidden_fields = client.post(
        "/monitors",
        headers=headers,
        json={
            "url": "https://example.test/item",
            "user_id": str(uuid4()),
            "status": "paused",
        },
    )
    assert forbidden_fields.status_code == 422


@pytest.mark.parametrize(
    "field",
    ["url", "frequency_seconds", "use_js"],
)
def test_update_rejects_null_for_non_nullable_fields(api_context, field) -> None:
    client, session_factory = api_context
    user = _create_user(session_factory, "owner@example.test")
    monitor = Monitor(
        id=uuid4(),
        user_id=user.id,
        url="https://example.test/item",
        css_selector=None,
        frequency_seconds=3600,
        use_js=False,
        status="active",
        next_check_at=datetime.now(timezone.utc),
    )
    with session_factory() as session:
        session.add(monitor)
        session.commit()

    response = client.patch(
        f"/monitors/{monitor.id}",
        headers=_authorization(user.id),
        json={field: None},
    )

    assert response.status_code == 422
    with session_factory() as session:
        persisted = session.get(Monitor, monitor.id)
        assert persisted is not None
        assert persisted.url == "https://example.test/item"
        assert persisted.frequency_seconds == 3600
        assert persisted.use_js is False


def test_resume_schedules_immediately_and_pause_preserves_timestamp(
    api_context,
) -> None:
    client, session_factory = api_context
    user = _create_user(session_factory, "owner@example.test")
    old_schedule = datetime.now(timezone.utc) - timedelta(days=1)
    monitor = Monitor(
        id=uuid4(),
        user_id=user.id,
        url="https://example.test/item",
        css_selector=None,
        frequency_seconds=3600,
        use_js=False,
        status="paused",
        next_check_at=old_schedule,
    )
    with session_factory() as session:
        session.add(monitor)
        session.commit()

    headers = _authorization(user.id)
    resumed = client.patch(
        f"/monitors/{monitor.id}/status",
        headers=headers,
        json={"status": "active"},
    )
    assert resumed.status_code == 200
    resumed_schedule = datetime.fromisoformat(resumed.json()["next_check_at"])
    assert resumed_schedule.replace(tzinfo=timezone.utc) > old_schedule

    paused = client.patch(
        f"/monitors/{monitor.id}/status",
        headers=headers,
        json={"status": "paused"},
    )
    assert paused.status_code == 200
    assert paused.json()["next_check_at"] == resumed.json()["next_check_at"]


def test_missing_token_returns_bearer_401(api_context) -> None:
    client, _ = api_context

    response = client.get("/monitors")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_monitor_url_validation_runs_on_create_and_update(
    api_context,
    monkeypatch,
) -> None:
    client, session_factory = api_context
    user = _create_user(session_factory, "owner@example.test")
    monitor = Monitor(
        id=uuid4(),
        user_id=user.id,
        url="https://example.test/old",
        css_selector=None,
        frequency_seconds=3600,
        use_js=False,
        status="active",
        next_check_at=datetime.now(timezone.utc),
    )
    with session_factory() as session:
        session.add(monitor)
        session.commit()

    def reject_url(url: str) -> None:
        raise ValueError("URL resolves to a non-public IP address")

    monkeypatch.setattr(monitor_routes, "validate_url", reject_url)
    headers = _authorization(user.id)

    created = client.post(
        "/monitors",
        headers=headers,
        json={"url": "http://127.0.0.1/"},
    )
    updated = client.patch(
        f"/monitors/{monitor.id}",
        headers=headers,
        json={"url": "http://127.0.0.1/"},
    )

    assert created.status_code == 422
    assert created.json()["detail"]["code"] == "invalid_url"
    assert updated.status_code == 422
    with session_factory() as session:
        persisted = session.get(Monitor, monitor.id)
        assert persisted is not None
        assert persisted.url == "https://example.test/old"


def test_monitor_list_is_offset_paginated_and_ordered(api_context) -> None:
    client, session_factory = api_context
    user = _create_user(session_factory, "owner@example.test")
    monitors = [
        Monitor(
            id=uuid4(),
            user_id=user.id,
            url=f"https://example.test/{index}",
            css_selector=None,
            frequency_seconds=3600,
            use_js=False,
            status="active",
            next_check_at=datetime.now(timezone.utc),
        )
        for index in range(3)
    ]
    with session_factory() as session:
        session.add_all(monitors)
        session.commit()

    response = client.get(
        "/monitors?limit=2&offset=1",
        headers=_authorization(user.id),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert response.json()["limit"] == 2
    assert response.json()["offset"] == 1
    expected_ids = [
        str(monitor.id)
        for monitor in sorted(monitors, key=lambda item: item.id)
    ][1:]
    assert [item["id"] for item in response.json()["items"]] == expected_ids
    assert client.get(
        "/monitors?limit=101",
        headers=_authorization(user.id),
    ).status_code == 422


def test_check_now_waits_for_completed_check_and_preserves_ownership(
    api_context,
    monkeypatch,
) -> None:
    client, session_factory = api_context
    user_a = _create_user(session_factory, "a@example.test")
    user_b = _create_user(session_factory, "b@example.test")
    active = Monitor(
        id=uuid4(),
        user_id=user_a.id,
        url="https://example.test/active",
        css_selector=None,
        frequency_seconds=3600,
        use_js=False,
        status="active",
        next_check_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    paused = Monitor(
        id=uuid4(),
        user_id=user_a.id,
        url="https://example.test/paused",
        css_selector=None,
        frequency_seconds=3600,
        use_js=False,
        status="paused",
        next_check_at=datetime.now(timezone.utc),
    )
    with session_factory() as session:
        session.add_all([active, paused])
        session.commit()

    def run_check_subprocess(monitor_id: UUID) -> UUID:
        check = Check(
            id=uuid4(),
            monitor_id=monitor_id,
            started_at=datetime.now(timezone.utc),
            status="succeeded",
            content_hash="a" * 64,
        )
        with session_factory() as session:
            session.add(check)
            session.commit()
        return check.id

    monkeypatch.setattr(
        monitor_routes,
        "run_check_subprocess",
        run_check_subprocess,
    )
    headers = _authorization(user_a.id)
    completed = client.post(
        f"/monitors/{active.id}/check-now",
        headers=headers,
    )
    paused_response = client.post(
        f"/monitors/{paused.id}/check-now",
        headers=headers,
    )
    foreign_response = client.post(
        f"/monitors/{active.id}/check-now",
        headers=_authorization(user_b.id),
    )

    assert completed.status_code == 200
    assert completed.json()["monitor_id"] == str(active.id)
    assert completed.json()["status"] == "succeeded"
    assert completed.json()["content_hash"] == "a" * 64
    assert completed.json()["error"] is None
    assert paused_response.status_code == 409
    assert foreign_response.status_code == 404
    with session_factory() as session:
        assert session.query(Check).count() == 1


def test_check_now_returns_persisted_failure_and_worker_errors_are_http_errors(
    api_context,
    monkeypatch,
) -> None:
    client, session_factory = api_context
    user = _create_user(session_factory, "a@example.test")
    monitor = Monitor(
        id=uuid4(),
        user_id=user.id,
        url="https://example.test/active",
        css_selector=None,
        frequency_seconds=3600,
        use_js=False,
        status="active",
        next_check_at=datetime.now(timezone.utc),
    )
    with session_factory() as session:
        session.add(monitor)
        session.commit()

    def failed_check(monitor_id: UUID) -> UUID:
        check = Check(
            id=uuid4(),
            monitor_id=monitor_id,
            started_at=datetime.now(timezone.utc),
            status="failed",
            error="HTTP response returned status 503",
        )
        with session_factory() as session:
            session.add(check)
            session.commit()
        return check.id

    monkeypatch.setattr(monitor_routes, "run_check_subprocess", failed_check)
    failed_response = client.post(
        f"/monitors/{monitor.id}/check-now",
        headers=_authorization(user.id),
    )
    assert failed_response.status_code == 200
    assert failed_response.json()["status"] == "failed"
    assert failed_response.json()["error"] == "HTTP response returned status 503"

    def worker_error(monitor_id: UUID) -> UUID:
        raise monitor_routes.CheckWorkerError("child process failed")

    monkeypatch.setattr(monitor_routes, "run_check_subprocess", worker_error)
    error_response = client.post(
        f"/monitors/{monitor.id}/check-now",
        headers=_authorization(user.id),
    )
    assert error_response.status_code == 500
    assert error_response.json()["detail"]["code"] == "check_worker_failed"


def test_plan_hooks_enforce_monitor_count_and_frequency(
    api_context,
    monkeypatch,
) -> None:
    client, session_factory = api_context
    user_a = _create_user(session_factory, "a@example.test")
    user_b = _create_user(session_factory, "b@example.test")
    paused_monitor = Monitor(
        id=uuid4(),
        user_id=user_a.id,
        url="https://example.test/paused",
        css_selector=None,
        frequency_seconds=600,
        use_js=False,
        status="paused",
        next_check_at=datetime.now(timezone.utc),
    )
    with session_factory() as session:
        session.add(paused_monitor)
        session.commit()

    monkeypatch.setattr(
        plan_limits,
        "get_plan_limits",
        lambda user: plan_limits.PlanLimits(
            max_monitors=1,
            minimum_frequency_seconds=300,
        ),
    )

    count_limited = client.post(
        "/monitors",
        headers=_authorization(user_a.id),
        json={"url": "https://example.test/new"},
    )
    frequency_limited = client.post(
        "/monitors",
        headers=_authorization(user_b.id),
        json={
            "url": "https://example.test/too-fast",
            "frequency_seconds": 60,
        },
    )
    allowed = client.post(
        "/monitors",
        headers=_authorization(user_b.id),
        json={
            "url": "https://example.test/allowed",
            "frequency_seconds": 300,
        },
    )
    update_limited = client.patch(
        f"/monitors/{allowed.json()['id']}",
        headers=_authorization(user_b.id),
        json={"frequency_seconds": 60},
    )

    assert count_limited.status_code == 403
    assert count_limited.json()["detail"]["code"] == "monitor_limit_reached"
    assert frequency_limited.status_code == 403
    assert frequency_limited.json()["detail"]["code"] == "frequency_limit_exceeded"
    assert allowed.status_code == 201
    assert update_limited.status_code == 403
