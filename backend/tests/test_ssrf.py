import socket

import httpx
import pytest

from app.engine.fetcher import _fetch_http
from app.engine.ssrf import validate_url


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.1.2.3",
        "192.168.1.20",
        "169.254.169.254",
    ],
)
def test_validate_url_rejects_non_public_ip_addresses(address: str) -> None:
    with pytest.raises(ValueError, match="non-public"):
        validate_url(f"http://{address}/")


def test_validate_url_rejects_localhost(monkeypatch: pytest.MonkeyPatch) -> None:
    def resolve_localhost(*args: object, **kwargs: object) -> list[tuple]:
        return [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("127.0.0.1", 80),
            )
        ]

    monkeypatch.setattr(socket, "getaddrinfo", resolve_localhost)
    with pytest.raises(ValueError, match="non-public"):
        validate_url("http://localhost/")


def test_fetch_http_rejects_redirect_to_private_ip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[str] = []

    def resolve_public_host(*args: object, **kwargs: object) -> list[tuple]:
        return [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("93.184.216.34", 80),
            )
        ]

    def handle_request(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        return httpx.Response(
            302,
            headers={"Location": "http://127.0.0.1/private"},
            request=request,
        )

    monkeypatch.setattr(socket, "getaddrinfo", resolve_public_host)
    transport = httpx.MockTransport(handle_request)
    with pytest.raises(ValueError, match="non-public"):
        _fetch_http("http://public.example/", transport=transport)

    assert requests == ["http://public.example/"]


@pytest.mark.parametrize("scheme", ["ftp", "file", "javascript"])
def test_validate_url_rejects_non_http_schemes(scheme: str) -> None:
    with pytest.raises(ValueError, match="Only HTTP and HTTPS"):
        validate_url(f"{scheme}://example.com/")


def test_validate_url_accepts_public_ip() -> None:
    validate_url("https://93.184.216.34/")
