from typing import Annotated
from pathlib import Path
from uuid import UUID
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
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
    ScreenshotMetadataResponse,
)
from app.core.config import settings
from app.core.database import get_db
from app.engine.pipeline import _decode_snapshot
from app.models import ChangeEvent, Check, Monitor, Snapshot, User
from app.storage.disk import DiskStorage

router = APIRouter(prefix="/monitors/{monitor_id}", tags=["history"])


@router.get("/screenshot/metadata", response_model=ScreenshotMetadataResponse)
def get_screenshot_metadata(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[str, object]:
    _require_owned_monitor(db, current_user, monitor_id)
    snapshot = _latest_screenshot_snapshot(db, monitor_id)
    if snapshot is None or snapshot.screenshot_key is None:
        return {"available": False, "captured_at": None, "regions": []}
    try:
        stored = _decode_snapshot(snapshot.content)
    except ValueError:
        return {"available": False, "captured_at": snapshot.check.started_at, "regions": []}
    available = snapshot.screenshot_key is not None and DiskStorage(Path(settings.snapshot_dir)).load(snapshot.screenshot_key) is not None
    return {"available": available, "captured_at": snapshot.check.started_at, "regions": stored.mask_regions}


@router.get("/screenshot")
def get_screenshot(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    _require_owned_monitor(db, current_user, monitor_id)
    snapshot = _latest_screenshot_snapshot(db, monitor_id)
    if snapshot is None or snapshot.screenshot_key is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Screenshot not available")
    image = DiskStorage(Path(settings.snapshot_dir)).load(snapshot.screenshot_key)
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Screenshot not available")
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "private, no-store"})


@router.get("/checks/{check_id}/screenshot")
def get_check_screenshot(
    monitor_id: UUID,
    check_id: UUID,
    version: Literal["current", "previous"],
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    _require_owned_monitor(db, current_user, monitor_id)
    current = db.scalar(
        select(Check).where(Check.id == check_id, Check.monitor_id == monitor_id, Check.status == "succeeded")
    )
    if current is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Check not found")

    selected = current
    if version == "previous":
        selected = db.scalar(
            select(Check)
            .where(
                Check.monitor_id == monitor_id,
                Check.status == "succeeded",
                (Check.started_at < current.started_at)
                | ((Check.started_at == current.started_at) & (Check.id < current.id)),
            )
            .order_by(Check.started_at.desc(), Check.id.desc())
            .limit(1)
        )
    snapshot = db.scalar(select(Snapshot).where(Snapshot.check_id == selected.id)) if selected else None
    image = DiskStorage(Path(settings.snapshot_dir)).load(snapshot.screenshot_key) if snapshot and snapshot.screenshot_key else None
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Screenshot not available")
    return Response(content=image, media_type="image/png", headers={"Cache-Control": "private, no-store"})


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


def _latest_screenshot_snapshot(db: Session, monitor_id: UUID) -> Snapshot | None:
    return db.scalar(
        select(Snapshot)
        .join(Check, Snapshot.check_id == Check.id)
        .where(Check.monitor_id == monitor_id, Check.status == "succeeded")
        .order_by(Check.started_at.desc(), Check.id.desc())
        .limit(1)
    )
