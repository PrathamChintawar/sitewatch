import hashlib
import re
import unicodedata
from dataclasses import replace
from urllib.parse import unquote_plus, urlsplit, urlunsplit

from app.engine.extract import ContentBlock

_WHITESPACE = re.compile(r"\s+")
_RELATIVE_TIME = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*"
    r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|months?|years?)"
    r"\s+ago\b",
    re.IGNORECASE,
)
_YESTERDAY = re.compile(r"\byesterday\b(?!['’]\w)", re.IGNORECASE)
_VIEW_COUNT = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*[km]?\s*views?\b",
    re.IGNORECASE,
)
_LIKE_COUNT = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*[km]?\s*likes?\b",
    re.IGNORECASE,
)
_URL_TOKEN = re.compile(
    r"https?://[^\s<>\"']+|(?<![\w/])/(?!/)[^\s<>\"']+",
    re.IGNORECASE,
)
_TRACKING_KEYS = {"gclid", "dclid", "fbclid", "msclkid", "mc_cid", "mc_eid"}
_SESSION_KEYS = {
    "session",
    "sessionid",
    "session_token",
    "sid",
    "token",
    "access_token",
    "auth",
    "auth_token",
    "jwt",
}
_COOKIE_TOPIC = re.compile(r"\b(?:cookies?|consent)\b", re.IGNORECASE)
_COOKIE_ACTION = re.compile(
    r"\b(?:accept|manage|preferences?|settings?)\b",
    re.IGNORECASE,
)
_TRAILING_PUNCTUATION = ".,;:!?"


def _collapse_whitespace(text: str) -> str:
    return _WHITESPACE.sub(" ", unicodedata.normalize("NFC", text)).strip()


def _rewrite_url(match: re.Match[str]) -> str:
    raw_url = match.group(0)
    url = raw_url.rstrip(_TRAILING_PUNCTUATION)
    suffix = raw_url[len(url) :]

    try:
        parsed = urlsplit(url)
    except ValueError:
        return raw_url
    if not parsed.query:
        return raw_url

    parameters: list[str] = []
    for parameter in parsed.query.split("&"):
        key, separator, value = parameter.partition("=")
        decoded_key = unquote_plus(key).casefold()
        if decoded_key.startswith("utm_") or decoded_key in _TRACKING_KEYS:
            continue
        if separator and decoded_key in _SESSION_KEYS:
            parameter = f"{key}=[SESSION_TOKEN]"
        parameters.append(parameter)

    rewritten_url = urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, "&".join(parameters), parsed.fragment)
    )
    return rewritten_url + suffix


def _normalize_text(text: str) -> str:
    text = _collapse_whitespace(text)
    text = _URL_TOKEN.sub(_rewrite_url, text)
    text = _RELATIVE_TIME.sub("[RELATIVE_TIME]", text)
    text = _YESTERDAY.sub("[RELATIVE_TIME]", text)
    text = _VIEW_COUNT.sub("[VIEW_COUNT]", text)
    text = _LIKE_COUNT.sub("[LIKE_COUNT]", text)
    return _collapse_whitespace(text)


def _is_cookie_banner(text: str) -> bool:
    return bool(_COOKIE_TOPIC.search(text) and _COOKIE_ACTION.search(text))


def normalize(blocks: list[ContentBlock]) -> list[ContentBlock]:
    normalized_blocks: list[ContentBlock] = []
    for block in blocks:
        text = _collapse_whitespace(block.text)
        if not text or _is_cookie_banner(text):
            continue
        text = _normalize_text(text)
        if text:
            normalized_blocks.append(replace(block, text=text))
    return normalized_blocks


def content_hash(blocks: list[ContentBlock]) -> str:
    normalized_text = "\n".join(block.text for block in normalize(blocks))
    return hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()
