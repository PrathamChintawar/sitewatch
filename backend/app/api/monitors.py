from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api import plan_limits
from app.api.dependencies import get_current_user
from app.api.ownership import checks_for_user, monitor_for_user, monitors_for_user
from app.api.pagination import (
    Pagination,
    apply_pagination,
    get_pagination,
    page_response,
)
from app.api.schemas import (
    CheckNowResponse,
    MonitorCreate,
    MonitorResponse,
    MonitorStatusUpdate,
    MonitorUpdate,
    PageResponse,
)
from app.core.database import get_db
from app.engine.worker import CheckWorkerError, run_check_subprocess
from app.engine.ssrf import validate_url
from app.models import Check, Monitor, User

router = APIRouter(prefix="/monitors", tags=["monitors"])


@router.get("", response_model=PageResponse[MonitorResponse])
def list_monitors(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: Annotated[Pagination, Depends(get_pagination)],
) -> dict[str, object]:
    statement = monitors_for_user(current_user.id).order_by(Monitor.id.asc())
    total = db.scalar(
        select(func.count())
        .select_from(Monitor)
        .where(Monitor.user_id == current_user.id)
    ) or 0
    items = db.scalars(apply_pagination(statement, page)).all()
    return page_response(items, total, page)


@router.post(
    "",
    response_model=MonitorResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_monitor(
    payload: MonitorCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Monitor:
    _validate_monitor_url(payload.url)
    plan_limits.enforce_monitor_count(db, current_user)
    plan_limits.enforce_minimum_frequency(
        current_user,
        payload.frequency_seconds,
    )
    monitor = Monitor(
        user_id=current_user.id,
        url=payload.url,
        css_selector=payload.css_selector,
        frequency_seconds=payload.frequency_seconds,
        use_js=payload.use_js,
        status="active",
        next_check_at=datetime.now(timezone.utc),
    )
    db.add(monitor)
    db.commit()
    return monitor


@router.get("/{monitor_id}", response_model=MonitorResponse)
def get_monitor(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Monitor:
    return _get_owned_monitor(db, current_user, monitor_id)


@router.patch("/{monitor_id}", response_model=MonitorResponse)
def update_monitor(
    monitor_id: UUID,
    payload: MonitorUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Monitor:
    _get_owned_monitor(db, current_user, monitor_id)
    if payload.url is not None:
        _validate_monitor_url(payload.url)
    if payload.frequency_seconds is not None:
        plan_limits.enforce_minimum_frequency(
            current_user,
            payload.frequency_seconds,
        )

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one monitor field must be provided",
        )

    return _update_owned_monitor(db, current_user, monitor_id, updates)


@router.patch("/{monitor_id}/status", response_model=MonitorResponse)
def update_monitor_status(
    monitor_id: UUID,
    payload: MonitorStatusUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Monitor:
    monitor = _get_owned_monitor(db, current_user, monitor_id)
    updates: dict[str, object] = {"status": payload.status}
    if monitor.status == "paused" and payload.status == "active":
        updates["next_check_at"] = datetime.now(timezone.utc)
    return _update_owned_monitor(db, current_user, monitor_id, updates)


@router.post(
    "/{monitor_id}/check-now",
    response_model=CheckNowResponse,
)
def check_monitor_now(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> CheckNowResponse:
    monitor = _get_owned_monitor(db, current_user, monitor_id)
    if monitor.status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "monitor_paused"},
        )

    next_check_at = datetime.now(timezone.utc)
    result = db.execute(
        update(Monitor)
        .where(
            Monitor.id == monitor_id,
            Monitor.user_id == current_user.id,
            Monitor.status == "active",
        )
        .values(next_check_at=next_check_at)
    )
    if result.rowcount == 0:
        db.rollback()
        monitor = _get_owned_monitor(db, current_user, monitor_id)
        if monitor.status != "active":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "monitor_paused"},
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "check_not_scheduled"},
        )

    db.commit()
    try:
        check_id = run_check_subprocess(monitor_id)
    except CheckWorkerError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "check_worker_failed"},
        ) from exc

    check = db.scalar(
        checks_for_user(current_user.id, monitor_id).where(Check.id == check_id)
    )
    if check is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "check_result_missing"},
        )
    return CheckNowResponse.model_validate(check)


def _update_owned_monitor(
    db: Session,
    user: User,
    monitor_id: UUID,
    updates: dict[str, object],
) -> Monitor:
    result = db.execute(
        update(Monitor)
        .where(
            Monitor.id == monitor_id,
            Monitor.user_id == user.id,
        )
        .values(**updates)
    )
    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found",
        )
    db.commit()
    updated_monitor = db.scalar(
        monitor_for_user(user.id, monitor_id).execution_options(
            populate_existing=True
        )
    )
    if updated_monitor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found",
        )
    return updated_monitor


def _validate_monitor_url(url: str) -> None:
    try:
        validate_url(url)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "invalid_url", "message": str(exc)},
        ) from exc


def _get_owned_monitor(db: Session, user: User, monitor_id: UUID) -> Monitor:
    monitor = db.scalar(monitor_for_user(user.id, monitor_id))
    if monitor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found",
        )
    return monitor
