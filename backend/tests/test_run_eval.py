import json
from pathlib import Path

import pytest

from eval.run_eval import (
    EvaluationInputError,
    PairOutcome,
    _summarize,
    evaluate_pairs,
    inject_change,
    main,
    print_summary,
)


def _write_pair(
    root: Path,
    name: str,
    before: str,
    after: str,
    *,
    real_change: bool,
    change_type: str | None,
) -> Path:
    pair_dir = root / name
    pair_dir.mkdir(parents=True)
    (pair_dir / "before.html").write_text(before, encoding="utf-8")
    (pair_dir / "after.html").write_text(after, encoding="utf-8")
    (pair_dir / "expected.json").write_text(
        json.dumps({"real_change": real_change, "change_type": change_type}),
        encoding="utf-8",
    )
    return pair_dir


def test_pipeline_flags_price_stock_and_new_paragraph_changes(tmp_path: Path) -> None:
    _write_pair(
        tmp_path,
        "price",
        "<html><body><p>Price: $99.00</p></body></html>",
        "<html><body><p>Price: $79.00</p></body></html>",
        real_change=True,
        change_type="price",
    )
    _write_pair(
        tmp_path,
        "stock",
        "<html><body><p>Sold out</p></body></html>",
        "<html><body><p>In stock</p></body></html>",
        real_change=True,
        change_type="stock",
    )
    _write_pair(
        tmp_path,
        "paragraph",
        "<html><body><p>Product details</p></body></html>",
        "<html><body><p>Product details</p><p>New offer</p></body></html>",
        real_change=True,
        change_type="new_paragraph",
    )

    outcomes, summary = evaluate_pairs(tmp_path)

    assert [outcome.pipeline_match for outcome in outcomes] == [True, True, True]
    assert summary.misses == 0
    assert summary.miss_rate == 0


def test_pipeline_normalization_avoids_junk_alert_while_baseline_flags_it(
    tmp_path: Path,
) -> None:
    _write_pair(
        tmp_path,
        "relative-time",
        "<html><body><p>Posted 3 min ago</p></body></html>",
        "<html><body><p>Posted 5 min ago</p></body></html>",
        real_change=False,
        change_type=None,
    )

    outcomes, summary = evaluate_pairs(tmp_path)

    assert outcomes[0].baseline_alert
    assert not outcomes[0].pipeline_alert
    assert summary.pipeline_false_positives == 0
    assert summary.baseline_false_positives == 1


def test_baseline_collapses_whitespace_before_comparing(tmp_path: Path) -> None:
    _write_pair(
        tmp_path,
        "whitespace",
        "<html><body><p>Product   details</p></body></html>",
        "<html>\n<body><p>Product details</p></body>\n</html>",
        real_change=False,
        change_type=None,
    )

    outcomes, _ = evaluate_pairs(tmp_path)

    assert not outcomes[0].baseline_alert


def test_metrics_enforce_exact_threshold_boundaries() -> None:
    outcomes = [
        PairOutcome(
            name=f"negative-{index}",
            real_change=False,
            change_type=None,
            baseline_alert=True,
            pipeline_alert=index < 3,
            pipeline_match=index < 3,
        )
        for index in range(10)
    ]
    outcomes.extend(
        PairOutcome(
            name=f"positive-{index}",
            real_change=True,
            change_type="price",
            baseline_alert=True,
            pipeline_alert=True,
            pipeline_match=index != 0,
        )
        for index in range(20)
    )

    summary = _summarize(outcomes)

    assert summary.junk_reduction == pytest.approx(0.7)
    assert summary.miss_rate == pytest.approx(0.05)
    assert summary.passed


def test_zero_baseline_junk_rate_and_missing_classes_are_handled() -> None:
    zero_junk = _summarize(
        [
            PairOutcome(
                name="negative",
                real_change=False,
                change_type=None,
                baseline_alert=False,
                pipeline_alert=False,
                pipeline_match=False,
            ),
            PairOutcome(
                name="positive",
                real_change=True,
                change_type="price",
                baseline_alert=True,
                pipeline_alert=True,
                pipeline_match=True,
            ),
        ]
    )
    missing_negative = _summarize(
        [
            PairOutcome(
                name="positive",
                real_change=True,
                change_type="price",
                baseline_alert=True,
                pipeline_alert=True,
                pipeline_match=True,
            )
        ]
    )

    assert zero_junk.junk_reduction == 1
    assert zero_junk.passed
    assert missing_negative.baseline_junk_rate is None
    assert missing_negative.junk_reduction is None
    assert not missing_negative.passed


