from datetime import datetime, timedelta, timezone
import hmac
import re
from typing import Annotated
from uuid import UUID, uuid4

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.passwords import hash_password, password_version, validate_password, verify_password
from app.models import User
from app.workers.email_worker import send_password_changed_email, send_password_reset_email, send_welcome_email

router = APIRouter(prefix="/auth", tags=["auth"])
GOOGLE_TOKEN_INFO_URL = "https://oauth2.googleapis.com/tokeninfo"


class GoogleExchangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_token: str = Field(min_length=1)


class PasswordCredentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)


class PasswordSignup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        error = validate_password(value)
        if error:
            raise ValueError(error)
        return value

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Enter your name")
        return name


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class PasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if not _valid_email(normalized):
            raise ValueError("Enter a valid email address")
        return normalized


class PasswordResetConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        error = validate_password(value)
        if error:
            raise ValueError(error)
        return value


class PasswordResetRequestResponse(BaseModel):
    message: str


class PasswordResetConfirmResponse(BaseModel):
    message: str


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
    name = claims.get("name") if isinstance(claims.get("name"), str) else None
    name = name.strip()[:100] if name else None
    if not email:
        raise _invalid_google_token()

    user = db.scalar(select(User).where(User.google_subject == subject))
    created = False
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(id=uuid4(), email=email, name=name, google_subject=subject)
            db.add(user)
            created = True
        else:
            user.google_subject = subject
        db.commit()
        db.refresh(user)

    if name and not user.name:
        user.name = name
        db.commit()
        db.refresh(user)

    if created:
        send_welcome_email(user.email, user.id)
    return _token_response(user)


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup_with_password(
    payload: PasswordSignup,
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    email = payload.email.strip().casefold()
    if not _valid_email(email):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Enter a valid email address")
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")
    user = User(
        email=email,
        name=payload.name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    send_welcome_email(user.email, user.id)
    return _token_response(user)


@router.post("/login", response_model=TokenResponse)
def login_with_password(
    payload: PasswordCredentials,
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    email = payload.email.strip().casefold()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or user.password_hash is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email or password is incorrect")
    return _token_response(user)


@router.post("/password-reset/request", response_model=PasswordResetRequestResponse, status_code=status.HTTP_202_ACCEPTED)
def request_password_reset(
    payload: PasswordResetRequest,
    db: Annotated[Session, Depends(get_db)],
) -> PasswordResetRequestResponse:
    message = "Password reset link successfully sent."
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account exists for this email address.",
        )
    secret = settings.auth_secret.get_secret_value() if settings.auth_secret else ""
    if secret.strip():
        now = datetime.now(timezone.utc)
        token = jwt.encode(
            {
                "sub": str(user.id),
                "iat": now,
                "exp": now + timedelta(hours=1),
                "purpose": "password_reset",
                "ver": password_version(user.password_hash, secret),
            },
            secret,
            algorithm="HS256",
        )
        send_password_reset_email(user.email, token)
    return PasswordResetRequestResponse(message=message)


@router.post("/password-reset/confirm", response_model=PasswordResetConfirmResponse)
def confirm_password_reset(
    payload: PasswordResetConfirm,
    db: Annotated[Session, Depends(get_db)],
) -> PasswordResetConfirmResponse:
    secret = settings.auth_secret.get_secret_value() if settings.auth_secret else ""
    if not secret.strip():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Authentication is not configured")
    try:
        claims = jwt.decode(
            payload.token,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp", "purpose", "ver"]},
        )
        if claims.get("purpose") != "password_reset" or not isinstance(claims.get("sub"), str) or not isinstance(claims.get("ver"), str):
            raise ValueError("Invalid reset token")
        user_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This password reset link is invalid or has expired.") from None
    user = db.get(User, user_id)
    if user is None or not hmac.compare_digest(claims["ver"], password_version(user.password_hash, secret)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This password reset link is invalid or has expired.")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    send_password_changed_email(user.email)
    return PasswordResetConfirmResponse(message="Your password has been reset. You can now log in.")


def _token_response(user: User) -> TokenResponse:
    secret = settings.auth_secret.get_secret_value() if settings.auth_secret else ""
    if not all(value and value.strip() for value in (secret, settings.auth_issuer, settings.auth_audience)):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Authentication is not configured")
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


def _valid_email(email: str) -> bool:
    return len(email) <= 320 and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) is not None


def _invalid_google_token() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid Google identity token",
        headers={"WWW-Authenticate": "Bearer"},
    )
