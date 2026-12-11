from __future__ import annotations

import argparse
import logging
import re
import smtplib
import ssl
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any
from urllib.parse import quote, urlsplit
from uuid import UUID

import jwt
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
from app.workers.email_templates import render_digest, render_transactional_email

_DAILY_SEND_CAP = 5
_SENDING_LOCK_TIMEOUT = timedelta(minutes=5)
_logger = logging.getLogger(__name__)
_EMAIL_ADDRESS_LINEBREAK = re.compile(r"[\r\n]")


class EmailDeliveryError(RuntimeError):
    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class SMTPSettings:
    host: str
    port: int
    username: str | None
    password: str | None = field(repr=False)
    from_email: str
    use_ssl: bool
    starttls: bool
    app_base_url: str | None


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


def require_email_settings(
    config: Settings,
    *,
    require_base_url: bool = True,
) -> SMTPSettings:
    host = (config.smtp_host or "").strip()
    username = (config.smtp_username or "").strip() or None
    password = config.smtp_password.get_secret_value() if config.smtp_password else None
    from_email = (config.smtp_from_email or "").strip()
    base_url = (config.app_base_url or "").strip()
    if not host or _EMAIL_ADDRESS_LINEBREAK.search(host):
        raise RuntimeError("SMTP_HOST is required by the email sender")
    if not from_email or _EMAIL_ADDRESS_LINEBREAK.search(from_email):
        raise RuntimeError("SMTP_FROM_EMAIL is required by the email sender")
    if username and _EMAIL_ADDRESS_LINEBREAK.search(username):
        raise RuntimeError("SMTP_USERNAME may not contain line breaks")
    if bool(username) != bool(password):
        raise RuntimeError("Set both SMTP_USERNAME and SMTP_PASSWORD, or neither")
    if username and not (config.smtp_use_ssl or config.smtp_starttls):
        raise RuntimeError("SMTP authentication requires SSL or STARTTLS")
    if config.smtp_use_ssl and config.smtp_starttls:
        raise RuntimeError("Use SMTP_USE_SSL or SMTP_STARTTLS, not both")
    if require_base_url and not base_url:
        raise RuntimeError("APP_BASE_URL is required by the email worker")
    validated_base_url = _validate_public_base_url(base_url) if base_url else None
    return SMTPSettings(
        host=host,
        port=config.smtp_port,
        username=username,
        password=password,
        from_email=from_email,
        use_ssl=config.smtp_use_ssl,
        starttls=config.smtp_starttls,
        app_base_url=validated_base_url,
    )


def send_smtp_email(
    *,
    smtp: SMTPSettings,
    to_email: str,
    subject: str,
    html: str,
    text: str,
) -> None:
    message = EmailMessage()
    message["From"] = smtp.from_email
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(text)
    message.add_alternative(html, subtype="html")
    try:
        smtp_class = smtplib.SMTP_SSL if smtp.use_ssl else smtplib.SMTP
        kwargs: dict[str, Any] = {"timeout": 10}
        if smtp.use_ssl:
            kwargs["context"] = ssl.create_default_context()
        with smtp_class(smtp.host, smtp.port, **kwargs) as server:
            server.ehlo()
            if smtp.starttls:
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
            if smtp.username and smtp.password:
                server.login(smtp.username, smtp.password)
            refused = server.send_message(message)
            if refused:
                codes = [int(result[0]) for result in refused.values()]
                retryable = any(400 <= code < 500 for code in codes)
                raise EmailDeliveryError(
                    f"SMTP refused recipient with code {codes[0]}",
                    retryable=retryable,
                )
    except EmailDeliveryError:
        raise
    except smtplib.SMTPResponseException as exc:
        raise EmailDeliveryError(
            f"SMTP returned code {exc.smtp_code}",
            retryable=400 <= exc.smtp_code < 500,
        ) from exc
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        raise EmailDeliveryError(
            f"SMTP delivery failed: {type(exc).__name__}",
            retryable=True,
        ) from exc


def send_welcome_email(email: str, user_id: UUID | None = None) -> bool:
    base_url = (settings.app_base_url or "").rstrip("/")
    html, text = render_transactional_email(
        title="Welcome to Sitewatch",
        intro="Your account is ready. Add a page to your watchlist and we’ll keep an eye on meaningful changes for you.",
        details=(("Your workspace", "Private to your account"),),
        action_label="Open your watchlist",
        action_url=f"{base_url}/dashboard" if base_url else None,
        unsubscribe_url=create_unsubscribe_url(user_id) if user_id else None,
    )
    return send_account_email(
        email=email,
        subject="Welcome to Sitewatch",
        html=html,
        text=text,
    )


