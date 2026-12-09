from datetime import datetime, timedelta, timezone
from uuid import uuid4
from unittest.mock import Mock

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import SecretStr

from app.api.dependencies import get_current_user
from app.core.config import Settings
from app.models import User

SECRET = "test-signing-key-that-is-not-used-outside-tests"
ISSUER = "https://auth.example.test"
AUDIENCE = "sitewatch-api"


def _credentials(user_id: str, **claims: object) -> HTTPAuthorizationCredentials:
    payload: dict[str, object] = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "iss": ISSUER,
        "aud": AUDIENCE,
    }
    payload.update(claims)
    token = jwt.encode(payload, SECRET, algorithm="HS256")
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def _settings() -> Settings:
    return Settings(
        database_url="sqlite://",
        auth_secret=SecretStr(SECRET),
        auth_issuer=ISSUER,
        auth_audience=AUDIENCE,
    )


def test_current_user_accepts_valid_token_and_resolves_sub(monkeypatch) -> None:
    import app.api.dependencies as dependencies

    user = User(id=uuid4(), email="user@example.test")
    db = Mock()
    db.scalar.return_value = user
    monkeypatch.setattr(dependencies, "settings", _settings())

    result = get_current_user(
        _credentials(str(user.id)),
        db,
    )

    assert result is user
    db.scalar.assert_called_once()


@pytest.mark.parametrize(
    "claims",
    [
        {"exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        {"iss": "https://wrong.example.test"},
        {"aud": "wrong-audience"},
        {"exp": None},
        {"sub": None},
    ],
)
def test_current_user_rejects_invalid_claims(monkeypatch, claims) -> None:
    import app.api.dependencies as dependencies

    monkeypatch.setattr(dependencies, "settings", _settings())
    db = Mock()

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(_credentials(str(uuid4()), **claims), db)

    assert exc_info.value.status_code == 401
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}
    assert exc_info.value.detail == "Invalid or missing bearer token"
    db.scalar.assert_not_called()


def test_current_user_rejects_unknown_user(monkeypatch) -> None:
    import app.api.dependencies as dependencies

    monkeypatch.setattr(dependencies, "settings", _settings())
    db = Mock()
    db.scalar.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(_credentials(str(uuid4())), db)

    assert exc_info.value.status_code == 401
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}


def test_current_user_returns_503_when_auth_configuration_is_missing(
    monkeypatch,
) -> None:
    import app.api.dependencies as dependencies

    monkeypatch.setattr(
        dependencies,
        "settings",
        Settings(database_url="sqlite://"),
    )

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(None, Mock())

    assert exc_info.value.status_code == 503


def test_current_user_returns_503_when_auth_configuration_is_blank(
    monkeypatch,
) -> None:
    import app.api.dependencies as dependencies

    monkeypatch.setattr(
        dependencies,
        "settings",
        Settings(
            database_url="sqlite://",
            auth_secret=SecretStr(""),
            auth_issuer=ISSUER,
            auth_audience=AUDIENCE,
        ),
    )

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(None, Mock())

    assert exc_info.value.status_code == 503
