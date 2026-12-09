import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Literal

from diff_match_patch import diff_match_patch

from app.engine.extract import BlockKind, ContentBlock

WordDiffOperation = Literal["equal", "insert", "delete"]
_TOKEN = re.compile(r"\w+|[^\w]+", re.UNICODE)
_KIND_ORDER: tuple[BlockKind, ...] = (
    "heading",
    "paragraph",
    "list_item",
    "table_row",
)
_KIND_LABELS: dict[BlockKind, str] = {
    "heading": "heading",
    "paragraph": "paragraph",
    "list_item": "list item",
    "table_row": "table row",
}
_SIMILARITY_THRESHOLD = 0.6


@dataclass(frozen=True)
class WordDiff:
    operation: WordDiffOperation
    text: str


@dataclass(frozen=True)
class ModifiedBlock:
    old: ContentBlock
    new: ContentBlock
    word_diff: list[WordDiff]


@dataclass(frozen=True)
class ChangeReport:
    added: list[ContentBlock]
    removed: list[ContentBlock]
    modified: list[ModifiedBlock]
    summary: str


def _token_symbol(index: int) -> str:
    codepoint = 0x1000 + index
    if codepoint >= 0xD800:
        codepoint += 0x800
    if codepoint > 0x10FFFF:
        raise ValueError("Too many unique tokens to compute a word-level diff")
    return chr(codepoint)


def _word_diff(
    old_text: str,
    new_text: str,
) -> tuple[list[WordDiff], float]:
    old_tokens = _TOKEN.findall(old_text)
    new_tokens = _TOKEN.findall(new_text)
    token_to_symbol: dict[str, str] = {}
    symbol_to_token: dict[str, str] = {}

    def encode(tokens: list[str]) -> str:
        encoded: list[str] = []
        for token in tokens:
            symbol = token_to_symbol.get(token)
            if symbol is None:
                symbol = _token_symbol(len(token_to_symbol))
                token_to_symbol[token] = symbol
                symbol_to_token[symbol] = token
            encoded.append(symbol)
        return "".join(encoded)

    matcher = diff_match_patch()
    encoded_diff = matcher.diff_main(
        encode(old_tokens),
        encode(new_tokens),
        checklines=False,
    )
    matcher.diff_cleanupSemantic(encoded_diff)

    operation_names: dict[int, WordDiffOperation] = {
        -1: "delete",
        0: "equal",
        1: "insert",
    }
    word_diff: list[WordDiff] = []
    for operation, symbols in encoded_diff:
        text = "".join(symbol_to_token[symbol] for symbol in symbols)
        if not text:
            continue
        operation_name = operation_names[operation]
        if word_diff and word_diff[-1].operation == operation_name:
            previous = word_diff[-1]
            word_diff[-1] = WordDiff(
                operation=operation_name,
                text=previous.text + text,
            )
        else:
            word_diff.append(WordDiff(operation=operation_name, text=text))

    denominator = max(len(old_tokens), len(new_tokens))
    if denominator == 0:
        return word_diff, 1.0
    distance = matcher.diff_levenshtein(encoded_diff)
    return word_diff, 1 - distance / denominator


def _format_count(kind: BlockKind, count: int) -> str:
    label = _KIND_LABELS[kind]
    return f"{count} {label if count == 1 else label + 's'}"


def _format_kind_counts(counts: Counter[BlockKind]) -> str:
    return ", ".join(
        _format_count(kind, counts[kind])
        for kind in _KIND_ORDER
        if counts[kind]
    )


def _format_modified_counts(
    counts: Counter[tuple[BlockKind, BlockKind]],
) -> str:
    ordered_pairs = sorted(
        counts,
        key=lambda pair: (_KIND_ORDER.index(pair[0]), _KIND_ORDER.index(pair[1])),
    )
    parts: list[str] = []
    for old_kind, new_kind in ordered_pairs:
        count = counts[(old_kind, new_kind)]
        if old_kind == new_kind:
            parts.append(_format_count(old_kind, count))
        else:
            parts.append(
                f"{count} {_KIND_LABELS[old_kind]} → {_KIND_LABELS[new_kind]}"
            )
    return ", ".join(parts)


