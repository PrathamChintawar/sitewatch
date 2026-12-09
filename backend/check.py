import argparse
import gzip
import hashlib
import json
import sys
import zlib
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path
from typing import Sequence

import httpx
from playwright.sync_api import Error as PlaywrightError

from app.engine.diff import ChangeReport, diff_blocks
from app.engine.extract import ContentBlock, extract_main, extract_selector
from app.engine.fetcher import fetch_browser, fetch_http
from app.engine.normalize import content_hash, normalize
from app.engine.typed import TypedChange, extract_typed_changes
from app.engine.volatility import Mask, apply_masks, learn_volatility
from app.storage.base import Storage
from app.storage.disk import DiskStorage

_BLOCK_KINDS = {"heading", "paragraph", "list_item", "table_row"}
_SNAPSHOT_VERSION = 1


class SnapshotDataError(ValueError):
    pass


@dataclass(frozen=True)
class Snapshot:
    blocks: list[ContentBlock]
    content_hash: str
    selector: str | None
    js: bool


def _url_hash(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def _fetch_html(url: str, *, js: bool) -> str:
    if js:
        return fetch_browser(url).html
    result = fetch_http(url)
    return httpx.Response(
        status_code=result.status,
        headers=result.headers,
        content=result.body,
    ).text


def _extract_blocks(html: str, selector: str | None) -> list[ContentBlock]:
    if selector is not None:
        return extract_selector(html, selector)
    return extract_main(html)


def _decode_snapshot(data: bytes) -> Snapshot:
    try:
        value = json.loads(gzip.decompress(data).decode("utf-8"))
    except (
        OSError,
        EOFError,
        zlib.error,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as exc:
        raise SnapshotDataError("Stored snapshot is not valid gzipped JSON") from exc

    if not isinstance(value, dict) or value.get("format_version") != _SNAPSHOT_VERSION:
        raise SnapshotDataError("Stored snapshot has an unsupported format")
    raw_blocks = value.get("blocks")
    stored_hash = value.get("content_hash")
    selector = value.get("selector")
    js = value.get("js")
    if (
        not isinstance(raw_blocks, list)
        or not isinstance(stored_hash, str)
        or (selector is not None and not isinstance(selector, str))
        or not isinstance(js, bool)
    ):
        raise SnapshotDataError("Stored snapshot is missing required fields")

    blocks: list[ContentBlock] = []
    for raw_block in raw_blocks:
        if not isinstance(raw_block, dict):
            raise SnapshotDataError("Stored snapshot contains an invalid block")
        kind = raw_block.get("kind")
        text = raw_block.get("text")
        dom_path = raw_block.get("dom_path")
        if (
            not isinstance(kind, str)
            or kind not in _BLOCK_KINDS
            or not isinstance(text, str)
            or (dom_path is not None and not isinstance(dom_path, str))
        ):
            raise SnapshotDataError("Stored snapshot contains an invalid block")
        blocks.append(ContentBlock(kind=kind, text=text, dom_path=dom_path))

    if content_hash(blocks) != stored_hash:
        raise SnapshotDataError("Stored snapshot hash does not match its blocks")

    return Snapshot(
        blocks=blocks,
        content_hash=stored_hash,
        selector=selector,
        js=js,
    )


def _encode_snapshot(snapshot: Snapshot) -> bytes:
    value = {
        "format_version": _SNAPSHOT_VERSION,
        "blocks": [asdict(block) for block in snapshot.blocks],
        "content_hash": snapshot.content_hash,
        "selector": snapshot.selector,
        "js": snapshot.js,
    }
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return gzip.compress(encoded, mtime=0)


def _load_masks(data: bytes | None) -> list[Mask]:
    if data is None:
        return []
    try:
        values = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SnapshotDataError("Stored masks are not valid JSON") from exc
    if not isinstance(values, list):
        raise SnapshotDataError("Stored masks must be a JSON list")

    masks: list[Mask] = []
    for value in values:
        if not isinstance(value, dict):
            raise SnapshotDataError("Stored masks contain an invalid entry")
        selector = value.get("selector")
        dom_path = value.get("dom_path")
        source = value.get("source")
        active = value.get("active", True)
        reason = value.get("reason", "")
        if (
            (selector is not None and not isinstance(selector, str))
            or (dom_path is not None and not isinstance(dom_path, str))
            or not isinstance(source, str)
            or not isinstance(active, bool)
            or not isinstance(reason, str)
        ):
            raise SnapshotDataError("Stored masks contain an invalid entry")
        try:
            masks.append(
                Mask(
                    selector=selector,
                    dom_path=dom_path,
                    source=source,
                    active=active,
                    reason=reason,
                )
            )
        except ValueError as exc:
            raise SnapshotDataError("Stored masks contain an invalid entry") from exc
    return masks


def _encode_masks(masks: list[Mask]) -> bytes:
    return json.dumps(
        [asdict(mask) for mask in masks],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _resolve_selector_masks(html: str, masks: list[Mask]) -> list[Mask]:
    resolved: list[Mask] = []
    for mask in masks:
        if not mask.active or mask.selector is None:
            resolved.append(mask)
            continue
        for block in extract_selector(html, mask.selector):
            if block.dom_path is not None:
                resolved.append(
                    Mask(
                        selector=None,
                        dom_path=block.dom_path,
                        source=mask.source,
                        active=mask.active,
                        reason=mask.reason,
                    )
                )
    return resolved


def _same_extraction_options(snapshot: Snapshot, selector: str | None, js: bool) -> bool:
    return snapshot.selector == selector and snapshot.js == js


def _format_value(value: Decimal | str | None) -> str:
    if value is None:
        return "—"
    if isinstance(value, Decimal):
        return format(value, "f")
    return value


def _print_typed_change(change: TypedChange) -> None:
    label = change.type
    if change.type == "price" and change.currency is not None:
        label = f"{label} ({change.currency})"
    print(
        f"  {label}: {_format_value(change.before)} -> "
        f"{_format_value(change.after)}"
    )


def _print_report(report: ChangeReport, typed_changes: list[TypedChange]) -> None:
    print(report.summary)
    if report.added:
        print("Added:")
        for block in report.added:
            print(f"  [{block.kind}] {block.text}")
    if report.removed:
        print("Removed:")
        for block in report.removed:
            print(f"  [{block.kind}] {block.text}")
    if report.modified:
        print("Modified:")
        for change in report.modified:
            print(
                f"  [{change.old.kind}] {change.old.text} -> "
                f"[{change.new.kind}] {change.new.text}"
            )
    print("Typed changes:")
    if typed_changes:
        for change in typed_changes:
            _print_typed_change(change)
    else:
        print("  none")


def _save_snapshot(
    storage: Storage,
    key: str,
    blocks: list[ContentBlock],
    current_hash: str,
    selector: str | None,
    js: bool,
) -> None:
    storage.save(
        key,
        _encode_snapshot(
            Snapshot(
                blocks=blocks,
                content_hash=current_hash,
                selector=selector,
                js=js,
            )
        ),
    )


def run_check(
    url: str,
    *,
    selector: str | None = None,
    js: bool = False,
    learn: bool = False,
    storage: Storage,
) -> int:
    url_hash = _url_hash(url)
    snapshot_key = f"{url_hash}/snapshot.json.gz"
    masks_key = f"{url_hash}/masks.json"

    stored_snapshot_data = storage.load(snapshot_key)
    old_snapshot = (
        _decode_snapshot(stored_snapshot_data)
        if stored_snapshot_data is not None
        else None
    )
    masks = _load_masks(storage.load(masks_key))

    if learn:
        user_masks = [mask for mask in masks if mask.source == "user"]

        def fetch_sample() -> list[ContentBlock]:
            sample_html = _fetch_html(url, js=js)
            sample_blocks = _extract_blocks(sample_html, selector)
            sample_masks = _resolve_selector_masks(sample_html, user_masks)
            return apply_masks(sample_blocks, sample_masks)

        learned_masks = learn_volatility(fetch_sample)
        masks = [*user_masks, *learned_masks]

    html = _fetch_html(url, js=js)
    blocks = _extract_blocks(html, selector)
    effective_masks = _resolve_selector_masks(html, masks)
    current_blocks = normalize(apply_masks(blocks, effective_masks))
    current_hash = content_hash(current_blocks)

    if learn:
        storage.save(masks_key, _encode_masks(masks))

    if old_snapshot is None or not _same_extraction_options(
        old_snapshot,
        selector,
        js,
    ):
        _save_snapshot(
            storage,
            snapshot_key,
            current_blocks,
            current_hash,
            selector,
            js,
        )
        print("baseline saved")
        return 0

    comparable_old_blocks = normalize(
        apply_masks(old_snapshot.blocks, effective_masks)
    )
    comparable_old_hash = content_hash(comparable_old_blocks)
    if comparable_old_hash == current_hash:
        print("no change")
        return 0

    report = diff_blocks(comparable_old_blocks, current_blocks)
    if not report.added and not report.removed and not report.modified:
        print("no change")
        _save_snapshot(
            storage,
            snapshot_key,
            current_blocks,
            current_hash,
            selector,
            js,
        )
        return 0

    typed_changes = extract_typed_changes(report)
    _print_report(report, typed_changes)
    _save_snapshot(
        storage,
        snapshot_key,
        current_blocks,
        current_hash,
        selector,
        js,
    )
    return 0


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch a page, compare it with its last saved snapshot, and report changes."
    )
    parser.add_argument("url")
    parser.add_argument("--selector")
    parser.add_argument("--js", action="store_true")
    parser.add_argument("--learn", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None, *, storage: Storage | None = None) -> int:
    args = _argument_parser().parse_args(argv)
    storage_instance = storage or DiskStorage(Path(__file__).resolve().parent / "snapshots")
    try:
        return run_check(
            args.url,
            selector=args.selector,
            js=args.js,
            learn=args.learn,
            storage=storage_instance,
        )
    except (
        ValueError,
        OSError,
        httpx.HTTPError,
        PlaywrightError,
        EOFError,
        zlib.error,
    ) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