def test_positive_with_wrong_change_type_counts_as_miss(tmp_path: Path) -> None:
    _write_pair(
        tmp_path,
        "wrong-type",
        "<html><body><p>Price: $99</p></body></html>",
        "<html><body><p>Price: $79</p></body></html>",
        real_change=True,
        change_type="stock",
    )

    outcomes, summary = evaluate_pairs(tmp_path)

    assert outcomes[0].pipeline_alert
    assert not outcomes[0].pipeline_match
    assert summary.misses == 1


def test_injection_appends_escaped_text_without_overwriting_source(
    tmp_path: Path,
) -> None:
    source = tmp_path / "before.html"
    output = tmp_path / "pair" / "after.html"
    original = "<html><body><p>Product</p></body></html>"
    source.write_text(original, encoding="utf-8")

    written = inject_change(
        source,
        output,
        change_type="new_paragraph",
        text="Limited <offer>",
    )

    assert written == output
    assert source.read_text(encoding="utf-8") == original
    assert output.read_text(encoding="utf-8") == (
        "<html><body><p>Product</p><p>Limited &lt;offer&gt;</p></body></html>"
    )


def test_invalid_fixture_fails_fast_with_nonzero_exit(
    tmp_path: Path,
    capsys,
) -> None:
    pair_dir = tmp_path / "incomplete"
    pair_dir.mkdir()
    (pair_dir / "before.html").write_text("<p>before</p>", encoding="utf-8")

    assert main(["--pairs-dir", str(tmp_path)]) == 2

    captured = capsys.readouterr()
    assert "Missing fixture file" in captured.err
    assert "Result:" not in captured.out


@pytest.mark.parametrize(
    ("negative_before", "negative_after", "positive_type"),
    [
        (
            "<html><body><p>Product details</p></body></html>",
            "<html><body><p>Clearance</p></body></html>",
            "price",
        ),
        (
            "<html><body><p>Posted 3 min ago</p></body></html>",
            "<html><body><p>Posted 5 min ago</p></body></html>",
            "stock",
        ),
    ],
)
def test_main_exits_nonzero_when_either_quality_gate_fails(
    tmp_path: Path,
    capsys,
    negative_before: str,
    negative_after: str,
    positive_type: str,
) -> None:
    _write_pair(
        tmp_path,
        "negative",
        negative_before,
        negative_after,
        real_change=False,
        change_type=None,
    )
    _write_pair(
        tmp_path,
        "positive",
        "<html><body><p>Price: $99</p></body></html>",
        "<html><body><p>Price: $79</p></body></html>",
        real_change=True,
        change_type=positive_type,
    )

    assert main(["--pairs-dir", str(tmp_path)]) == 1

    assert "Result: FAIL" in capsys.readouterr().out


def test_empty_fixture_directory_fails_fast(tmp_path: Path) -> None:
    with pytest.raises(EvaluationInputError, match="No fixture pairs"):
        evaluate_pairs(tmp_path)


def test_print_summary_includes_table_and_pass_status(capsys) -> None:
    summary = _summarize(
        [
            PairOutcome(
                name="negative",
                real_change=False,
                change_type=None,
                baseline_alert=True,
                pipeline_alert=False,
                pipeline_match=False,
            ),
            PairOutcome(
                name="positive",
                real_change=True,
                change_type="price",
                baseline_alert=True,
                pipeline_alert=True,
                pipeline_match=True,
            ),
        ]
    )

    print_summary(summary)

    output = capsys.readouterr().out
    assert "Naive baseline" in output
    assert "Pipeline" in output
    assert "Junk alert rate" in output
    assert "Miss rate" in output
    assert "Result: PASS" in output
