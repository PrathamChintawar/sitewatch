from pathlib import Path

import pytest

from app.engine.extract import ContentBlock, extract_main, extract_selector

_FIXTURES = Path(__file__).parent / "fixtures"


def _read_fixture(name: str) -> str:
    return (_FIXTURES / name).read_text(encoding="utf-8")


def test_extract_main_returns_semantic_blocks_with_stable_dom_paths() -> None:
    blocks = extract_main(_read_fixture("article.html"))

    assert [block.kind for block in blocks] == [
        "heading",
        "paragraph",
        "heading",
        "paragraph",
    ]
    assert blocks[0].text == "Sitewatch release notes"
    assert blocks[1].text == "This release adds reliable website monitoring."
    assert all(
        block.dom_path is None
        or ":nth-of-type(" in block.dom_path
        for block in blocks
    )
    assert blocks[0].dom_path is not None
    assert blocks[0].dom_path.startswith("html:nth-of-type(1) > body:nth-of-type(1)")


def test_extract_main_preserves_list_items_and_table_cell_boundaries() -> None:
    blocks = extract_main(_read_fixture("lists_tables.html"))

    assert any(block.kind == "list_item" and block.text == "Daily checks" for block in blocks)
    assert any(block.kind == "list_item" and block.text == "Change history" for block in blocks)
    assert any(
        block.kind == "table_row" and block.text == "Plan | Monitors"
        for block in blocks
    )
    assert any(
        block.kind == "table_row" and block.text == "Starter | 5"
        for block in blocks
    )


def test_extract_selector_scopes_semantic_descendants_and_deduplicates() -> None:
    html = (
        "<main><article><h1>Title</h1><p>First</p>"
        "<div><p>Second</p></div></article></main>"
    )

    blocks = extract_selector(html, "main, p")

    assert [block.text for block in blocks] == ["Title", "First", "Second"]
    assert len({block.dom_path for block in blocks}) == len(blocks)
    assert all(isinstance(block, ContentBlock) for block in blocks)


def test_extract_selector_uses_paragraph_fallback_for_text_only_match() -> None:
    blocks = extract_selector("<main><span class='price'>$12</span></main>", ".price")

    assert blocks == [
        ContentBlock(
            kind="paragraph",
            text="$12",
            dom_path="html:nth-of-type(1) > body:nth-of-type(1) > "
            "main:nth-of-type(1) > span:nth-of-type(1)",
        )
    ]


def test_extract_returns_empty_for_empty_html_and_no_selector_matches() -> None:
    assert extract_main("   ") == []
    assert extract_selector("<html><body></body></html>", ".missing") == []


def test_extract_selector_raises_for_invalid_css_selector() -> None:
    with pytest.raises(ValueError, match="Invalid CSS selector"):
        extract_selector("<p>Text</p>", ":::")
    with pytest.raises(ValueError, match="Invalid CSS selector"):
        extract_selector("<p>Text</p>", " ")
