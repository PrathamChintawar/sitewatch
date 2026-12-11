from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

import httpx
from playwright.sync_api import Browser, Error as PlaywrightError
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
    # Some origin/proxy combinations return a body that does not match their
    # Content-Encoding header. Requesting identity avoids client decompression
    # failures for ordinary HTML pages; HTTPX still decodes if a server ignores it.
    "Accept-Encoding": "identity",
    "Upgrade-Insecure-Requests": "1",
}
_CAPTCHA_PATTERNS = (
    "captcha",
    "verify you are human",
    "unusual traffic",
    "checking your browser",
)

BeforeRequest = Callable[[str], None]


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
    mask_regions: list[dict[str, float | str]] = field(default_factory=list)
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
    url: str,
    transport: httpx.BaseTransport | None = None,
    before_request: BeforeRequest | None = None,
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
            if before_request is not None:
                before_request(current_url)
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


def fetch_http(
    url: str,
    *,
    before_request: BeforeRequest | None = None,
) -> HttpFetchResult:
    return _fetch_http(url, before_request=before_request)


def is_captcha_page(html: str) -> bool:
    page_text = html.casefold()
    return any(pattern in page_text for pattern in _CAPTCHA_PATTERNS)


class BrowserSession:
    def __init__(self, *, restart_after_checks: int | None = None) -> None:
        if restart_after_checks is not None and restart_after_checks < 1:
            raise ValueError("restart_after_checks must be at least 1")
        self._restart_after_checks = restart_after_checks
        self._checks_since_restart = 0
        self._playwright = sync_playwright().start()
        try:
            self._browser = self._playwright.chromium.launch(headless=True)
        except Exception:
            self._playwright.stop()
            raise

    def __enter__(self) -> BrowserSession:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def fetch(
        self,
        url: str,
        *,
        screenshot: bool = False,
        mask_selectors: list[str] | None = None,
        before_request: BeforeRequest | None = None,
        javascript_enabled: bool = True,
        full_page_screenshot: bool = True,
    ) -> BrowserFetchResult:
        return _fetch_browser(
            self._browser,
            url,
            screenshot=screenshot,
            mask_selectors=mask_selectors,
            before_request=before_request,
            javascript_enabled=javascript_enabled,
            full_page_screenshot=full_page_screenshot,
        )

    def restart(self) -> None:
        self._browser.close()
        self._browser = self._playwright.chromium.launch(headless=True)
        self._checks_since_restart = 0

    def check_completed(self) -> None:
        if self._restart_after_checks is None:
            return
        self._checks_since_restart += 1
        if self._checks_since_restart >= self._restart_after_checks:
            self.restart()

    def close(self) -> None:
        self._browser.close()
        self._playwright.stop()


def _fetch_browser(
    browser: Browser,
    url: str,
    *,
    screenshot: bool,
    mask_selectors: list[str] | None,
    before_request: BeforeRequest | None,
    javascript_enabled: bool = True,
    full_page_screenshot: bool = True,
) -> BrowserFetchResult:
    validate_url(url)
    blocked_requests: list[ValueError] = []
    screenshot_bytes: bytes | None = None
    mask_regions: list[dict[str, float | str]] = []
    status: int | None = None

    context = browser.new_context(
        viewport={"width": 1366, "height": 768},
        service_workers="block",
        java_script_enabled=javascript_enabled,
    )
    try:
        page = context.new_page()

        def validate_request(route: Route) -> None:
            request = route.request
            request_url = request.url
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

            if (
                before_request is not None
                and request.is_navigation_request()
                and request.frame == page.main_frame
            ):
                before_request(request_url)
            route.continue_()

        page.route("**/*", validate_request)
        try:
            response = page.goto(
                url,
                # Long polling, analytics, and streaming requests can keep a
                # page from ever reaching networkidle. DOM readiness is enough
                # to begin extracting the rendered page; the short settle wait
                # below gives client-side content time to appear.
                wait_until="domcontentloaded",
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
            mask_regions = page.evaluate("""(selectors) => {
              const width = Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth ?? 0, 1);
              const height = Math.max(document.documentElement.scrollHeight, document.body?.scrollHeight ?? 0, 1);
              const pathFor = (node) => {
                const parts = [];
                for (let current = node; current && current.nodeType === Node.ELEMENT_NODE; current = current.parentElement) {
                  const tag = current.tagName.toLowerCase();
                  let position = 1;
                  for (let sibling = current.previousElementSibling; sibling; sibling = sibling.previousElementSibling) {
                    if (sibling.tagName.toLowerCase() === tag) position += 1;
                  }
                  parts.push(`${tag}:nth-of-type(${position})`);
                }
                return parts.reverse().join(' > ');
              };
              const regions = [];
              const addRegion = (node, selector = null) => {
                const rect = node.getBoundingClientRect();
                const left = Math.max(0, rect.left + window.scrollX);
                const top = Math.max(0, rect.top + window.scrollY);
                const right = Math.min(width, rect.right + window.scrollX);
                const bottom = Math.min(height, rect.bottom + window.scrollY);
                if (right <= left || bottom <= top) return;
                regions.push({ dom_path: pathFor(node), selector, left: left / width, top: top / height, width: (right - left) / width, height: (bottom - top) / height });
              };
              for (const node of document.querySelectorAll('h1, h2, h3, h4, h5, h6, p, li, tr')) addRegion(node);
              for (const selector of selectors) {
                try { for (const node of document.querySelectorAll(selector)) addRegion(node, selector); } catch {}
              }
              return regions;
            }""", mask_selectors or [])
            screenshot_bytes = page.screenshot(full_page=full_page_screenshot)
    finally:
        context.close()

    return BrowserFetchResult(
        html=html,
        screenshot=screenshot_bytes,
        mask_regions=mask_regions,
        status=status,
    )


def fetch_browser(
    url: str,
    *,
    screenshot: bool = False,
    mask_selectors: list[str] | None = None,
    before_request: BeforeRequest | None = None,
    browser_session: BrowserSession | None = None,
    javascript_enabled: bool = True,
    full_page_screenshot: bool = True,
) -> BrowserFetchResult:
    if browser_session is not None:
        return browser_session.fetch(
            url,
            screenshot=screenshot,
            mask_selectors=mask_selectors,
            before_request=before_request,
            javascript_enabled=javascript_enabled,
            full_page_screenshot=full_page_screenshot,
        )
    with BrowserSession() as session:
        return session.fetch(
            url,
            screenshot=screenshot,
            mask_selectors=mask_selectors,
            before_request=before_request,
            javascript_enabled=javascript_enabled,
            full_page_screenshot=full_page_screenshot,
        )
