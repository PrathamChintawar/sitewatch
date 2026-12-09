from __future__ import annotations

import socket
from collections.abc import Callable
from types import SimpleNamespace

import httpx
import pytest

from app.engine import fetcher
from app.engine.fetcher import ResponseTooLargeError, _fetch_http


def _resolve_public_host(*args: object, **kwargs: object) -> list[tuple]:
    return [
        (
            socket.AF_INET,
            socket.SOCK_STREAM,
            socket.IPPROTO_TCP,
            "",
            ("93.184.216.34", 80),
        )
    ]


def test_fetch_http_returns_response_data_and_browser_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", _resolve_public_host)

    def handle_request(request: httpx.Request) -> httpx.Response:
        assert request.headers["user-agent"].startswith("Mozilla/5.0")
        assert request.headers["accept-language"] == "en-US,en;q=0.9"
        return httpx.Response(200, content=b"page body", request=request)

    result = _fetch_http(
        "http://public.example/page",
        transport=httpx.MockTransport(handle_request),
    )

    assert result.final_url == "http://public.example/page"
    assert result.status == 200
    assert result.body == b"page body"
    assert result.elapsed >= 0


def test_fetch_http_rejects_response_over_5mb(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", _resolve_public_host)

    def handle_request(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"x" * (5 * 1024 * 1024 + 1),
            request=request,
        )

    with pytest.raises(ResponseTooLargeError, match="5 MB"):
        _fetch_http(
            "http://public.example/",
            transport=httpx.MockTransport(handle_request),
        )


def test_fetch_http_stops_after_five_redirects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", _resolve_public_host)
    request_count = 0

    def handle_request(request: httpx.Request) -> httpx.Response:
        nonlocal request_count
        request_count += 1
        return httpx.Response(
            302,
            headers={"Location": f"/redirect-{request_count}"},
            request=request,
        )

    with pytest.raises(httpx.TooManyRedirects, match="5 redirects"):
        _fetch_http(
            "http://public.example/",
            transport=httpx.MockTransport(handle_request),
        )

    assert request_count == 6


def test_fetch_http_reserves_each_redirect_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", _resolve_public_host)
    requested_urls: list[str] = []
    reserved_urls: list[str] = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        if len(requested_urls) == 1:
            return httpx.Response(
                302,
                headers={"Location": "https://other.example/final"},
                request=request,
            )
        return httpx.Response(200, content=b"done", request=request)

    _fetch_http(
        "http://public.example/start",
        transport=httpx.MockTransport(handle_request),
        before_request=reserved_urls.append,
    )

    assert reserved_urls == requested_urls


@pytest.mark.parametrize(
    ("capture_screenshot", "expected_screenshot"),
    [(False, None), (True, b"full-page-image")],
)
def test_fetch_browser_returns_html_and_optional_screenshot(
    monkeypatch: pytest.MonkeyPatch,
    capture_screenshot: bool,
    expected_screenshot: bytes | None,
) -> None:
    class StubRoute:
        request = SimpleNamespace(url="https://example.com/")

        def continue_(self) -> None:
            pass

    class StubPage:
        route_handler: Callable[[StubRoute], None]

        def route(self, pattern: str, handler: Callable[[StubRoute], None]) -> None:
            self.route_handler = handler

        def goto(self, url: str, **kwargs: object) -> SimpleNamespace:
            assert kwargs["wait_until"] == "networkidle"
            self.route_handler(StubRoute())
            return SimpleNamespace(status=200)

        def add_style_tag(self, *, content: str) -> None:
            assert "animation: none !important" in content
            assert "transition: none !important" in content

        def wait_for_timeout(self, timeout: int) -> None:
            assert timeout == 1000

        def content(self) -> str:
            return "<html>rendered</html>"

        def screenshot(self, *, full_page: bool) -> bytes:
            assert full_page
            return b"full-page-image"

    class StubContext:
        def __init__(self) -> None:
            self.page = StubPage()

        def new_page(self) -> StubPage:
            return self.page

        def close(self) -> None:
            pass

    class StubBrowser:
        def __init__(self) -> None:
            self.context = StubContext()

        def new_context(self, **kwargs: object) -> StubContext:
            assert kwargs["viewport"] == {"width": 1366, "height": 768}
            return self.context

        def close(self) -> None:
            pass

    browser = StubBrowser()

    class StubPlaywright:
        chromium = SimpleNamespace(launch=lambda **kwargs: browser)

        def start(self) -> StubPlaywright:
            return self

        def stop(self) -> None:
            pass

    monkeypatch.setattr(fetcher, "sync_playwright", StubPlaywright)
    monkeypatch.setattr(fetcher, "validate_url", lambda url: None)

    result = fetcher.fetch_browser(
        "https://example.com/", screenshot=capture_screenshot
    )

    assert result.html == "<html>rendered</html>"
    assert result.screenshot == expected_screenshot
    assert result.status == 200


def test_captcha_page_detection_uses_confirmed_phrases() -> None:
    assert fetcher.is_captcha_page("<html>Verify you are human</html>")
    assert fetcher.is_captcha_page("<html>UNUSUAL TRAFFIC</html>")
    assert not fetcher.is_captcha_page("<html>Access denied</html>")


def test_browser_session_restarts_after_configured_check_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    launches: list[bool] = []

    class StubBrowser:
        def close(self) -> None:
            pass

    browser = StubBrowser()

    class StubPlaywright:
        chromium = SimpleNamespace(
            launch=lambda **kwargs: launches.append(True) or browser
        )

        def start(self) -> StubPlaywright:
            return self

        def stop(self) -> None:
            pass

    monkeypatch.setattr(fetcher, "sync_playwright", StubPlaywright)
    with fetcher.BrowserSession(restart_after_checks=2) as session:
        session.check_completed()
        assert len(launches) == 1
        session.check_completed()
        assert len(launches) == 2
