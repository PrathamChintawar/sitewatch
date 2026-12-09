import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from app.engine.diff import ChangeReport
from app.engine.typed import extract_typed_changes

TriggerType = Literal[
    "keyword_appears",
    "keyword_disappears",
    "numeric_threshold",
    "regex_match",
]
NumericValueType = Literal["price", "number"]
NumericOperator = Literal["<", ">"]
_TRIGGER_TYPES = {
    "keyword_appears",
    "keyword_disappears",
    "numeric_threshold",
    "regex_match",
}


@dataclass(frozen=True)
class Trigger:
    type: TriggerType
    keyword: str | None = None
    pattern: str | None = None
    operator: NumericOperator | None = None
    threshold: Decimal | None = None
    value_type: NumericValueType | None = None
    currency: str | None = None

    def __post_init__(self) -> None:
        if self.type not in _TRIGGER_TYPES:
            raise ValueError("Unsupported trigger type")

        if self.type in {"keyword_appears", "keyword_disappears"}:
            if self.keyword is None or not self.keyword.strip():
                raise ValueError("Keyword triggers require a non-empty keyword")
            if any(
                value is not None
                for value in (
                    self.pattern,
                    self.operator,
                    self.threshold,
                    self.value_type,
                    self.currency,
                )
            ):
                raise ValueError("Keyword triggers accept only the keyword field")
            return

        if self.type == "regex_match":
            if self.pattern is None or not self.pattern:
                raise ValueError("Regex triggers require a non-empty pattern")
            try:
                re.compile(self.pattern)
            except re.error as exc:
                raise ValueError("Invalid regex pattern") from exc
            if any(
                value is not None
                for value in (
                    self.keyword,
                    self.operator,
                    self.threshold,
                    self.value_type,
                    self.currency,
                )
            ):
                raise ValueError("Regex triggers accept only the pattern field")
            return

        if self.keyword is not None or self.pattern is not None:
            raise ValueError("Numeric triggers do not accept keyword or pattern fields")
        if self.operator not in {"<", ">"}:
            raise ValueError("Numeric triggers require '<' or '>' as operator")
        if (
            self.threshold is None
            or not isinstance(self.threshold, Decimal)
            or not self.threshold.is_finite()
        ):
            raise ValueError("Numeric triggers require a finite Decimal threshold")
        if self.value_type not in {"price", "number"}:
            raise ValueError("Numeric triggers require value_type 'price' or 'number'")
        if self.value_type == "price":
            if self.currency is None or not re.fullmatch(r"[A-Za-z]{3}", self.currency):
                raise ValueError("Price thresholds require a three-letter currency code")
            object.__setattr__(self, "currency", self.currency.upper())
        elif self.currency is not None:
            raise ValueError("Number thresholds do not accept a currency")


def _changed_side_text(report: ChangeReport) -> tuple[str, str]:
    old_text = "\n".join(
        [
            *(block.text for block in report.removed),
            *(change.old.text for change in report.modified),
        ]
    )
    new_text = "\n".join(
        [
            *(block.text for block in report.added),
            *(change.new.text for change in report.modified),
        ]
    )
    return old_text, new_text


def evaluate_trigger(
    trigger: Trigger,
    report: ChangeReport,
    *,
    languages: Sequence[str] = ("en",),
    number_locale: str = "en_US",
) -> bool:
    old_text, new_text = _changed_side_text(report)

    if trigger.type == "keyword_appears":
        keyword = trigger.keyword.casefold()
        return keyword not in old_text.casefold() and keyword in new_text.casefold()

    if trigger.type == "keyword_disappears":
        keyword = trigger.keyword.casefold()
        return keyword in old_text.casefold() and keyword not in new_text.casefold()

    if trigger.type == "regex_match":
        pattern = re.compile(trigger.pattern)
        return pattern.search(old_text) is not None or pattern.search(new_text) is not None

    for typed_change in extract_typed_changes(
        report,
        languages=languages,
        number_locale=number_locale,
    ):
        if typed_change.type != trigger.value_type or typed_change.after is None:
            continue
        if trigger.value_type == "price" and typed_change.currency != trigger.currency:
            continue
        if not isinstance(typed_change.after, Decimal):
            continue
        if trigger.operator == "<" and typed_change.after < trigger.threshold:
            return True
        if trigger.operator == ">" and typed_change.after > trigger.threshold:
            return True
    return False
