from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.schemas import (
    NotificationPreferencesResponse,
    NotificationPreferencesUpdate,
)
from app.core.database import get_db
from app.models import User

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
