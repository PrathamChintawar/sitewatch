from typing import Annotated

from pathlib import Path

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.schemas import (
    NotificationPreferencesResponse,
    NotificationPreferencesUpdate,
)
from app.core.config import settings
from app.core.database import get_db
from app.models import Check, Monitor, Snapshot, User
from app.storage.disk import DiskStorage

router = APIRouter(prefix="/users/me", tags=["notification-preferences"])


@router.get(
    "/notification-preferences",
    response_model=NotificationPreferencesResponse,
)
def get_notification_preferences(
    current_user: Annotated[User, Depends(get_current_user)],
) -> NotificationPreferencesResponse:
    return NotificationPreferencesResponse(
        digest_cadence=current_user.email_digest_cadence,
    )


@router.patch(
    "/notification-preferences",
    response_model=NotificationPreferencesResponse,
)
def update_notification_preferences(
    preferences: NotificationPreferencesUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> NotificationPreferencesResponse:
    current_user.email_digest_cadence = preferences.digest_cadence
    db.commit()
    db.refresh(current_user)
    return NotificationPreferencesResponse(
        digest_cadence=current_user.email_digest_cadence,
    )


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    screenshot_keys = db.scalars(
        select(Snapshot.screenshot_key)
        .join(Check, Snapshot.check_id == Check.id)
        .join(Monitor, Check.monitor_id == Monitor.id)
        .where(Monitor.user_id == current_user.id, Snapshot.screenshot_key.is_not(None))
    ).all()
    db.delete(current_user)
    db.commit()
    storage = DiskStorage(Path(settings.snapshot_dir))
    for key in screenshot_keys:
        if key:
            storage.delete(key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
