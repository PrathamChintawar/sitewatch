import argparse
import html
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Sequence

from selectolax.lexbor import LexborHTMLParser

from app.engine.diff import ChangeReport, diff_blocks
from app.engine.extract import extract_main
from app.engine.normalize import normalize
from app.engine.typed import TypedChange, extract_typed_changes

ChangeType = Literal["price", "stock", "new_paragraph"]
_CHANGE_TYPES = {"price", "stock", "new_paragraph"}
_JUNK_REDUCTION_THRESHOLD = 0.70
_MISS_RATE_THRESHOLD = 0.05


class EvaluationInputError(ValueError):
    pass


@dataclass(frozen=True)
class PairOutcome:
    name: str
    real_change: bool
    change_type: ChangeType | None
    baseline_alert: bool
    pipeline_alert: bool
    pipeline_match: bool


@dataclass(frozen=True)
class EvaluationSummary:
    pair_count: int
    positive_count: int
    negative_count: int
    baseline_false_positives: int
    pipeline_false_positives: int
    misses: int
    baseline_junk_rate: float | None
    pipeline_junk_rate: float | None
    junk_reduction: float | None
    miss_rate: float | None
    passed: bool


def _read_utf8(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise EvaluationInputError(f"Could not read {path}: {exc}") from exc


def _load_expected(path: Path) -> tuple[bool, ChangeType | None]:
    try:
        expected = json.loads(_read_utf8(path))
    except json.JSONDecodeError as exc:
        raise EvaluationInputError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(expected, dict) or not isinstance(
        expected.get("real_change"), bool
    ) or "change_type" not in expected:
        raise EvaluationInputError(
            f"{path} must contain real_change and change_type fields"
        )

    real_change = expected["real_change"]
    change_type = expected.get("change_type")
    if real_change:
        if not isinstance(change_type, str) or change_type not in _CHANGE_TYPES:
            raise EvaluationInputError(
                f"{path} must set change_type to price, stock, or new_paragraph"
            )
        return real_change, change_type
    if change_type is not None:
        raise EvaluationInputError(
            f"{path} must set change_type to null when real_change is false"
        )
    return real_change, None


def _full_page_text(source: str) -> str:
    parser = LexborHTMLParser(source)
    return " ".join(parser.root.text(separator=" ", strip=True).split())


def _has_change(report: ChangeReport) -> bool:
    return bool(report.added or report.removed or report.modified)


def _matches_expected_type(
    report: ChangeReport,
    typed_changes: list[TypedChange],
    change_type: ChangeType,
) -> bool:
    if change_type == "price":
        return any(change.type == "price" for change in typed_changes)
    if change_type == "stock":
        return any(change.type == "stock_status" for change in typed_changes)
    return any(block.kind == "paragraph" for block in report.added)


def _evaluate_pair(
    pair_dir: Path,
    before_html: str,
    after_html: str,
    real_change: bool,
    change_type: ChangeType | None,
) -> PairOutcome:
    before_blocks = normalize(extract_main(before_html))
    after_blocks = normalize(extract_main(after_html))
    report = diff_blocks(before_blocks, after_blocks)
    pipeline_alert = _has_change(report)
    typed_changes = extract_typed_changes(report) if pipeline_alert else []
    pipeline_match = pipeline_alert
    if real_change:
        if change_type is None:
            raise EvaluationInputError(
                f"Positive fixture pair {pair_dir.name} has no change_type"
            )
        pipeline_match = pipeline_alert and _matches_expected_type(
            report,
            typed_changes,
            change_type,
        )

    return PairOutcome(
        name=pair_dir.name,
        real_change=real_change,
        change_type=change_type,
        baseline_alert=_full_page_text(before_html) != _full_page_text(after_html),
        pipeline_alert=pipeline_alert,
        pipeline_match=pipeline_match,
    )


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return numerator / denominator


def _summarize(outcomes: list[PairOutcome]) -> EvaluationSummary:
    positive_count = sum(outcome.real_change for outcome in outcomes)
    negative_count = len(outcomes) - positive_count
    baseline_false_positives = sum(
        not outcome.real_change and outcome.baseline_alert for outcome in outcomes
    )
    pipeline_false_positives = sum(
        not outcome.real_change and outcome.pipeline_alert for outcome in outcomes
    )
    misses = sum(
        outcome.real_change and not outcome.pipeline_match for outcome in outcomes
    )
    baseline_junk_rate = _rate(baseline_false_positives, negative_count)
    pipeline_junk_rate = _rate(pipeline_false_positives, negative_count)
    miss_rate = _rate(misses, positive_count)

    junk_reduction: float | None = None
    if baseline_junk_rate is not None and pipeline_junk_rate is not None:
        if baseline_junk_rate == 0:
            junk_reduction = 1.0 if pipeline_junk_rate == 0 else 0.0
        else:
            junk_reduction = (
                baseline_junk_rate - pipeline_junk_rate
            ) / baseline_junk_rate

    passed = (
        junk_reduction is not None
        and miss_rate is not None
        and junk_reduction >= _JUNK_REDUCTION_THRESHOLD
        and miss_rate <= _MISS_RATE_THRESHOLD
    )
    return EvaluationSummary(
        pair_count=len(outcomes),
        positive_count=positive_count,
        negative_count=negative_count,
        baseline_false_positives=baseline_false_positives,
        pipeline_false_positives=pipeline_false_positives,
        misses=misses,
        baseline_junk_rate=baseline_junk_rate,
        pipeline_junk_rate=pipeline_junk_rate,
        junk_reduction=junk_reduction,
        miss_rate=miss_rate,
        passed=passed,
    )


def evaluate_pairs(pairs_dir: Path) -> tuple[list[PairOutcome], EvaluationSummary]:
    pairs_dir = Path(pairs_dir)
    if not pairs_dir.is_dir():
        raise EvaluationInputError(f"Fixture-pairs directory does not exist: {pairs_dir}")
    try:
        pair_dirs = sorted(path for path in pairs_dir.iterdir() if path.is_dir())
    except OSError as exc:
        raise EvaluationInputError(f"Could not list {pairs_dir}: {exc}") from exc
    if not pair_dirs:
        raise EvaluationInputError(f"No fixture pairs found in {pairs_dir}")

    outcomes: list[PairOutcome] = []
    for pair_dir in pair_dirs:
        before_path = pair_dir / "before.html"
        after_path = pair_dir / "after.html"
        expected_path = pair_dir / "expected.json"
        for required_path in (before_path, after_path, expected_path):
            if not required_path.is_file():
                raise EvaluationInputError(f"Missing fixture file: {required_path}")

        before_html = _read_utf8(before_path)
        after_html = _read_utf8(after_path)
        real_change, change_type = _load_expected(expected_path)
        outcomes.append(
            _evaluate_pair(
                pair_dir,
                before_html,
                after_html,
                real_change,
                change_type,
            )
        )

    return outcomes, _summarize(outcomes)


def _format_rate(rate: float | None, numerator: int, denominator: int) -> str:
    if rate is None:
        return f"N/A ({numerator}/{denominator})"
    return f"{rate:.2%} ({numerator}/{denominator})"


def print_summary(summary: EvaluationSummary) -> None:
    rows = [
        (
            "Junk alert rate",
            _format_rate(
                summary.baseline_junk_rate,
                summary.baseline_false_positives,
                summary.negative_count,
            ),
            _format_rate(
                summary.pipeline_junk_rate,
                summary.pipeline_false_positives,
                summary.negative_count,
            ),
        ),
        (
            "Miss rate",
            "—",
            _format_rate(summary.miss_rate, summary.misses, summary.positive_count),
        ),
        (
            "Junk reduction",
            "—",
            "N/A" if summary.junk_reduction is None else f"{summary.junk_reduction:.2%}",
        ),
    ]
    metric_width = max(len("Metric"), *(len(row[0]) for row in rows))
    baseline_width = max(
        len("Naive baseline"),
        *(len(row[1]) for row in rows),
    )
    pipeline_width = max(len("Pipeline"), *(len(row[2]) for row in rows))
    print(
        f"{'Metric':<{metric_width}}  "
        f"{'Naive baseline':>{baseline_width}}  "
        f"{'Pipeline':>{pipeline_width}}"
    )
    for metric, baseline, pipeline in rows:
        print(
            f"{metric:<{metric_width}}  "
            f"{baseline:>{baseline_width}}  "
            f"{pipeline:>{pipeline_width}}"
        )
    print(f"Pairs: {summary.pair_count} ({summary.negative_count} negative, {summary.positive_count} positive)")
    print(f"Result: {'PASS' if summary.passed else 'FAIL'}")


def inject_change(
    source_path: Path,
    output_path: Path,
    change_type: ChangeType,
    text: str,
) -> Path:
    source_path = Path(source_path)
    output_path = Path(output_path)
    if source_path.resolve() == output_path.resolve():
        raise ValueError("The injection output path must not overwrite the source file")
    if not isinstance(change_type, str) or change_type not in _CHANGE_TYPES:
        raise ValueError(f"Unsupported change type: {change_type}")
    if not text.strip():
        raise ValueError("Injected paragraph text cannot be empty")

    source = _read_utf8(source_path)
    paragraph = f"<p>{html.escape(text)}</p>"
    body_close = re.search(r"</body\s*>", source, re.IGNORECASE)
    if body_close:
        modified = source[: body_close.start()] + paragraph + source[body_close.start() :]
    else:
        html_close = re.search(r"</html\s*>", source, re.IGNORECASE)
        has_body = re.search(r"<body(?:\s[^>]*)?>", source, re.IGNORECASE)
        insertion = paragraph if has_body else f"<body>{paragraph}</body>"
        if html_close:
            modified = source[: html_close.start()] + insertion + source[html_close.start() :]
        else:
            modified = source + insertion

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(modified, encoding="utf-8")
    except OSError as exc:
        raise EvaluationInputError(f"Could not write {output_path}: {exc}") from exc
    return output_path


def _argument_parser() -> argparse.ArgumentParser:
    default_pairs_dir = Path(__file__).resolve().parents[1] / "fixtures" / "pairs"
    parser = argparse.ArgumentParser(
        description="Evaluate the change pipeline against fixture pairs."
    )
    parser.add_argument(
        "--pairs-dir",
        type=Path,
        default=default_pairs_dir,
        help="Fixture directory (default: backend/fixtures/pairs)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _argument_parser().parse_args(argv)
    try:
        _, summary = evaluate_pairs(args.pairs_dir)
    except EvaluationInputError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print_summary(summary)
    return 0 if summary.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
