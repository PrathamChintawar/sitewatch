from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Monitor, User


@dataclass(frozen=True)
class PlanLimits:
    max_monitors: int | None = None
    minimum_frequency_seconds: int = 60


def get_plan_limits(user: User) -> PlanLimits:
    return PlanLimits()


def enforce_monitor_count(db: Session, user: User) -> None:
    limits = get_plan_limits(user)
    if limits.max_monitors is None:
        return

    monitor_count = db.scalar(
        select(func.count())
        .select_from(Monitor)
        .where(Monitor.user_id == user.id)
    )
    if (monitor_count or 0) >= limits.max_monitors:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "monitor_limit_reached"},
        )


def enforce_minimum_frequency(user: User, frequency_seconds: int) -> None:
    limits = get_plan_limits(user)
    if frequency_seconds < limits.minimum_frequency_seconds:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "frequency_limit_exceeded"},
        )
