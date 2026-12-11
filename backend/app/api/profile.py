import base64
import binascii
from io import BytesIO
from hashlib import sha256
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.schemas import AvatarUpload, UserProfileResponse, UserProfileUpdate, UserThemePreferenceUpdate
from app.core.database import get_db
from app.core.passwords import hash_password, validate_password, verify_password
from app.models import User
from app.workers.email_worker import send_password_changed_email

router = APIRouter(prefix="/users/me", tags=["profile"])
MAX_AVATAR_SIZE = 1_000_000


def profile_response(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        name=user.name,
        email=user.email,
        created_at=user.created_at,
        avatar_url=(
            f"/api/profile/avatar?v={sha256(user.avatar_data).hexdigest()[:12]}"
            if user.avatar_data
            else None
        ),
        theme_preference=user.theme_preference,
    )


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str | None = Field(default=None, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        error = validate_password(value)
        if error:
            raise ValueError(error)
        return value


class PasswordChangeResponse(BaseModel):
    message: str


@router.get("/profile", response_model=UserProfileResponse)
def get_profile(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserProfileResponse:
    return profile_response(current_user)


@router.patch("/profile", response_model=UserProfileResponse)
def update_profile(
    payload: UserProfileUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserProfileResponse:
    current_user.name = payload.name
    db.commit()
    db.refresh(current_user)
    return profile_response(current_user)


@router.patch("/profile/theme", response_model=UserProfileResponse)
def update_theme_preference(
    payload: UserThemePreferenceUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserProfileResponse:
    current_user.theme_preference = payload.theme_preference
    db.commit()
    db.refresh(current_user)
    return profile_response(current_user)


@router.put("/avatar", status_code=status.HTTP_204_NO_CONTENT)
async def upload_avatar(
    payload: AvatarUpload,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    try:
        data = base64.b64decode(payload.data, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="The uploaded image data is invalid.") from None
    if not data:
        raise HTTPException(status_code=400, detail="Choose an image to upload.")
    if len(data) > MAX_AVATAR_SIZE:
        raise HTTPException(status_code=413, detail="The profile image must be 1 MB or smaller.")

    try:
        with Image.open(BytesIO(data)) as image:
            if image.format not in {"JPEG", "PNG", "GIF", "WEBP"}:
                raise HTTPException(status_code=415, detail="Upload a PNG, JPEG, GIF, or WebP image.")
            expected_type = {
                "JPEG": "image/jpeg",
                "PNG": "image/png",
                "GIF": "image/gif",
                "WEBP": "image/webp",
            }[image.format]
            if payload.content_type != expected_type:
                raise HTTPException(status_code=400, detail="The uploaded file does not match its image type.")
            if image.width > 8_000 or image.height > 8_000:
                raise HTTPException(status_code=400, detail="The image dimensions must be 8000 pixels or smaller.")
            image.seek(0)
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
            image.thumbnail((512, 512), Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, format="WEBP", quality=85, method=6)
            data = output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid image.") from None

    current_user.avatar_data = data
    current_user.avatar_content_type = "image/webp"
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/avatar", include_in_schema=False)
def get_avatar(
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    if not current_user.avatar_data or current_user.avatar_content_type != "image/webp":
        raise HTTPException(status_code=404, detail="No profile image has been uploaded.")
    return Response(
        content=current_user.avatar_data,
        media_type=current_user.avatar_content_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/avatar", status_code=status.HTTP_204_NO_CONTENT)
def delete_avatar(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    current_user.avatar_data = None
    current_user.avatar_content_type = None
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/password", response_model=PasswordChangeResponse)
def change_password(
    payload: PasswordChangeRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> PasswordChangeResponse:
    if current_user.password_hash is not None:
        if not payload.current_password or not verify_password(payload.current_password, current_user.password_hash):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    send_password_changed_email(current_user.email)
    return PasswordChangeResponse(message="Password updated successfully.")
