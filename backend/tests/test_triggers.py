from decimal import Decimal

import pytest

from app.engine.diff import ChangeReport, ModifiedBlock, diff_blocks
from app.engine.extract import ContentBlock
from app.engine.triggers import Trigger, evaluate_trigger


def _block(text: str, path: str = "p:nth-of-type(1)") -> ContentBlock:
    return ContentBlock(kind="paragraph", text=text, dom_path=path)


def _modified_report(old_text: str, new_text: str) -> ChangeReport:
    return diff_blocks([_block(old_text)], [_block(new_text)])


def test_keyword_appears_and_disappears_compare_changed_sides_case_insensitively() -> None:
    appears = _modified_report("Product details", "New SALE details")
    disappears = _modified_report("Sale is active", "Offer ended")

    assert evaluate_trigger(
        Trigger(type="keyword_appears", keyword="sale"),
        appears,
    )
    assert evaluate_trigger(
        Trigger(type="keyword_disappears", keyword="SALE"),
        disappears,
    )
    assert not evaluate_trigger(
        Trigger(type="keyword_appears", keyword="sale"),
        _modified_report("Sale remains", "Sale updated"),
    )


def test_numeric_price_threshold_uses_after_value_and_currency() -> None:
    report = _modified_report("Price: $99.00", "Price: $79.00")
    trigger = Trigger(
        type="numeric_threshold",
        operator="<",
        threshold=Decimal("80"),
        value_type="price",
        currency="usd",
    )

    assert trigger.currency == "USD"
    assert evaluate_trigger(trigger, report)
    assert not evaluate_trigger(
        Trigger(
            type="numeric_threshold",
            operator="<",
            threshold=Decimal("80"),
            value_type="price",
            currency="EUR",
        ),
        report,
    )


def test_numeric_number_threshold_handles_added_blocks() -> None:
    report = ChangeReport(
        added=[_block("Only 4 items remain")],
        removed=[],
        modified=[],
        summary="",
    )

    assert evaluate_trigger(
        Trigger(
            type="numeric_threshold",
            operator="<",
            threshold=Decimal("5"),
            value_type="number",
        ),
        report,
    )


def test_regex_matches_either_changed_side_case_sensitively() -> None:
    removed_report = diff_blocks([_block("SKU-ABC")], [])

    assert evaluate_trigger(
        Trigger(type="regex_match", pattern=r"SKU-[A-Z]+"),
        removed_report,
    )
    assert not evaluate_trigger(
        Trigger(type="regex_match", pattern=r"sku-[a-z]+"),
        removed_report,
    )


@pytest.mark.parametrize(
    "trigger",
    [
        {"type": "keyword_appears"},
        {"type": "regex_match", "pattern": "["},
        {"type": "numeric_threshold", "operator": "<", "threshold": Decimal("1")},
        {
            "type": "numeric_threshold",
            "operator": "<",
            "threshold": Decimal("1"),
            "value_type": "price",
        },
        {
            "type": "numeric_threshold",
            "operator": "<=",
            "threshold": Decimal("1"),
            "value_type": "number",
        },
    ],
)
def test_invalid_trigger_configuration_raises_value_error(
    trigger: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        Trigger(**trigger)  # type: ignore[arg-type]
