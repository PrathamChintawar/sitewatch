from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import DomainRateLimit


def normalize_hostname(hostname: str) -> str:
    try:
        normalized = hostname.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValueError("URL must contain a valid hostname") from exc
    if not normalized or len(normalized) > 253:
        raise ValueError("URL must contain a valid hostname")
    return normalized


def reserve_host_slot(
    hostname: str,
    *,
    min_delay_seconds: float | None = None,
    now: datetime | None = None,
    session_factory: sessionmaker[Session] = SessionLocal,
) -> float:
    normalized = normalize_hostname(hostname)
    min_delay = (
        settings.domain_min_delay_seconds
        if min_delay_seconds is None
        else min_delay_seconds
    )
    if min_delay <= 0:
        raise ValueError("minimum host delay must be greater than zero")
    if now is not None and now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")

    with session_factory.begin() as session:
        initial_time = now or session.scalar(select(func.now()))
        session.execute(
            insert(DomainRateLimit)
            .values(hostname=normalized, next_allowed_at=initial_time)
            .on_conflict_do_nothing(index_elements=[DomainRateLimit.hostname])
        )
        reservation = session.scalar(
            select(DomainRateLimit)
            .where(DomainRateLimit.hostname == normalized)
            .with_for_update()
        )
        if reservation is None:
            raise RuntimeError("Could not reserve a host rate-limit slot")

        current_time = now or session.scalar(select(func.now()))
        scheduled_time = max(current_time, reservation.next_allowed_at)
        reservation.next_allowed_at = scheduled_time + timedelta(
            seconds=min_delay
        )
        wait_seconds = max(0.0, (scheduled_time - current_time).total_seconds())

    return wait_seconds


def wait_for_url_slot(url: str) -> None:
    hostname = urlsplit(url).hostname
    if hostname is None:
        raise ValueError("URL must contain a hostname")
    wait_seconds = reserve_host_slot(hostname)
    if wait_seconds > 0:
        time.sleep(wait_seconds)
