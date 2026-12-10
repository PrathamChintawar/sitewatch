from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from uuid import uuid4

import httpx
import jwt
import pytest
from fastapi import HTTPException
from pydantic import SecretStr

from app.api.auth import GoogleExchangeRequest, exchange_google_token
from app.core.config import Settings
from app.models import User

SECRET = "test-signing-key-that-is-not-used-outside-tests"
ISSUER = "https://auth.example.test"
AUDIENCE = "sitewatch-api"
CLIENT_ID = "sitewatch.apps.googleusercontent.test"


def _settings() -> Settings:
    return Settings(
        database_url="sqlite://",
        auth_secret=SecretStr(SECRET),
        auth_issuer=ISSUER,
        auth_audience=AUDIENCE,
        google_client_id=CLIENT_ID,
    )


def _google_response(**overrides: str) -> Mock:
    claims = {
        "aud": CLIENT_ID,
        "iss": "https://accounts.google.com",
        "email_verified": "true",
        "sub": "google-subject-123",
        "email": "user@example.test",
    }
    claims.update(overrides)
    response = Mock()
    response.json.return_value = claims
    response.raise_for_status.return_value = None
    return response


def test_google_exchange_creates_user_and_issues_api_token(monkeypatch) -> None:
    import app.api.auth as auth_api

    monkeypatch.setattr(auth_api, "settings", _settings())
    monkeypatch.setattr(auth_api.httpx, "get", lambda *args, **kwargs: _google_response())
    db = Mock()
    db.scalar.side_effect = [None, None]

    result = exchange_google_token(GoogleExchangeRequest(id_token="google-token"), db)

    created_user = db.add.call_args.args[0]
    assert isinstance(created_user, User)
    assert created_user.email == "user@example.test"
    assert created_user.google_subject == "google-subject-123"
    claims = jwt.decode(
        result.access_token,
        SECRET,
        algorithms=["HS256"],
        issuer=ISSUER,
        audience=AUDIENCE,
    )
    assert claims["sub"] == str(created_user.id)
    assert result.expires_in == 3600
    db.commit.assert_called_once()


@pytest.mark.parametrize(
    "claims",
    [
        {"aud": "another-client"},
        {"iss": "https://attacker.test"},
        {"email_verified": "false"},
    ],
)
def test_google_exchange_rejects_untrusted_google_claims(monkeypatch, claims) -> None:
    import app.api.auth as auth_api

    monkeypatch.setattr(auth_api, "settings", _settings())
    monkeypatch.setattr(
        auth_api.httpx,
        "get",
        lambda *args, **kwargs: _google_response(**claims),
    )
    db = Mock()

    with pytest.raises(HTTPException) as exc_info:
        exchange_google_token(GoogleExchangeRequest(id_token="google-token"), db)

    assert exc_info.value.status_code == 401
    db.scalar.assert_not_called()


def test_google_exchange_rejects_token_info_service_errors(monkeypatch) -> None:
    import app.api.auth as auth_api

    monkeypatch.setattr(auth_api, "settings", _settings())

    def fail_request(*args, **kwargs):
        request = httpx.Request("GET", auth_api.GOOGLE_TOKEN_INFO_URL)
        raise httpx.ConnectError("offline", request=request)

    monkeypatch.setattr(auth_api.httpx, "get", fail_request)

    with pytest.raises(HTTPException) as exc_info:
        exchange_google_token(GoogleExchangeRequest(id_token="google-token"), Mock())

    assert exc_info.value.status_code == 401
