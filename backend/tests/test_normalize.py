from pathlib import Path

from app.engine.extract import ContentBlock, extract_main
from app.engine.normalize import content_hash, normalize

_FIXTURES = Path(__file__).parent / "fixtures"


def _extract_fixture(name: str) -> list[ContentBlock]:
    html = (_FIXTURES / name).read_text(encoding="utf-8")
    return extract_main(html)


def test_normalize_drops_cookie_banner_blocks() -> None:
    normalized = normalize(_extract_fixture("cookie_banner.html"))

    assert all("cookies" not in block.text.casefold() for block in normalized)
    assert any(block.text == "Choose pages and review changes over time." for block in normalized)


def test_normalize_replaces_relative_timestamps_and_counters() -> None:
    normalized = normalize(_extract_fixture("relative_counts.html"))
    text = "\n".join(block.text for block in normalized)

    assert "Posted [RELATIVE_TIME]." in text
    assert "previous update was [RELATIVE_TIME]." in text
    assert "[VIEW_COUNT] and [LIKE_COUNT]." in text


def test_normalize_redacts_tokens_removes_tracking_and_normalizes_unicode() -> None:
    normalized = normalize(_extract_fixture("urls_unicode.html"))
    text = "\n".join(block.text for block in normalized)

    assert "session_token=[SESSION_TOKEN]" in text
    assert "token=[SESSION_TOKEN]" in text
    assert "utm_source" not in text
    assert "fbclid" not in text
    assert "private-value" not in text
    assert "another-secret" not in text
    assert "Café monitoring" in text
    assert "Unicode text with extra whitespace." in text


def test_normalize_returns_new_blocks_and_drops_empty_text() -> None:
    original = [
        ContentBlock("paragraph", "   ", "html:nth-of-type(1)"),
        ContentBlock("paragraph", "  Hello   world  ", "p:nth-of-type(1)"),
    ]

    normalized = normalize(original)

    assert normalized == [ContentBlock("paragraph", "Hello world", "p:nth-of-type(1)")]
    assert original[1].text == "  Hello   world  "


def test_normalize_does_not_replace_possessive_yesterday() -> None:
    blocks = [ContentBlock("paragraph", "Yesterday's update is available.", None)]

    assert normalize(blocks)[0].text == "Yesterday's update is available."


def test_content_hash_normalizes_internally_and_ignores_paths_and_kinds() -> None:
    original = [ContentBlock("paragraph", "Posted 3 min ago.", "p:nth-of-type(1)")]
    already_normalized = [
        ContentBlock("heading", "Posted [RELATIVE_TIME].", "h1:nth-of-type(2)")
    ]

    assert content_hash(original) == content_hash(already_normalized)
