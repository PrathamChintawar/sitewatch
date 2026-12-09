from __future__ import annotations

import gzip
import json
from collections.abc import Iterator
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import CheckConstraint, MetaData, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import JSON

from app.engine import pipeline
from app.engine.fetcher import BrowserFetchResult, HttpFetchResult
from app.models import (
    Base,
    ChangeEvent,
    Check,
    Mask,
    Monitor,
    Notification,
    Rule,
    Snapshot,
    User,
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
        url="https://example.test/product",
        css_selector="main",
        frequency_seconds=300,
        use_js=use_js,
        status="active",
        next_check_at=datetime.now(timezone.utc),
    )
    session.add(monitor)
    session.commit()
    return monitor


def _http_result(
    html: str,
    *,
    status: int = 200,
) -> HttpFetchResult:
    return HttpFetchResult(
        final_url="https://example.test/product",
        status=status,
        headers={"content-type": "text/html; charset=utf-8"},
        body=html.encode("utf-8"),
        elapsed=0.01,
    )


def test_run_check_saves_baseline_change_and_trigger_matches(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    html_responses = iter(
        [
            "<html><main><p>Price $10</p></main></html>",
            "<html><main><p>Price $10</p></main></html>",
            (
                "<html><main><p>Sale price $8</p>"
                "<p>Special announcement</p></main></html>"
            ),
        ]
    )
    monkeypatch.setattr(
        pipeline,
        "fetch_http",
        lambda url: _http_result(next(html_responses)),
    )
    monkeypatch.setattr(pipeline.settings, "snapshot_dir", str(tmp_path))

    with session_factory() as session:
        monitor = _new_monitor(session)
        scheduled_time = monitor.next_check_at
        trigger = Rule(
            monitor_id=monitor.id,
            type="trigger",
            config={"type": "keyword_appears", "keyword": "sale"},
        )
        session.add(trigger)
        session.commit()

        baseline = pipeline.run_check(monitor)
        unchanged = pipeline.run_check(monitor)
        changed = pipeline.run_check(monitor)
        assert baseline.status == "succeeded"
        assert unchanged.status == "succeeded"
        assert changed.status == "succeeded"

        snapshots = session.scalars(
            select(Snapshot).order_by(Snapshot.check_id)
        ).all()
        events = session.scalars(select(ChangeEvent)).all()
        checks = session.scalars(select(Check)).all()
        assert len(checks) == 3
        assert len(snapshots) == 2
        assert len(events) == 1
        assert snapshots[0].screenshot_key is None
        assert events[0].check_id == changed.id
        assert events[0].report["matched_trigger_rule_ids"] == [str(trigger.id)]
        assert events[0].typed_changes == [
            {
                "type": "price",
                "before": "10",
                "after": "8",
                "currency": "USD",
            }
        ]
        assert events[0].report["minor_changes"] == [
            {
                "operation": "added",
                "kind": "paragraph",
                "before": None,
                "after": "Special announcement",
            }
        ]
        email_notifications = session.scalars(
            select(Notification).where(Notification.channel == "email")
        ).all()
        assert len(email_notifications) == 1
        assert email_notifications[0].change_event_id == events[0].id
        assert monitor.last_checked_at is not None
        assert monitor.next_check_at.replace(tzinfo=timezone.utc) == scheduled_time


def test_run_check_masks_active_selector_and_resets_baseline_on_options_change(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    html_responses = iter(
        [
            "<html><main><p>Price $10</p><p class='ticker'>A</p></main></html>",
            "<html><main><p>Price $10</p><p class='ticker'>B</p></main></html>",
            "<html><main><p>Price $10</p><p class='ticker'>B</p></main></html>",
        ]
    )
    monkeypatch.setattr(
        pipeline,
        "fetch_http",
        lambda url: _http_result(next(html_responses)),
    )

    with session_factory() as session:
        monitor = _new_monitor(session)
        session.add(
            Mask(
                monitor_id=monitor.id,
                selector=".ticker",
                dom_path=None,
                source="user",
                active=True,
                reason="rotating text",
            )
        )
        session.commit()
        first = pipeline.run_check(monitor)
        second = pipeline.run_check(monitor)
        monitor.css_selector = "main p"
        session.commit()
        third = pipeline.run_check(monitor)

        assert first.status == second.status == third.status == "succeeded"
        assert session.scalar(select(Check).where(Check.id == second.id)).content_hash == (
            first.content_hash
        )
        assert len(session.scalars(select(Snapshot)).all()) == 2
        assert session.scalars(select(ChangeEvent)).all() == []


@pytest.mark.parametrize("use_js", [False, True])
def test_run_check_persists_http_failure_and_advances_schedule(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    use_js: bool,
) -> None:
    if use_js:
        monkeypatch.setattr(
            pipeline,
            "fetch_browser",
            lambda url, *, screenshot: BrowserFetchResult(
                html="<html>Unavailable</html>",
                screenshot=None,
                status=503,
            ),
        )
    else:
        monkeypatch.setattr(
            pipeline,
            "fetch_http",
            lambda url: _http_result("<html>Unavailable</html>", status=503),
        )
    with session_factory() as session:
        monitor = _new_monitor(session, use_js=use_js)
        scheduled_time = monitor.next_check_at
        failed = pipeline.run_check(monitor)
        assert failed.status == "failed"
        assert failed.error == "HTTP response returned status 503"
        assert failed.content_hash is None
        assert session.scalars(select(Snapshot)).all() == []
        assert session.scalars(select(ChangeEvent)).all() == []
        assert monitor.last_checked_at is not None
        assert monitor.next_check_at.replace(tzinfo=timezone.utc) == scheduled_time


def test_run_check_saves_js_screenshot_with_baseline_snapshot(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(
        pipeline,
        "fetch_browser",
        lambda url, *, screenshot: BrowserFetchResult(
            html="<html><main><p>Available</p></main></html>",
            screenshot=b"png-bytes" if screenshot else None,
            status=200,
        ),
    )
    monkeypatch.setattr(pipeline.settings, "snapshot_dir", str(tmp_path))

    with session_factory() as session:
        monitor = _new_monitor(session, use_js=True)
        result = pipeline.run_check(monitor)
        snapshot = session.scalar(select(Snapshot))
        assert result.status == "succeeded"
        assert snapshot is not None
        assert snapshot.screenshot_key == f"screenshots/{result.id}.png"
        assert (tmp_path / snapshot.screenshot_key).read_bytes() == b"png-bytes"


def test_snapshot_payload_is_compressed_json(
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(
        pipeline,
        "fetch_http",
        lambda url: _http_result("<html><main><p>Stable</p></main></html>"),
    )
    monkeypatch.setattr(pipeline.settings, "snapshot_dir", str(tmp_path))

    with session_factory() as session:
        monitor = _new_monitor(session)
        result = pipeline.run_check(monitor)
        snapshot = session.scalar(select(Snapshot).where(Snapshot.check_id == result.id))
        payload = json.loads(gzip.decompress(snapshot.content).decode("utf-8"))
        assert payload["selector"] == "main"
        assert payload["js"] is False
        assert payload["content_hash"] == result.content_hash
