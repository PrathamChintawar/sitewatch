import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Literal

import trafilatura
from selectolax.lexbor import LexborHTMLParser, LexborNode, SelectolaxError


BlockKind = Literal["heading", "paragraph", "list_item", "table_row"]
_SEMANTIC_SELECTOR = "h1, h2, h3, h4, h5, h6, p, li, tr"
_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class ContentBlock:
    kind: BlockKind
    text: str
    dom_path: str | None


def _collapse_whitespace(text: str) -> str:
    return _WHITESPACE.sub(" ", unicodedata.normalize("NFC", text)).strip()


def _kind_for_tag(tag: str) -> BlockKind | None:
    if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
        return "heading"
    if tag == "p":
        return "paragraph"
    if tag == "li":
        return "list_item"
    if tag == "tr":
        return "table_row"
    return None


def _dom_path(node: LexborNode) -> str:
    segments: list[str] = []
    current: LexborNode | None = node

    while current is not None and current.tag not in {"-document", "-fragment"}:
        position = 1
        sibling = current.prev
        while sibling is not None:
            if sibling.tag == current.tag:
                position += 1
            sibling = sibling.prev
        segments.append(f"{current.tag}:nth-of-type({position})")
        current = current.parent

    return " > ".join(reversed(segments))


def _node_text(node: LexborNode, kind: BlockKind) -> str:
    if kind == "table_row":
        cells = [
            _collapse_whitespace(cell.text(separator=" ", strip=True))
            for cell in node.css("th, td")
        ]
        cells = [cell for cell in cells if cell]
        if cells:
            return " | ".join(cells)
    return _collapse_whitespace(node.text(separator=" ", strip=True))


def _xml_block_text(element: ET.Element, kind: BlockKind) -> str:
    if kind == "table_row":
        cells = [
            _collapse_whitespace("".join(cell.itertext()))
            for cell in element
            if cell.tag == "cell"
        ]
        cells = [cell for cell in cells if cell]
        if cells:
            return " | ".join(cells)
    return _collapse_whitespace("".join(element.itertext()))


def _node_depth(node: LexborNode) -> int:
    depth = 0
    parent = node.parent
    while parent is not None and parent.tag not in {"-document", "-fragment"}:
        depth += 1
        parent = parent.parent
    return depth


def _find_dom_path(
    text: str,
    kind: BlockKind,
    source_nodes: list[LexborNode],
    used_nodes: set[int],
) -> str | None:
    matches = [
        node
        for node in source_nodes
        if node.mem_id not in used_nodes and _node_text(node, kind) == text
    ]
    if not matches:
        return None

    node = max(matches, key=_node_depth)
    used_nodes.add(node.mem_id)
    return _dom_path(node)


def extract_main(html: str) -> list[ContentBlock]:
    if not html.strip():
        return []

    extracted_xml = trafilatura.extract(
        html,
        output_format="xml",
        include_tables=True,
        include_comments=False,
    )
    if not extracted_xml:
        return []

    try:
        root = ET.fromstring(extracted_xml)
    except ET.ParseError:
        return []

    parser = LexborHTMLParser(html)
    source_nodes = list(parser.css("*"))
    used_nodes: set[int] = set()
    blocks: list[ContentBlock] = []

    for element in root.iter():
        tag = element.tag
        if tag == "head":
            kind: BlockKind = "heading"
        elif tag == "p":
            kind = "paragraph"
        elif tag == "item":
            kind = "list_item"
        elif tag == "row":
            kind = "table_row"
        else:
            continue

        text = _xml_block_text(element, kind)
        if not text:
            continue
        blocks.append(
            ContentBlock(
                kind=kind,
                text=text,
                dom_path=_find_dom_path(text, kind, source_nodes, used_nodes),
            )
        )

    return blocks


def extract_selector(html: str, css_selector: str) -> list[ContentBlock]:
    if not css_selector.strip():
        raise ValueError("Invalid CSS selector")

    parser = LexborHTMLParser(html)
    try:
        scopes = parser.css(css_selector)
    except SelectolaxError as exc:
        raise ValueError("Invalid CSS selector") from exc

    blocks: list[ContentBlock] = []
    seen_paths: set[str] = set()

    for scope in scopes:
        semantic_nodes: list[tuple[LexborNode, BlockKind]] = []
        scope_kind = _kind_for_tag(scope.tag)
        if scope_kind is not None:
            semantic_nodes.append((scope, scope_kind))
        semantic_nodes.extend(
            (node, kind)
            for node in scope.css(_SEMANTIC_SELECTOR)
            if (kind := _kind_for_tag(node.tag)) is not None
        )

        if semantic_nodes:
            selected = semantic_nodes
        else:
            selected = [(scope, "paragraph")]

        for node, kind in selected:
            text = _node_text(node, kind)
            path = _dom_path(node)
            if text and path not in seen_paths:
                blocks.append(ContentBlock(kind=kind, text=text, dom_path=path))
                seen_paths.add(path)

    return blocks
