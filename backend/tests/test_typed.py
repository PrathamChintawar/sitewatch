from decimal import Decimal

from app.engine.diff import ChangeReport, ModifiedBlock
from app.engine.extract import ContentBlock
from app.engine.typed import (
    TypedChange,
    extract_dates,
    extract_numbers,
    extract_prices,
    extract_stock_statuses,
    extract_typed_changes,
)


def _block(text: str) -> ContentBlock:
    return ContentBlock(kind="paragraph", text=text, dom_path="p:nth-of-type(1)")


def _report(old_text: str, new_text: str) -> ChangeReport:
    old = _block(old_text)
    new = _block(new_text)
    return ChangeReport(
        added=[],
        removed=[],
        modified=[ModifiedBlock(old=old, new=new, word_diff=[])],
        summary="",
    )


def test_extract_prices_handles_requested_currency_formats() -> None:
    values = extract_prices("$1,299.00, €79,99, Rs. 5,000")

    assert [(value.value, value.currency) for value in values] == [
        (Decimal("1299.00"), "USD"),
        (Decimal("79.99"), "EUR"),
        (Decimal("5000"), "INR"),
    ]


def test_extract_dates_requires_explicit_year_and_skips_relative_dates() -> None:
    values = extract_dates("Launched on March 4, 2024; yesterday; July 2025.")

    assert [value.value for value in values] == ["2024-03-04", "2025-07-01"]


def test_extract_stock_statuses_normalizes_negation_and_preserves_order() -> None:
    values = extract_stock_statuses(
        "Not in stock now, but available tomorrow; sold out online."
    )

    assert [value.value for value in values] == [
        "out_of_stock",
        "in_stock",
        "out_of_stock",
    ]


def test_extract_numbers_uses_explicit_locale_separators() -> None:
    english_values = extract_numbers("There are 1,299.00 items and 79,99 more.")
    french_values = extract_numbers("There are 1.299,99 items.", number_locale="fr_FR")

    assert [value.value for value in english_values] == [Decimal("1299.00")]
    assert [value.value for value in french_values] == [Decimal("1299.99")]


def test_typed_changes_skip_numbers_inside_prices_and_dates() -> None:
    changes = extract_typed_changes(
        _report(
            "Price $99.00 on 2024-03-01; 10 items.",
            "Price $79.00 on 2024-04-01; 12 items.",
        )
    )

    assert changes == [
        TypedChange(
            type="price",
            before=Decimal("99.00"),
            after=Decimal("79.00"),
            currency="USD",
        ),
        TypedChange(
            type="date",
            before="2024-03-01",
            after="2024-04-01",
        ),
        TypedChange(
            type="number",
            before=Decimal("10"),
            after=Decimal("12"),
        ),
    ]


def test_added_and_removed_blocks_use_none_for_the_missing_side() -> None:
    added = _block("Available for $79.00")
    removed = _block("Sold out since March 4, 2024")
    report = ChangeReport(
        added=[added],
        removed=[removed],
        modified=[],
        summary="",
    )

    changes = extract_typed_changes(report)

    assert changes == [
        TypedChange("price", None, Decimal("79.00"), "USD"),
        TypedChange("stock_status", None, "in_stock"),
        TypedChange("date", "2024-03-04", None),
        TypedChange("stock_status", "out_of_stock", None),
    ]


def test_currency_change_is_represented_as_removal_and_addition() -> None:
    changes = extract_typed_changes(
        _report("€79,99", "Rs. 5,000")
    )

    assert changes == [
        TypedChange("price", Decimal("79.99"), None, "EUR"),
        TypedChange("price", None, Decimal("5000"), "INR"),
    ]


def test_formatting_only_price_changes_are_ignored() -> None:
    assert extract_typed_changes(_report("$100", "$100.00")) == []
