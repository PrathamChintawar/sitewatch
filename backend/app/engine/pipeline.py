from __future__ import annotations

import gzip
import json
import logging
import re
import zlib
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, object_session

from app.core.config import settings
from app.engine.diff import ChangeReport, diff_blocks
from app.engine.extract import ContentBlock, extract_main, extract_selector
from app.engine.fetcher import (
    BrowserSession,
    BeforeRequest,
    fetch_browser,
    fetch_http,
    is_captcha_page,
)
from app.engine.normalize import content_hash, normalize
from app.engine.triggers import Trigger, evaluate_trigger
from app.engine.typed import TypedChange, extract_typed_changes
from app.engine.volatility import Mask as EngineMask
from app.engine.volatility import apply_masks
from app.models import (
    ChangeEvent,
    Check,
    Mask,
    Monitor,
    Notification,
    Rule,
    Snapshot,
)
from app.storage.disk import DiskStorage

_BLOCK_KINDS = {"heading", "paragraph", "list_item", "table_row"}
_SNAPSHOT_VERSION = 1
_URL_IN_ERROR = re.compile(r"https?://\S+", re.IGNORECASE)
_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _StoredSnapshot:
    blocks: list[ContentBlock]
    content_hash: str
    selector: str | None
    use_js: bool
    mask_regions: list[dict[str, float | str]]


@dataclass(frozen=True)
class _PreparedCheck:
    blocks: list[ContentBlock]
    content_hash: str
    screenshot: bytes | None
    mask_regions: list[dict[str, float | str]]
    save_snapshot: bool
    change_event: tuple[dict[str, Any], list[dict[str, Any]]] | None = None


class HttpStatusCheckError(RuntimeError):
    def __init__(self, status_code: int) -> None:
        super().__init__(f"HTTP response returned status {status_code}")
        self.status_code = status_code