def _summary(
    added: list[ContentBlock],
    removed: list[ContentBlock],
    modified: list[ModifiedBlock],
) -> str:
    if not added and not removed and not modified:
        return "No changes."

    clauses: list[str] = []
    if added:
        clauses.append(
            f"Added: {_format_kind_counts(Counter(block.kind for block in added))}."
        )
    if removed:
        clauses.append(
            f"Removed: {_format_kind_counts(Counter(block.kind for block in removed))}."
        )
    if modified:
        transition_counts = Counter(
            (change.old.kind, change.new.kind) for change in modified
        )
        clauses.append(f"Modified: {_format_modified_counts(transition_counts)}.")
    return " ".join(clauses)


def diff_blocks(
    old_blocks: list[ContentBlock],
    new_blocks: list[ContentBlock],
) -> ChangeReport:
    matched: dict[int, int] = {}
    used_new: set[int] = set()

    new_by_content: dict[tuple[BlockKind, str], list[int]] = defaultdict(list)
    for new_index, block in enumerate(new_blocks):
        new_by_content[(block.kind, block.text)].append(new_index)

    content_positions: dict[tuple[BlockKind, str], int] = defaultdict(int)
    for old_index, block in enumerate(old_blocks):
        key = (block.kind, block.text)
        positions = new_by_content[key]
        position = content_positions[key]
        while position < len(positions) and positions[position] in used_new:
            position += 1
        content_positions[key] = position + 1
        if position < len(positions):
            new_index = positions[position]
            matched[old_index] = new_index
            used_new.add(new_index)

    new_by_path: dict[str, list[int]] = defaultdict(list)
    for new_index, block in enumerate(new_blocks):
        if block.dom_path is not None and new_index not in used_new:
            new_by_path[block.dom_path].append(new_index)

    path_positions: dict[str, int] = defaultdict(int)
    for old_index, block in enumerate(old_blocks):
        if old_index in matched or block.dom_path is None:
            continue
        positions = new_by_path[block.dom_path]
        position = path_positions[block.dom_path]
        while position < len(positions) and positions[position] in used_new:
            position += 1
        path_positions[block.dom_path] = position + 1
        if position < len(positions):
            new_index = positions[position]
            matched[old_index] = new_index
            used_new.add(new_index)

    candidates: list[tuple[float, int, int]] = []
    similarity_diffs: dict[tuple[int, int], list[WordDiff]] = {}
    for old_index, old_block in enumerate(old_blocks):
        if old_index in matched:
            continue
        for new_index, new_block in enumerate(new_blocks):
            if new_index in used_new or old_block.kind != new_block.kind:
                continue
            word_diff, similarity = _word_diff(old_block.text, new_block.text)
            if similarity >= _SIMILARITY_THRESHOLD:
                candidates.append((similarity, old_index, new_index))
                similarity_diffs[(old_index, new_index)] = word_diff

    for _, old_index, new_index in sorted(
        candidates,
        key=lambda candidate: (-candidate[0], candidate[1], candidate[2]),
    ):
        if old_index in matched or new_index in used_new:
            continue
        matched[old_index] = new_index
        used_new.add(new_index)

    modified: list[ModifiedBlock] = []
    for old_index, new_index in sorted(matched.items()):
        old_block = old_blocks[old_index]
        new_block = new_blocks[new_index]
        if old_block.kind == new_block.kind and old_block.text == new_block.text:
            continue
        word_diff = similarity_diffs.get((old_index, new_index))
        if word_diff is None:
            word_diff, _ = _word_diff(old_block.text, new_block.text)
        modified.append(
            ModifiedBlock(
                old=old_block,
                new=new_block,
                word_diff=word_diff,
            )
        )

    added = [
        block
        for new_index, block in enumerate(new_blocks)
        if new_index not in used_new
    ]
    removed = [
        block
        for old_index, block in enumerate(old_blocks)
        if old_index not in matched
    ]

    return ChangeReport(
        added=added,
        removed=removed,
        modified=modified,
        summary=_summary(added, removed, modified),
    )
