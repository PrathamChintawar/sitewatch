from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import CheckConstraint, MetaData, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import JSON

import app.api.dependencies as auth_dependencies
from app.api import monitors as monitor_routes
from app.core.config import Settings
from app.core.database import get_db
from app.main import app
from app.models import Base, ChangeEvent, Check, Mask, Monitor, Rule, User

SECRET = "test-signing-key-that-is-not-used-outside-tests"
ISSUER = "https://auth.example.test"
AUDIENCE = "sitewatch-api"


@compiles(JSONB, "sqlite")
def _compile_jsonb_for_sqlite(type_, compiler, **kwargs) -> str:
    return "JSON"


@pytest.fixture
def api_context(
    monkeypatch,
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    test_metadata = MetaData()
    for source_table in Base.metadata.sorted_tables:
        table = source_table.to_metadata(test_metadata)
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


def _headers(user_id: UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_token(user_id)}"}


def _create_user(
    session_factory: sessionmaker[Session],
    email: str,
) -> User:
    user = User(
        id=uuid4(),
        email=email,
        created_at=datetime.now(timezone.utc),
    )
    with session_factory() as session:
        session.add(user)
        session.commit()
    return user


def _create_monitor(
    session_factory: sessionmaker[Session],
    user: User,
    *,
    url: str = "https://example.test/item",
) -> Monitor:
    monitor = Monitor(
        id=uuid4(),
        user_id=user.id,
        url=url,
        css_selector=None,
        frequency_seconds=3600,
        use_js=False,
        status="active",
        next_check_at=datetime.now(timezone.utc),
    )
    with session_factory() as session:
        session.add(monitor)
        session.commit()
    return monitor


def _create_check_event(
    session_factory: sessionmaker[Session],
    monitor: Monitor,
    *,
    started_at: datetime | None = None,
    error: str | None = None,
) -> tuple[Check, ChangeEvent]:
    check = Check(
        id=uuid4(),
        monitor_id=monitor.id,
        started_at=started_at or datetime.now(timezone.utc),
        status="failed" if error else "succeeded",
        content_hash="a" * 64,
        error=error,
    )
    event = ChangeEvent(
        id=uuid4(),
        monitor_id=monitor.id,
        check_id=check.id,
        report={"summary": "Added: 1 paragraph."},
        typed_changes=[
            {
                "type": "price",
                "before": "99.00",
                "after": "79.00",
                "currency": "USD",
            }
        ],
        user_feedback=None,
    )
    with session_factory() as session:
        session.add_all([check, event])
        session.commit()
    return check, event


def test_mask_crud_and_ownership(api_context) -> None:
    client, session_factory = api_context
    user_a = _create_user(session_factory, "a@example.test")
    user_b = _create_user(session_factory, "b@example.test")
    monitor_a = _create_monitor(session_factory, user_a)
    monitor_b = _create_monitor(session_factory, user_b)
    auto_mask = Mask(
        id=uuid4(),
        monitor_id=monitor_a.id,
        selector="#ticker",
        dom_path=None,
        source="auto",
        active=True,
        reason="volatile",
    )
    with session_factory() as session:
        session.add(auto_mask)
        session.commit()

    root = f"/monitors/{monitor_a.id}/masks"
    headers = _headers(user_a.id)
    created = client.post(
        root,
        headers=headers,
        json={"selector": "#advert", "reason": "dynamic ad"},
    )
    assert created.status_code == 201
    assert created.json()["source"] == "user"
    assert created.json()["active"] is True
    user_mask_id = created.json()["id"]
    assert client.get(
        f"{root}/{user_mask_id}",
        headers=headers,
    ).status_code == 200

    listed = client.get(root, headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 2
    assert {item["source"] for item in listed.json()["items"]} == {"auto", "user"}

    switched = client.patch(
        f"{root}/{user_mask_id}",
        headers=headers,
        json={"dom_path": "html > p:nth-of-type(1)"},
    )
    assert switched.status_code == 200
    assert switched.json()["selector"] is None
    assert switched.json()["dom_path"] == "html > p:nth-of-type(1)"

    auto_update = client.patch(
        f"{root}/{auto_mask.id}",
        headers=headers,
        json={"active": False},
    )
    assert auto_update.status_code == 403
    assert client.delete(f"{root}/{auto_mask.id}", headers=headers).status_code == 403
    assert (
        client.get(
            f"/monitors/{monitor_b.id}/masks",
            headers=headers,
        ).status_code
        == 404
    )
    assert client.delete(f"{root}/{user_mask_id}", headers=headers).status_code == 204
    assert client.post(
        root,
        headers=headers,
        json={"selector": "#one", "dom_path": "html > p"},
    ).status_code == 422


def test_trigger_rule_crud_and_ignore_rule_read_delete(api_context) -> None:
    client, session_factory = api_context
    user = _create_user(session_factory, "owner@example.test")
    monitor = _create_monitor(session_factory, user)
    root = f"/monitors/{monitor.id}/rules"
    headers = _headers(user.id)

    created = client.post(
        root,
        headers=headers,
        json={
            "type": "trigger",
            "config": {"type": "keyword_appears", "keyword": "sale"},
        },
    )
    assert created.status_code == 201
    trigger_id = created.json()["id"]

    updated = client.patch(
        f"{root}/{trigger_id}",
        headers=headers,
        json={
            "config": {
                "type": "numeric_threshold",
                "operator": "<",
                "threshold": "80",
                "value_type": "price",
                "currency": "USD",
            }
        },
    )
    assert updated.status_code == 200
    assert updated.json()["config"]["threshold"] == "80"
    assert client.get(
        f"{root}/{trigger_id}",
        headers=headers,
    ).status_code == 200
    assert client.post(
        root,
        headers=headers,
        json={
            "type": "trigger",
            "config": {"type": "regex_match", "pattern": "["},
        },
    ).status_code == 422
    assert client.post(
        root,
        headers=headers,
        json={
            "type": "ignore",
            "config": {"source": "manual"},
        },
    ).status_code == 422

    ignore_rule = Rule(
        id=uuid4(),
        monitor_id=monitor.id,
        type="ignore",
        config={"source": "not_relevant", "change_event_id": str(uuid4())},
    )
    with session_factory() as session:
        session.add(ignore_rule)
        session.commit()

    listed_rules = client.get(root, headers=headers)
    assert listed_rules.status_code == 200
    assert listed_rules.json()["total"] == 2
    fetched_ignore = client.get(
        f"{root}/{ignore_rule.id}",
        headers=headers,
    )
    assert fetched_ignore.status_code == 200
    assert fetched_ignore.json()["type"] == "ignore"
    assert client.patch(
        f"{root}/{ignore_rule.id}",
        headers=headers,
        json={"config": {"type": "keyword_appears", "keyword": "x"}},
    ).status_code == 403
    assert client.delete(
        f"{root}/{trigger_id}",
        headers=headers,
    ).status_code == 204
    assert client.delete(
        f"{root}/{ignore_rule.id}",
        headers=headers,
    ).status_code == 204


def test_history_is_paginated_owner_scoped_and_omits_raw_check_errors(
    api_context,
) -> None:
    client, session_factory = api_context
    user_a = _create_user(session_factory, "a@example.test")
    user_b = _create_user(session_factory, "b@example.test")
    monitor_a = _create_monitor(session_factory, user_a)
    monitor_b = _create_monitor(session_factory, user_b)
    _create_check_event(
        session_factory,
        monitor_a,
        started_at=datetime.now(timezone.utc) - timedelta(days=1),
        error="internal database URL must not leak",
    )
    newer, newer_event = _create_check_event(
        session_factory,
        monitor_a,
        started_at=datetime.now(timezone.utc),
    )
    _create_check_event(session_factory, monitor_b)
    headers = _headers(user_a.id)

    checks = client.get(
        f"/monitors/{monitor_a.id}/checks?limit=1",
        headers=headers,
    )
    assert checks.status_code == 200
    assert checks.json()["total"] == 2
    assert checks.json()["items"][0]["id"] == str(newer.id)
    assert "error" not in checks.json()["items"][0]

    events = client.get(
        f"/monitors/{monitor_a.id}/change-events?limit=1",
        headers=headers,
    )
    assert events.status_code == 200
    assert events.json()["total"] == 2
    assert events.json()["items"][0]["id"] == str(newer_event.id)
    assert events.json()["items"][0]["typed_changes"][0]["type"] == "price"
    assert (
        client.get(
            f"/monitors/{monitor_b.id}/checks",
            headers=headers,
        ).status_code
        == 404
    )


def test_not_relevant_is_idempotent_and_owner_scoped(api_context) -> None:
    client, session_factory = api_context
    user_a = _create_user(session_factory, "a@example.test")
    user_b = _create_user(session_factory, "b@example.test")
    monitor_a = _create_monitor(session_factory, user_a)
    monitor_b = _create_monitor(session_factory, user_b)
    _, event_a = _create_check_event(session_factory, monitor_a)
    _, event_b = _create_check_event(session_factory, monitor_b)

    path = f"/change-events/{event_a.id}/not-relevant"
    first = client.post(path, headers=_headers(user_a.id))
    repeated = client.post(path, headers=_headers(user_a.id))
    foreign = client.post(
        f"/change-events/{event_b.id}/not-relevant",
        headers=_headers(user_a.id),
    )

    assert first.status_code == 201
    assert first.json()["change_event"]["user_feedback"] == "not_relevant"
    assert first.json()["rule"]["type"] == "ignore"
    assert first.json()["rule"]["config"] == {
        "source": "not_relevant",
        "change_event_id": str(event_a.id),
    }
    assert repeated.status_code == 200
    assert repeated.json()["rule"]["id"] == first.json()["rule"]["id"]
    assert foreign.status_code == 404

    with session_factory() as session:
        ignore_rules = session.scalars(
            select(Rule).where(
                Rule.monitor_id == monitor_a.id,
                Rule.type == "ignore",
            )
        ).all()
        assert len(ignore_rules) == 1


def test_notification_preferences_are_authenticated_and_user_scoped(api_context) -> None:
    client, session_factory = api_context
    user_a = _create_user(session_factory, "digest-a@example.test")
    user_b = _create_user(session_factory, "digest-b@example.test")

    read_default = client.get(
        "/users/me/notification-preferences",
        headers=_headers(user_a.id),
    )
    updated = client.patch(
        "/users/me/notification-preferences",
        headers=_headers(user_a.id),
        json={"digest_cadence": "daily"},
    )
    read_updated = client.get(
        "/users/me/notification-preferences",
        headers=_headers(user_a.id),
    )
    read_other = client.get(
        "/users/me/notification-preferences",
        headers=_headers(user_b.id),
    )
    invalid = client.patch(
        "/users/me/notification-preferences",
        headers=_headers(user_a.id),
        json={"digest_cadence": "weekly"},
    )

    assert read_default.status_code == 200
    assert read_default.json() == {"digest_cadence": "hourly"}
    assert updated.status_code == 200
    assert updated.json() == {"digest_cadence": "daily"}
    assert read_updated.json() == {"digest_cadence": "daily"}
    assert read_other.json() == {"digest_cadence": "hourly"}
    assert invalid.status_code == 422
