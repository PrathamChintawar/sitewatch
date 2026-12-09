from __future__ import annotations

import argparse
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, settings
from app.core.database import SessionLocal
from app.models import (
    ChangeEvent,
    EmailDailyQuota,
    Monitor,
    Notification,
    User,
)
from app.workers.email_templates import render_digest

_DAILY_SEND_CAP = 5
_SENDING_LOCK_TIMEOUT = timedelta(minutes=5)
_logger = logging.getLogger(__name__)
_EMAIL_ADDRESS_LINEBREAK = re.compile(r"[\r\n]")


class EmailDeliveryError(RuntimeError):
    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


def retry_delay_seconds(attempt: int, *, base: float, maximum: float) -> float:
    if attempt < 1:
        raise ValueError("attempt must be at least one")
    return min(base * (2 ** (attempt - 1)), maximum)


def _utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _window_start(now: datetime, cadence: str) -> datetime:
    utc_now = _utc_datetime(now)
    if cadence == "hourly":
        return utc_now.replace(minute=0, second=0, microsecond=0)
    if cadence == "daily":
        return utc_now.replace(hour=0, minute=0, second=0, microsecond=0)
    raise ValueError(f"Unsupported email digest cadence: {cadence}")


def _validate_public_base_url(value: str) -> str:
    base_url = value.strip().rstrip("/")
    parsed = urlsplit(base_url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or _EMAIL_ADDRESS_LINEBREAK.search(base_url)
    ):
        raise RuntimeError("APP_BASE_URL must be an absolute HTTP(S) URL")
    return base_url


def require_email_settings(config: Settings) -> tuple[str, str, str]:
    api_key = (
        config.resend_api_key.get_secret_value()
        if config.resend_api_key is not None
        else ""
    )
    from_email = config.resend_from_email or ""
    base_url = config.app_base_url or ""
    if not api_key.strip():
        raise RuntimeError("RESEND_API_KEY is required by the email worker")
    if not from_email.strip() or _EMAIL_ADDRESS_LINEBREAK.search(from_email):
        raise RuntimeError("RESEND_FROM_EMAIL is required by the email worker")
    if not base_url.strip():
        raise RuntimeError("APP_BASE_URL is required by the email worker")
    return api_key, from_email.strip(), _validate_public_base_url(base_url)


def send_resend_email(
    client: httpx.Client,
    *,
    api_key: str,
    from_email: str,
    to_email: str,
    subject: str,
    html: str,
    text: str,
) -> None:
    try:
        response = client.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "from": from_email,
                "to": [to_email],
                "subject": subject,
                "html": html,
                "text": text,
            },
        )
    except httpx.TransportError as exc:
        raise EmailDeliveryError(
            f"Resend transport error: {type(exc).__name__}",
            retryable=True,
        ) from exc

    if 200 <= response.status_code < 300:
        return
    retryable = (
        response.status_code in {408, 429}
        or response.status_code >= 500
    )
    raise EmailDeliveryError(
        f"Resend returned HTTP {response.status_code}",
        retryable=retryable,
    )


def _candidate_user_ids(
    session_factory: sessionmaker[Session],
    now: datetime,
) -> list[UUID]:
    utc_now = _utc_datetime(now)
    hourly_cutoff = utc_now.replace(minute=0, second=0, microsecond=0)
    daily_cutoff = utc_now.replace(hour=0, minute=0, second=0, microsecond=0)
    stale_before = utc_now - _SENDING_LOCK_TIMEOUT
    statement = (
        select(User.id)
        .join(Monitor, Monitor.user_id == User.id)
        .join(Notification, Notification.monitor_id == Monitor.id)
        .where(
            Notification.channel == "email",
            or_(
                Notification.status == "pending",
                and_(
                    Notification.status == "sending",
                    Notification.locked_at <= stale_before,
                ),
            ),
            Notification.next_attempt_at <= now,
            or_(
                and_(
                    User.email_digest_cadence == "hourly",
                    Notification.created_at < hourly_cutoff,
                ),
                and_(
                    User.email_digest_cadence == "daily",
                    Notification.created_at < daily_cutoff,
                ),
            ),
        )
        .distinct()
        .order_by(User.id)
    )
    with session_factory() as session:
        return list(session.scalars(statement).all())