def _decode_snapshot(data: bytes) -> _StoredSnapshot:
    try:
        value = json.loads(gzip.decompress(data).decode("utf-8"))
    except (
        OSError,
        EOFError,
        zlib.error,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as exc:
        raise ValueError("Stored snapshot is not valid gzipped JSON") from exc

    if not isinstance(value, dict) or value.get("format_version") != _SNAPSHOT_VERSION:
        raise ValueError("Stored snapshot has an unsupported format")
    raw_blocks = value.get("blocks")
    stored_hash = value.get("content_hash")
    selector = value.get("selector")
    use_js = value.get("js")
    raw_regions = value.get("mask_regions", [])
    if (
        not isinstance(raw_blocks, list)
        or not isinstance(stored_hash, str)
        or (selector is not None and not isinstance(selector, str))
        or not isinstance(use_js, bool)
        or not isinstance(raw_regions, list)
    ):
        raise ValueError("Stored snapshot is missing required fields")

    blocks: list[ContentBlock] = []
    for raw_block in raw_blocks:
        if not isinstance(raw_block, dict):
            raise ValueError("Stored snapshot contains an invalid block")
        kind = raw_block.get("kind")
        text = raw_block.get("text")
        dom_path = raw_block.get("dom_path")
        if (
            not isinstance(kind, str)
            or kind not in _BLOCK_KINDS
            or not isinstance(text, str)
            or (dom_path is not None and not isinstance(dom_path, str))
        ):
            raise ValueError("Stored snapshot contains an invalid block")
        blocks.append(ContentBlock(kind=kind, text=text, dom_path=dom_path))

    if content_hash(blocks) != stored_hash:
        raise ValueError("Stored snapshot hash does not match its blocks")

    mask_regions: list[dict[str, float | str]] = []
    for item in raw_regions:
        if not isinstance(item, dict):
            raise ValueError("Stored snapshot contains an invalid mask region")
        path = item.get("dom_path")
        values = (item.get("left"), item.get("top"), item.get("width"), item.get("height"))
        if not isinstance(path, str) or any(not isinstance(number, (int, float)) for number in values):
            raise ValueError("Stored snapshot contains an invalid mask region")
        if any(number < 0 or number > 1 for number in values) or values[2] == 0 or values[3] == 0:
            raise ValueError("Stored snapshot contains an invalid mask region")
        selector = item.get("selector")
        if selector is not None and not isinstance(selector, str):
            raise ValueError("Stored snapshot contains an invalid mask region")
        mask_regions.append({"dom_path": path, "selector": selector or "", "left": float(values[0]), "top": float(values[1]), "width": float(values[2]), "height": float(values[3])})

    return _StoredSnapshot(
        blocks=blocks,
        content_hash=stored_hash,
        selector=selector,
        use_js=use_js,
        mask_regions=mask_regions,
    )


def _encode_snapshot(snapshot: _StoredSnapshot) -> bytes:
    value = {
        "format_version": _SNAPSHOT_VERSION,
        "blocks": [asdict(block) for block in snapshot.blocks],
        "content_hash": snapshot.content_hash,
        "selector": snapshot.selector,
        "js": snapshot.use_js,
        "mask_regions": snapshot.mask_regions,
    }
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return gzip.compress(encoded, mtime=0)


class CaptchaPageError(RuntimeError):
    pass


def _fetch_page(
    monitor: Monitor,
    *,
    browser_session: BrowserSession | None = None,
    before_request: BeforeRequest | None = None,
    mask_selectors: list[str] | None = None,
) -> tuple[str, bytes | None, list[dict[str, float | str]]]:
    if monitor.use_js:
        if browser_session is not None and before_request is not None:
            result = fetch_browser(
                monitor.url,
                screenshot=True,
                mask_selectors=mask_selectors,
                browser_session=browser_session,
                before_request=before_request,
            )
        elif browser_session is not None:
            result = fetch_browser(
                monitor.url,
                screenshot=True,
                mask_selectors=mask_selectors,
                browser_session=browser_session,
            )
        elif before_request is not None:
            result = fetch_browser(
                monitor.url,
                screenshot=True,
                mask_selectors=mask_selectors,
                before_request=before_request,
            )
        else:
            result = fetch_browser(monitor.url, screenshot=True, mask_selectors=mask_selectors)
        if result.status is not None and result.status >= 400:
            raise HttpStatusCheckError(result.status)
        html = result.html
        if is_captcha_page(html):
            raise CaptchaPageError("CAPTCHA challenge detected")
        return html, result.screenshot, result.mask_regions

    if before_request is None:
        result = fetch_http(monitor.url)
    else:
        result = fetch_http(monitor.url, before_request=before_request)
    if result.status >= 400:
        raise HttpStatusCheckError(result.status)
    response = httpx.Response(
        status_code=result.status,
        headers=result.headers,
        content=result.body,
    )
    html = response.text
    if is_captcha_page(html):
        raise CaptchaPageError("CAPTCHA challenge detected")
    return html, None, []


def _extract_blocks(html: str, selector: str | None) -> list[ContentBlock]:
    if selector is not None:
        return extract_selector(html, selector)
    main_blocks = extract_main(html)
    if main_blocks:
        return main_blocks
    # JS-heavy app shells often contain useful text without an article/main
    # structure that Trafilatura recognizes. Preserve semantic body text as a
    # fallback so these pages do not silently become empty, unmonitored hashes.
    try:
        return extract_selector(html, "body")
    except ValueError:
        return []


def _resolve_selector_masks(
    html: str,
    masks: list[EngineMask],
) -> list[EngineMask]:
    resolved: list[EngineMask] = []
    for mask in masks:
        if not mask.active or mask.selector is None:
            resolved.append(mask)
            continue
        for block in extract_selector(html, mask.selector):
            if block.dom_path is not None:
                resolved.append(
                    EngineMask(
                        selector=None,
                        dom_path=block.dom_path,
                        source=mask.source,
                        active=mask.active,
                        reason=mask.reason,
                    )
                )
    return resolved


def _load_masks(session: Session, monitor_id: UUID) -> list[EngineMask]:
    rows = session.scalars(
        select(Mask).where(
            Mask.monitor_id == monitor_id,
            Mask.active.is_(True),
        )
    ).all()
    return [
        EngineMask(
            selector=row.selector,
            dom_path=row.dom_path,
            source=row.source,
            active=row.active,
            reason=row.reason,
        )
        for row in rows
    ]


def _latest_snapshot(session: Session, monitor_id: UUID) -> Snapshot | None:
    return session.scalar(
        select(Snapshot)
        .join(Check, Snapshot.check_id == Check.id)
        .where(
            Check.monitor_id == monitor_id,
            Check.status == "succeeded",
        )
        .order_by(Check.started_at.desc(), Check.id.desc())
        .limit(1)
    )


def _json_typed_value(value: Decimal | str | None) -> str | None:
    if isinstance(value, Decimal):
        return format(value, "f")
    return value


def _serialize_typed_changes(
    changes: list[TypedChange],
) -> list[dict[str, Any]]:
    return [
        {
            "type": change.type,
            "before": _json_typed_value(change.before),
            "after": _json_typed_value(change.after),
            "currency": change.currency,
        }
        for change in changes
    ]


def _serialize_report(
    report: ChangeReport,
    matched_trigger_ids: list[UUID],
) -> dict[str, Any]:
    minor_changes: list[dict[str, str | None]] = []
    for block in report.added:
        if not extract_typed_changes(
            ChangeReport([block], [], [], report.summary)
        ):
            minor_changes.append(
                {
                    "operation": "added",
                    "kind": block.kind,
                    "before": None,
                    "after": block.text,
                }
            )
    for block in report.removed:
        if not extract_typed_changes(
            ChangeReport([], [block], [], report.summary)
        ):
            minor_changes.append(
                {
                    "operation": "removed",
                    "kind": block.kind,
                    "before": block.text,
                    "after": None,
                }
            )
    for change in report.modified:
        if not extract_typed_changes(
            ChangeReport([], [], [change], report.summary)
        ):
            minor_changes.append(
                {
                    "operation": "modified",
                    "kind": change.new.kind,
                    "before": change.old.text,
                    "after": change.new.text,
                }
            )
    return {
        "summary": report.summary,
        "added": [asdict(block) for block in report.added],
        "removed": [asdict(block) for block in report.removed],
        "modified": [
            {
                "old": asdict(change.old),
                "new": asdict(change.new),
                "word_diff": [asdict(part) for part in change.word_diff],
            }
            for change in report.modified
        ],
        "matched_trigger_rule_ids": [str(rule_id) for rule_id in matched_trigger_ids],
        "minor_changes": minor_changes,
    }


def _trigger_from_config(config: dict[str, Any]) -> Trigger:
    values = dict(config)
    threshold = values.get("threshold")
    if threshold is not None and not isinstance(threshold, Decimal):
        values["threshold"] = Decimal(str(threshold))
    return Trigger(**values)


def _matched_trigger_ids(
    session: Session,
    monitor_id: UUID,
    report: ChangeReport,
) -> list[UUID]:
    rules = session.scalars(
        select(Rule)
        .where(
            Rule.monitor_id == monitor_id,
            Rule.type == "trigger",
        )
        .order_by(Rule.id.asc())
    ).all()
    return [
        rule.id
        for rule in rules
        if evaluate_trigger(_trigger_from_config(rule.config), report)
    ]


def _prepare_check(
    session: Session,
    monitor: Monitor,
    screenshot: bytes | None,
    html: str,
    mask_regions: list[dict[str, float | str]],
) -> _PreparedCheck:
    masks = _resolve_selector_masks(html, _load_masks(session, monitor.id))
    current_blocks = normalize(
        apply_masks(_extract_blocks(html, monitor.css_selector), masks)
    )
    current_hash = content_hash(current_blocks)
    previous_row = _latest_snapshot(session, monitor.id)
    if previous_row is None:
        return _PreparedCheck(
            blocks=current_blocks,
            content_hash=current_hash,
            screenshot=screenshot,
            mask_regions=mask_regions,
            save_snapshot=True,
        )

    previous = _decode_snapshot(previous_row.content)
    if previous.selector != monitor.css_selector or previous.use_js != monitor.use_js:
        return _PreparedCheck(
            blocks=current_blocks,
            content_hash=current_hash,
            screenshot=screenshot,
            mask_regions=mask_regions,
            save_snapshot=True,
        )

    comparable_old_blocks = normalize(apply_masks(previous.blocks, masks))
    comparable_old_hash = content_hash(comparable_old_blocks)
    if comparable_old_hash == current_hash:
        return _PreparedCheck(
            blocks=current_blocks,
            content_hash=current_hash,
            screenshot=screenshot,
            mask_regions=mask_regions,
            save_snapshot=screenshot is not None,
        )

    report = diff_blocks(comparable_old_blocks, current_blocks)
    if not report.added and not report.removed and not report.modified:
        return _PreparedCheck(
            blocks=current_blocks,
            content_hash=current_hash,
            screenshot=screenshot,
            mask_regions=mask_regions,
            save_snapshot=screenshot is not None,
        )

    typed_changes = extract_typed_changes(report)
    matched_trigger_ids = _matched_trigger_ids(session, monitor.id, report)
    event = (
        _serialize_report(report, matched_trigger_ids),
        _serialize_typed_changes(typed_changes),
    )
    return _PreparedCheck(
        blocks=current_blocks,
        content_hash=current_hash,
        screenshot=screenshot,
        mask_regions=mask_regions,
        save_snapshot=True,
        change_event=event,
    )


def _snapshot_key(check_id: UUID) -> str:
    return f"screenshots/{check_id}.png"


def _finish_check(
    session: Session,
    monitor: Monitor,
    check: Check,
    prepared: _PreparedCheck,
) -> Check:
    screenshot_key: str | None = None
    if prepared.save_snapshot and prepared.screenshot is not None:
        screenshot_key = _snapshot_key(check.id)
        DiskStorage(Path(settings.snapshot_dir)).save(screenshot_key, prepared.screenshot)

    if prepared.save_snapshot:
        session.add(
            Snapshot(
                check_id=check.id,
                content=_encode_snapshot(
                    _StoredSnapshot(
                        blocks=prepared.blocks,
                        content_hash=prepared.content_hash,
                        selector=monitor.css_selector,
                        use_js=monitor.use_js,
                        mask_regions=prepared.mask_regions,
                    )
                ),
                screenshot_key=screenshot_key,
            )
        )
    if prepared.change_event is not None:
        report, typed_changes = prepared.change_event
        event = ChangeEvent(
            monitor_id=monitor.id,
            check_id=check.id,
            report=report,
            typed_changes=typed_changes,
        )
        session.add(event)
        session.flush()
        session.add(
            Notification(
                monitor_id=monitor.id,
                change_event_id=event.id,
                channel="email",
                status="pending",
                created_at=datetime.now(timezone.utc),
                next_attempt_at=datetime.now(timezone.utc),
                payload={
                    "type": "change_event",
                    "change_event_id": str(event.id),
                },
            )
        )

    now = datetime.now(timezone.utc)
    check.content_hash = prepared.content_hash
    check.status = "succeeded"
    check.error = None
    monitor.last_checked_at = now
    session.commit()
    session.refresh(check)
    return check


def _error_message(exc: Exception) -> str:
    if isinstance(exc, HttpStatusCheckError):
        return str(exc)
    message = _URL_IN_ERROR.sub("[URL]", str(exc)).strip()
    if not message:
        message = "Check failed"
    return f"{type(exc).__name__}: {message}"[:1000]


def _record_failure(
    session: Session,
    monitor_id: UUID,
    check_id: UUID,
    exc: Exception,
) -> Check:
    session.rollback()
    check = session.get(Check, check_id)
    monitor = session.get(Monitor, monitor_id)
    if check is None or monitor is None:
        raise RuntimeError("Could not reload check state after pipeline failure") from exc

    now = datetime.now(timezone.utc)
    check.status = "failed"
    check.error = _error_message(exc)
    monitor.last_checked_at = now
    session.commit()
    session.refresh(check)
    _logger.warning(
        "Monitor check failed: monitor_id=%s error_type=%s",
        monitor_id,
        type(exc).__name__,
    )
    return check


def run_check(
    monitor: Monitor,
    *,
    job_id: UUID | None = None,
    browser_session: BrowserSession | None = None,
    before_request: BeforeRequest | None = None,
) -> Check:
    session = object_session(monitor)
    if session is None:
        raise ValueError("run_check requires a Monitor attached to a SQLAlchemy session")

    monitor_id = monitor.id
    check = Check(
        monitor_id=monitor_id,
        job_id=job_id,
        started_at=datetime.now(timezone.utc),
        status="running",
    )
    session.add(check)
    session.commit()
    session.refresh(check)
    check_id = check.id

    try:
        html, screenshot, mask_regions = _fetch_page(
            monitor,
            browser_session=browser_session,
            before_request=before_request,
            mask_selectors=session.scalars(
                select(Mask.selector).where(Mask.monitor_id == monitor_id, Mask.selector.is_not(None))
            ).all(),
        )
        prepared = _prepare_check(session, monitor, screenshot, html, mask_regions)
    except SQLAlchemyError:
        session.rollback()
        raise
    except Exception as exc:
        return _record_failure(session, monitor_id, check_id, exc)

    try:
        return _finish_check(session, monitor, check, prepared)
    except SQLAlchemyError:
        session.rollback()
        raise
    except Exception as exc:
        return _record_failure(session, monitor_id, check_id, exc)
