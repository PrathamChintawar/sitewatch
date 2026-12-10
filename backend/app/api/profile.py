from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.schemas import UserProfileResponse, UserProfileUpdate
from app.core.database import get_db
from app.models import User

router = APIRouter(prefix="/users/me/profile", tags=["profile"])


@router.get("", response_model=UserProfileResponse)
def get_profile(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    return current_user


@router.patch("", response_model=UserProfileResponse)
def update_profile(
    payload: UserProfileUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    current_user.name = payload.name
    db.commit()
    db.refresh(current_user)
    return current_user