def _claim_user_notifications(
    session_factory: sessionmaker[Session],
    user_id: UUID,
    *,
    now: datetime,
    max_attempts: int,
) -> list[UUID]:
    stale_before = now - _SENDING_LOCK_TIMEOUT
    with session_factory() as session:
        with session.begin():
            user = session.scalar(
                select(User)
                .where(User.id == user_id)
                .with_for_update()
            )
            if user is None:
                return []

            cutoff = _window_start(now, user.email_digest_cadence)
            notifications = list(
                session.scalars(
                    select(Notification)
                    .join(Monitor, Notification.monitor_id == Monitor.id)
                    .where(
                        Monitor.user_id == user_id,
                        Notification.channel == "email",
                        Notification.created_at < cutoff,
                        Notification.next_attempt_at <= now,
                        or_(
                            Notification.status == "pending",
                            and_(
                                Notification.status == "sending",
                                Notification.locked_at <= stale_before,
                            ),
                        ),
                    )
                    .order_by(Notification.created_at, Notification.id)
                    .with_for_update(skip_locked=True)
                ).all()
            )
            if not notifications:
                return []

            pending_ids: list[UUID] = []
            for notification in notifications:
                if notification.attempts >= max_attempts:
                    notification.status = "failed"
                    notification.locked_at = None
                    notification.error = "Maximum email delivery attempts reached"
                else:
                    pending_ids.append(notification.id)

            if not pending_ids:
                return []

            quota = session.get(EmailDailyQuota, (user_id, now.date()))
            if quota is None:
                quota = EmailDailyQuota(
                    user_id=user_id,
                    utc_date=now.date(),
                    attempts=0,
                )
                session.add(quota)
                session.flush()
            if quota.attempts >= _DAILY_SEND_CAP:
                next_utc_day = (now + timedelta(days=1)).replace(
                    hour=0,
                    minute=0,
                    second=0,
                    microsecond=0,
                )
                pending_id_set = set(pending_ids)
                for notification in notifications:
                    if notification.id in pending_id_set:
                        notification.status = "pending"
                        notification.locked_at = None
                        notification.next_attempt_at = max(
                            _utc_datetime(notification.next_attempt_at),
                            next_utc_day,
                        )
                return []

            quota.attempts += 1
            for notification in notifications:
                if notification.id in pending_ids:
                    notification.status = "sending"
                    notification.locked_at = now
                    notification.attempts += 1
            return pending_ids


def _digest_entries(
    session: Session,
    notification_ids: list[UUID],
    *,
    app_base_url: str,
) -> tuple[str, list[dict[str, Any]]]:
    notifications = session.scalars(
        select(Notification)
        .where(Notification.id.in_(notification_ids))
        .order_by(Notification.created_at, Notification.id)
    ).all()
    user = session.get(User, session.scalar(
        select(Monitor.user_id)
        .join(Notification, Notification.monitor_id == Monitor.id)
        .where(Notification.id == notification_ids[0])
    ))
    if user is None:
        raise EmailDeliveryError("Email recipient no longer exists", retryable=False)

    entries: list[dict[str, Any]] = []
    for notification in notifications:
        monitor = session.get(Monitor, notification.monitor_id)
        if monitor is None:
            raise EmailDeliveryError("Monitor no longer exists", retryable=False)
        payload = notification.payload
        if payload.get("type") == "monitor_status_changed":
            entries.append(
                {
                    "type": "status",
                    "monitor_url": monitor.url,
                    "new_status": payload.get("new_status", "unknown"),
                    "reason": payload.get("reason", ""),
                }
            )
        elif payload.get("type") == "change_event":
            event = session.get(ChangeEvent, notification.change_event_id)
            if event is None:
                raise EmailDeliveryError(
                    "Change event no longer exists",
                    retryable=False,
                )
            minor_changes = event.report.get("minor_changes", [])
            entries.append(
                {
                    "type": "change",
                    "monitor_url": monitor.url,
                    "typed_changes": event.typed_changes,
                    "minor_changes": minor_changes,
                    "full_diff_url": f"{app_base_url}/changes/{event.id}",
                }
            )
        else:
            raise EmailDeliveryError(
                "Unsupported email notification payload",
                retryable=False,
            )
    return user.email, entries


