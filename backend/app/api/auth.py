from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import uuid4

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models import User

router = APIRouter(prefix="/auth", tags=["auth"])
GOOGLE_TOKEN_INFO_URL = "https://oauth2.googleapis.com/tokeninfo"


class GoogleExchangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_token: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


@router.post("/google", response_model=TokenResponse)
def exchange_google_token(
    payload: GoogleExchangeRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    secret = settings.auth_secret.get_secret_value() if settings.auth_secret else ""
    if not all(
        value and value.strip()
        for value in (
            secret,
            settings.auth_issuer,
            settings.auth_audience,
            settings.google_client_id,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google authentication is not configured",
        )

    try:
        response = httpx.get(
            GOOGLE_TOKEN_INFO_URL,
            params={"id_token": payload.id_token},
            timeout=5.0,
        )
        response.raise_for_status()
        claims = response.json()
    except (httpx.HTTPError, ValueError):
        raise _invalid_google_token() from None

    if (
        not isinstance(claims, dict)
        or claims.get("aud") != settings.google_client_id
        or claims.get("iss") not in {"accounts.google.com", "https://accounts.google.com"}
        or claims.get("email_verified") != "true"
        or not isinstance(claims.get("sub"), str)
        or not isinstance(claims.get("email"), str)
    ):
        raise _invalid_google_token()

    subject = claims["sub"]
    email = claims["email"].strip().casefold()
    if not email:
        raise _invalid_google_token()

    user = db.scalar(select(User).where(User.google_subject == subject))
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(id=uuid4(), email=email, google_subject=subject)
            db.add(user)
        else:
            user.google_subject = subject
        db.commit()
        db.refresh(user)

    now = datetime.now(timezone.utc)
    access_token = jwt.encode(
        {
            "sub": str(user.id),
            "iat": now,
            "exp": now + timedelta(seconds=settings.auth_token_ttl_seconds),
            "iss": settings.auth_issuer,
            "aud": settings.auth_audience,
        },
        secret,
        algorithm="HS256",
    )
    return TokenResponse(
        access_token=access_token,
        expires_in=settings.auth_token_ttl_seconds,
    )


def _invalid_google_token() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid Google identity token",
        headers={"WWW-Authenticate": "Bearer"},
    )
