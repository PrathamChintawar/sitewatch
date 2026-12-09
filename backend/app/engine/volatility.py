import math
import time
from collections import Counter
from dataclasses import dataclass
from typing import Callable, Literal

from app.engine.diff import ChangeReport, diff_blocks
from app.engine.extract import ContentBlock

MaskSource = Literal["auto", "user"]
_VOLATILITY_RATIO = 0.6


@dataclass(frozen=True)
class Mask:
    selector: str | None
    dom_path: str | None
    source: MaskSource
    active: bool = True
    reason: str = ""

    def __post_init__(self) -> None:
        has_selector = self.selector is not None
        has_dom_path = self.dom_path is not None
        if has_selector == has_dom_path:
            raise ValueError("A mask must specify exactly one selector or DOM path")
        if self.selector is not None and not self.selector.strip():
            raise ValueError("Mask selector cannot be empty")
        if self.dom_path is not None and not self.dom_path.strip():
            raise ValueError("Mask DOM path cannot be empty")
        if self.source not in {"auto", "user"}:
            raise ValueError("Mask source must be 'auto' or 'user'")


def _changed_paths(report: ChangeReport) -> set[str]:
    changed_paths = {
        block.dom_path
        for block in (*report.added, *report.removed)
        if block.dom_path is not None
    }
    for change in report.modified:
        if change.old.dom_path is not None:
            changed_paths.add(change.old.dom_path)
        if change.new.dom_path is not None:
            changed_paths.add(change.new.dom_path)
    return changed_paths


def learn_volatility(
    fetch_fn: Callable[[], list[ContentBlock]],
    n: int = 6,
    interval_seconds: float = 1.0,
) -> list[Mask]:
    if not isinstance(n, int) or isinstance(n, bool) or n < 2:
        raise ValueError("n must be at least 2")
    if not math.isfinite(interval_seconds) or interval_seconds < 0:
        raise ValueError("interval_seconds must be finite and nonnegative")

    changed_pair_counts: Counter[str] = Counter()
    previous_blocks = fetch_fn()
    pair_count = n - 1

    for pair_index in range(pair_count):
        if interval_seconds > 0:
            time.sleep(interval_seconds)
        current_blocks = fetch_fn()
        report = diff_blocks(previous_blocks, current_blocks)
        changed_pair_counts.update(_changed_paths(report))
        previous_blocks = current_blocks

    minimum_changed_pairs = math.ceil(_VOLATILITY_RATIO * pair_count)
    return [
        Mask(
            selector=None,
            dom_path=dom_path,
            source="auto",
            reason=(
                f"Changed in {changed_pair_counts[dom_path]}/"
                f"{pair_count} consecutive pairs."
            ),
        )
        for dom_path in sorted(changed_pair_counts)
        if changed_pair_counts[dom_path] >= minimum_changed_pairs
    ]


def apply_masks(
    blocks: list[ContentBlock],
    masks: list[Mask],
) -> list[ContentBlock]:
    masked_paths = {
        mask.dom_path if mask.dom_path is not None else mask.selector
        for mask in masks
        if mask.active
    }
    return [block for block in blocks if block.dom_path not in masked_paths]