def send_password_reset_email(email: str, token: str) -> bool:
    base_url = (settings.app_base_url or "").rstrip("/")
    if not base_url:
        _logger.warning("Password reset email skipped: APP_BASE_URL is required")
        return False
    reset_url = f"{base_url}/reset-password#token={quote(token, safe='')}"
    html, text = render_transactional_email(
        title="Reset your Sitewatch password",
        intro="We received a request to reset the password for your account. This link expires in one hour and can be used to set a new password.",
        action_label="Set a new password",
        action_url=reset_url,
    )
    return send_account_email(
        email=email,
        subject="Reset your Sitewatch password",
        html=html,
        text=text,
    )


def send_password_changed_email(email: str) -> bool:
    base_url = (settings.app_base_url or "").rstrip("/")
    html, text = render_transactional_email(
        title="Your password was changed",
        intro="The password for your Sitewatch account was changed successfully. If you did not make this change, reset your password now and contact support.",
        action_label="Reset password",
        action_url=f"{base_url}/forgot-password" if base_url else None,
    )
    return send_account_email(
        email=email,
        subject="Your Sitewatch password was changed",
        html=html,
        text=text,
    )


def send_account_email(
    *,
    email: str,
    subject: str,
    html: str,
    text: str,
) -> bool:
    try:
        smtp = require_email_settings(settings, require_base_url=False)
    except RuntimeError as exc:
        _logger.warning("Email skipped: %s", str(exc))
        return False
    try:
        send_smtp_email(
            smtp=smtp,
            to_email=email,
            subject=subject,
            html=html,
            text=text,
        )
    except EmailDeliveryError as exc:
        _logger.warning("Could not send account email: %s", type(exc).__name__)
        return False
    return True


def send_sitewatch_notice(
    *,
    email: str,
    subject: str,
    title: str,
    intro: str,
    details: tuple[tuple[str, str], ...] = (),
    action_label: str | None = None,
    action_path: str | None = None,
    user_id: UUID | None = None,
    email_notifications_enabled: bool = True,
) -> bool:
    if not email_notifications_enabled:
        return False
    base_url = (settings.app_base_url or "").rstrip("/")
    action_url = f"{base_url}{action_path}" if base_url and action_path else None
    unsubscribe_url = create_unsubscribe_url(user_id) if user_id else None
    html, text = render_transactional_email(
        title=title,
        intro=intro,
        details=details,
        action_label=action_label,
        action_url=action_url,
        unsubscribe_url=unsubscribe_url,
    )
    return send_account_email(email=email, subject=subject, html=html, text=text)


def create_unsubscribe_url(user_id: UUID) -> str | None:
    secret = settings.auth_secret.get_secret_value() if settings.auth_secret else ""
    if not secret.strip():
        return None
    token = jwt.encode(
        {"sub": str(user_id), "purpose": "email_unsubscribe"},
        secret,
        algorithm="HS256",
    )
    return f"{settings.api_base_url.rstrip('/')}/users/me/unsubscribe?token={quote(token, safe='')}"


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
            User.email_notifications_enabled.is_(True),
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
            if not user.email_notifications_enabled:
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
                notification_type = notification.payload.get("type")
                category_enabled = (
                    user.change_alerts_enabled
                    if notification_type == "change_event"
                    else user.status_alerts_enabled
                    if notification_type == "monitor_status_changed"
                    else False
                )
                if not category_enabled:
                    notification.status = "failed"
                    notification.locked_at = None
                    notification.error = "Email alert category disabled"
                    continue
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
    *,
    smtp: SMTPSettings,
    now: datetime | None = None,
    max_attempts: int = 5,
    retry_base: float = 5,
    retry_max: float = 300,
) -> int:
    current_time = _utc_datetime(now or datetime.now(timezone.utc))
    if not smtp.app_base_url:
        raise ValueError("APP_BASE_URL is required to generate digest links")
    base_url = smtp.app_base_url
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
            html, text = render_digest(
                entries,
                unsubscribe_url=create_unsubscribe_url(user_id),
            )
            send_smtp_email(
                smtp=smtp,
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
    smtp = require_email_settings(settings)
    while True:
        process_due_digests(
            SessionLocal,
            smtp=smtp,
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
