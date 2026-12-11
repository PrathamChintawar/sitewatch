from datetime import datetime, timezone
import base64
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from playwright.sync_api import Error as PlaywrightError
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
    JobResponse,
    MonitorCreate,
    MonitorPreviewRequest,
    MonitorPreviewResponse,
    MonitorResponse,
    MonitorStatusUpdate,
    MonitorUpdate,
    PageResponse,
)
from app.core.config import settings
from app.core.database import get_db
from app.engine.jobs import enqueue_job
from app.engine.fetcher import fetch_browser
from app.engine.scheduling import scheduled_next_check_at
from app.engine.ssrf import validate_url
from app.models import Check, Monitor, Snapshot, User
from app.storage.disk import DiskStorage
from app.workers.email_worker import send_sitewatch_notice

router = APIRouter(prefix="/monitors", tags=["monitors"])


@router.post("/preview", response_model=MonitorPreviewResponse)
def preview_monitor_page(
    payload: MonitorPreviewRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> MonitorPreviewResponse:
    del current_user
    try:
        result = fetch_browser(
            payload.url,
            screenshot=True,
            javascript_enabled=payload.use_js,
            full_page_screenshot=False,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "invalid_url", "message": str(exc)},
        ) from exc
    except PlaywrightError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"message": "Could not capture this page. It may be blocked or timed out."},
        ) from exc
    if result.screenshot is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"message": "The page did not produce a screenshot."},
        )
    encoded = base64.b64encode(result.screenshot).decode("ascii")
    return MonitorPreviewResponse(
        image_data_url=f"data:image/png;base64,{encoded}",
        final_url=payload.url,
        status=result.status,
    )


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
    send_sitewatch_notice(
        email=current_user.email,
        subject="Monitor added to Sitewatch",
        title="Your page is on the watchlist",
        intro="Sitewatch has added this page and will check it on the schedule you selected.",
        details=(
            ("Page", monitor.url),
            ("Frequency", _frequency_label(monitor.frequency_seconds)),
            ("Page loading", "JavaScript enabled" if monitor.use_js else "Standard"),
        ),
        action_label="Open your watchlist",
        action_path="/dashboard",
        user_id=current_user.id,
        email_notifications_enabled=current_user.email_notifications_enabled,
    )
    return monitor


@router.get("/{monitor_id}", response_model=MonitorResponse)
def get_monitor(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Monitor:
    return _get_owned_monitor(db, current_user, monitor_id)


@router.delete("/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_monitor(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    monitor = _get_owned_monitor(db, current_user, monitor_id)
    monitor_url = monitor.url
    screenshot_keys = db.scalars(
        select(Snapshot.screenshot_key)
        .join(Check, Snapshot.check_id == Check.id)
        .where(Check.monitor_id == monitor_id, Snapshot.screenshot_key.is_not(None))
    ).all()
    db.delete(monitor)
    db.commit()
    storage = DiskStorage(Path(settings.snapshot_dir))
    for key in screenshot_keys:
        if key:
            storage.delete(key)
    send_sitewatch_notice(
        email=current_user.email,
        subject="Monitor removed from Sitewatch",
        title="Monitor deleted",
        intro="The page below has been removed from your watchlist. Sitewatch will no longer check it.",
        details=(("Page", monitor_url),),
        action_label="Open your watchlist",
        action_path="/dashboard",
        user_id=current_user.id,
        email_notifications_enabled=current_user.email_notifications_enabled,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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

    if "frequency_seconds" in updates or "url" in updates:
        updates["next_check_at"] = datetime.now(timezone.utc)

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
    if monitor.status != "active" and payload.status == "active":
        updates["next_check_at"] = datetime.now(timezone.utc)
    return _update_owned_monitor(db, current_user, monitor_id, updates)


@router.post(
    "/{monitor_id}/check-now",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def check_monitor_now(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> JobResponse:
    monitor = _get_owned_monitor(db, current_user, monitor_id)
    if monitor.status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "monitor_not_active"},
        )

    now = datetime.now(timezone.utc)
    next_check_at = scheduled_next_check_at(
        monitor.frequency_seconds,
        now=now,
    )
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
                detail={"code": "monitor_not_active"},
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "check_not_scheduled"},
        )

    job = enqueue_job(db, monitor, run_at=now)
    db.commit()
    db.refresh(job)
    return JobResponse.model_validate(job)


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


def _frequency_label(seconds: int) -> str:
    units = ((86400, "day"), (3600, "hour"), (60, "minute"))
    for unit_seconds, unit_name in units:
        if seconds % unit_seconds == 0:
            count = seconds // unit_seconds
            return f"Every {count} {unit_name}{'' if count == 1 else 's'}"
    return f"Every {seconds} seconds"


def _get_owned_monitor(db: Session, user: User, monitor_id: UUID) -> Monitor:
    monitor = db.scalar(monitor_for_user(user.id, monitor_id))
    if monitor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found",
        )
    return monitor
