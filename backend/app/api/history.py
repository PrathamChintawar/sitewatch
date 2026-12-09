from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.ownership import (
    change_events_for_user,
    checks_for_user,
    monitor_for_user,
)
from app.api.pagination import (
    Pagination,
    apply_pagination,
    get_pagination,
    page_response,
)
from app.api.schemas import (
    ChangeEventResponse,
    CheckResponse,
    PageResponse,
)
from app.core.database import get_db
from app.models import ChangeEvent, Check, Monitor, User

router = APIRouter(prefix="/monitors/{monitor_id}", tags=["history"])


@router.get("/checks", response_model=PageResponse[CheckResponse])
def list_check_history(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: Annotated[Pagination, Depends(get_pagination)],
) -> dict[str, object]:
    _require_owned_monitor(db, current_user, monitor_id)
    statement = checks_for_user(current_user.id, monitor_id).order_by(
        Check.started_at.desc(),
        Check.id.desc(),
    )
    total = db.scalar(
        select(func.count())
        .select_from(Check)
        .join(Monitor, Check.monitor_id == Monitor.id)
        .where(
            Monitor.user_id == current_user.id,
            Monitor.id == monitor_id,
        )
    ) or 0
    items = db.scalars(apply_pagination(statement, page)).all()
    return page_response(items, total, page)


@router.get("/change-events", response_model=PageResponse[ChangeEventResponse])
def list_change_events(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: Annotated[Pagination, Depends(get_pagination)],
) -> dict[str, object]:
    _require_owned_monitor(db, current_user, monitor_id)
    statement = (
        change_events_for_user(current_user.id, monitor_id)
        .join(Check, ChangeEvent.check_id == Check.id)
        .order_by(Check.started_at.desc(), ChangeEvent.id.desc())
    )
    total = db.scalar(
        select(func.count())
        .select_from(ChangeEvent)
        .join(Monitor, ChangeEvent.monitor_id == Monitor.id)
        .join(Check, ChangeEvent.check_id == Check.id)
        .where(
            Monitor.user_id == current_user.id,
            Monitor.id == monitor_id,
        )
    ) or 0
    items = db.scalars(apply_pagination(statement, page)).all()
    return page_response(items, total, page)


def _require_owned_monitor(db: Session, user: User, monitor_id: UUID) -> None:
    if db.scalar(monitor_for_user(user.id, monitor_id)) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found",
        )