def _finish_notifications(
    session_factory: sessionmaker[Session],
    notification_ids: list[UUID],
    *,
    now: datetime,
    max_attempts: int,
    retry_base: float,
    retry_max: float,
    error: EmailDeliveryError | None = None,
) -> None:
    with session_factory.begin() as session:
        notifications = session.scalars(
            select(Notification)
            .where(Notification.id.in_(notification_ids))
            .with_for_update()
        ).all()
        for notification in notifications:
            if notification.status != "sending":
                continue
            notification.locked_at = None
            if error is None:
                notification.status = "sent"
                notification.sent_at = now
                notification.error = None
            elif not error.retryable or notification.attempts >= max_attempts:
                notification.status = "failed"
                notification.error = str(error)[:500]
            else:
                notification.status = "pending"
                notification.next_attempt_at = now + timedelta(
                    seconds=retry_delay_seconds(
                        notification.attempts,
                        base=retry_base,
                        maximum=retry_max,
                    )
                )
                notification.error = str(error)[:500]


def process_due_digests(
    session_factory: sessionmaker[Session],
    client: httpx.Client,
    *,
    api_key: str,
    from_email: str,
    app_base_url: str,
    now: datetime | None = None,
    max_attempts: int = 5,
    retry_base: float = 5,
    retry_max: float = 300,
) -> int:
    current_time = _utc_datetime(now or datetime.now(timezone.utc))
    base_url = _validate_public_base_url(app_base_url)
    attempted = 0
    for user_id in _candidate_user_ids(session_factory, current_time):
        notification_ids = _claim_user_notifications(
            session_factory,
            user_id,
            now=current_time,
            max_attempts=max_attempts,
        )
        if not notification_ids:
            continue

        attempted += 1
        try:
            with session_factory() as session:
                to_email, entries = _digest_entries(
                    session,
                    notification_ids,
                    app_base_url=base_url,
                )
            html, text = render_digest(entries)
            send_resend_email(
                client,
                api_key=api_key,
                from_email=from_email,
                to_email=to_email,
                subject=f"Sitewatch digest: {len(entries)} updates",
                html=html,
                text=text,
            )
        except EmailDeliveryError as exc:
            _finish_notifications(
                session_factory,
                notification_ids,
                now=current_time,
                max_attempts=max_attempts,
                retry_base=retry_base,
                retry_max=retry_max,
                error=exc,
            )
            _logger.warning(
                "Email digest delivery failed: user_id=%s error=%s",
                user_id,
                str(exc),
            )
        else:
            _finish_notifications(
                session_factory,
                notification_ids,
                now=current_time,
                max_attempts=max_attempts,
                retry_base=retry_base,
                retry_max=retry_max,
            )
    return attempted


def run_worker() -> None:
    api_key, from_email, app_base_url = require_email_settings(settings)
    with httpx.Client(timeout=30) as client:
        while True:
            process_due_digests(
                SessionLocal,
                client,
                api_key=api_key,
                from_email=from_email,
                app_base_url=app_base_url,
                max_attempts=settings.email_max_attempts,
                retry_base=settings.email_retry_base_seconds,
                retry_max=settings.email_retry_max_seconds,
            )
            time.sleep(settings.email_worker_poll_seconds)


def main() -> None:
    parser = argparse.ArgumentParser(description="Send Sitewatch email digests")
    parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    run_worker()


if __name__ == "__main__":
    main()
