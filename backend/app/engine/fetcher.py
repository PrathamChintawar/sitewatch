import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Route
from playwright.sync_api import sync_playwright

from app.engine.ssrf import validate_url

_TIMEOUT_SECONDS = 20
_MAX_REDIRECTS = 5
_MAX_RESPONSE_BYTES = 5 * 1024 * 1024
_REDIRECT_STATUSES = {301, 302, 303, 307, 308}
_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,image/apng,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Upgrade-Insecure-Requests": "1",
}


@dataclass(frozen=True)
class HttpFetchResult:
    final_url: str
    status: int
    headers: dict[str, str]
    body: bytes
    elapsed: float


@dataclass(frozen=True)
class BrowserFetchResult:
    html: str
    screenshot: bytes | None
    status: int | None = None


class ResponseTooLargeError(ValueError):
    pass


def _read_bounded_body(response: httpx.Response) -> bytes:
    body = bytearray()
    for chunk in response.iter_bytes(chunk_size=64 * 1024):
        body.extend(chunk)
        if len(body) > _MAX_RESPONSE_BYTES:
            raise ResponseTooLargeError("HTTP response exceeds the 5 MB limit")
    return bytes(body)


def _fetch_http(
    url: str, transport: httpx.BaseTransport | None = None
) -> HttpFetchResult:
    started = time.perf_counter()
    current_url = url
    redirects_followed = 0

    with httpx.Client(
        headers=_BROWSER_HEADERS,
        timeout=_TIMEOUT_SECONDS,
        follow_redirects=False,
        transport=transport,
    ) as client:
        while True:
            validate_url(current_url)
            with client.stream("GET", current_url) as response:
                location = response.headers.get("location")
                if response.status_code in _REDIRECT_STATUSES and location:
                    if redirects_followed >= _MAX_REDIRECTS:
                        raise httpx.TooManyRedirects(
                            f"HTTP request exceeded {_MAX_REDIRECTS} redirects"
                        )
                    current_url = urljoin(str(response.url), location)
                    redirects_followed += 1
                    continue

                body = _read_bounded_body(response)
                return HttpFetchResult(
                    final_url=str(response.url),
                    status=response.status_code,
                    headers=dict(response.headers.items()),
                    body=body,
                    elapsed=time.perf_counter() - started,
                )


def fetch_http(url: str) -> HttpFetchResult:
    return _fetch_http(url)


def fetch_browser(url: str, *, screenshot: bool = False) -> BrowserFetchResult:
    validate_url(url)
    blocked_requests: list[ValueError] = []
    screenshot_bytes: bytes | None = None
    status: int | None = None

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            context = browser.new_context(
                viewport={"width": 1366, "height": 768},
                service_workers="block",
            )
            page = context.new_page()

            def validate_request(route: Route) -> None:
                request_url = route.request.url
                scheme = urlsplit(request_url).scheme.lower()
                if scheme in {"data", "blob", "about"}:
                    route.continue_()
                    return
                try:
                    validate_url(request_url)
                except ValueError as exc:
                    blocked_requests.append(exc)
                    route.abort()
                    return
                route.continue_()

            page.route("**/*", validate_request)
            try:
                response = page.goto(
                    url,
                    wait_until="networkidle",
                    timeout=_TIMEOUT_SECONDS * 1000,
                )
                if response is not None:
                    status = response.status
            except PlaywrightError as exc:
                if blocked_requests:
                    raise blocked_requests[0] from exc
                raise

            page.add_style_tag(
                content=(
                    "*, *::before, *::after { "
                    "animation: none !important; "
                    "transition: none !important; "
                    "caret-color: transparent !important; "
                    "}"
                )
            )
            page.wait_for_timeout(1000)
            if blocked_requests:
                raise blocked_requests[0]
            html = page.content()
            if screenshot:
                screenshot_bytes = page.screenshot(full_page=True)
            context.close()
        finally:
            browser.close()

    return BrowserFetchResult(
        html=html,
        screenshot=screenshot_bytes,
        status=status,
    )
