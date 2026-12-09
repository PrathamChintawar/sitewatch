from app.engine.diff import ChangeReport, diff_blocks
from app.engine.extract import BlockKind, ContentBlock


def _block(
    text: str,
    dom_path: str | None = None,
    kind: BlockKind = "paragraph",
) -> ContentBlock:
    return ContentBlock(kind=kind, text=text, dom_path=dom_path)


def test_identical_input_gives_empty_report() -> None:
    blocks = [
        _block("A monitored page.", "p:nth-of-type(1)"),
        _block("A second paragraph.", "p:nth-of-type(2)"),
    ]

    report = diff_blocks(blocks, blocks.copy())

    assert report == ChangeReport([], [], [], "No changes.")


def test_single_changed_word_is_one_modified_block_with_word_diff() -> None:
    old = _block("The old title is stable.", "p:nth-of-type(1)")
    new = _block("The new title is stable.", "p:nth-of-type(1)")

    report = diff_blocks([old], [new])

    assert report.added == []
    assert report.removed == []
    assert len(report.modified) == 1
    change = report.modified[0]
    assert change.old == old
    assert change.new == new
    assert [(item.operation, item.text) for item in change.word_diff] == [
        ("equal", "The "),
        ("delete", "old"),
        ("insert", "new"),
        ("equal", " title is stable."),
    ]


def test_reordered_identical_blocks_are_not_reported_as_changes() -> None:
    first = _block("First paragraph.", "p:nth-of-type(1)")
    second = _block("Second paragraph.", "p:nth-of-type(2)")
    new_first = _block("Second paragraph.", "p:nth-of-type(1)")
    new_second = _block("First paragraph.", "p:nth-of-type(2)")

    report = diff_blocks([first, second], [new_first, new_second])

    assert report.added == []
    assert report.removed == []
    assert report.modified == []
    assert report.summary == "No changes."


def test_similar_blocks_without_paths_are_matched_by_text() -> None:
    old = _block("one two three four five")
    new = _block("one two three four six")

    report = diff_blocks([old], [new])

    assert report.added == []
    assert report.removed == []
    assert len(report.modified) == 1
    assert report.modified[0].old == old
    assert report.modified[0].new == new


def test_unmatched_blocks_are_added_removed_and_summarized_by_type() -> None:
    old = [_block("Ancient heading.", kind="heading")]
    new = [_block("Completely different row.", kind="table_row")]

    report = diff_blocks(old, new)

    assert report.added == new
    assert report.removed == old
    assert report.modified == []
    assert report.summary == "Added: 1 table row. Removed: 1 heading."


def test_modified_summary_uses_type_transitions_without_block_text() -> None:
    old = [_block("A heading.", "h1:nth-of-type(1)", kind="heading")]
    new = [_block("A paragraph.", "h1:nth-of-type(1)", kind="paragraph")]

    report = diff_blocks(old, new)

    assert len(report.modified) == 1
    assert report.summary == "Modified: 1 heading → paragraph."
    assert "A heading" not in report.summary
    assert "A paragraph" not in report.summary


def test_path_only_changes_are_ignored() -> None:
    old = [_block("Unchanged content.", "p:nth-of-type(1)")]
    new = [_block("Unchanged content.", "p:nth-of-type(2)")]

    report = diff_blocks(old, new)

    assert report.summary == "No changes."
