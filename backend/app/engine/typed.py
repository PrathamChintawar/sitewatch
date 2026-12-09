import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

import dateparser.search
from price_parser import Price

from app.engine.diff import ChangeReport, ModifiedBlock
from app.engine.extract import ContentBlock

TypedChangeType = Literal["price", "date", "stock_status", "number"]
TypedValue = Decimal | str

_EXTRACTOR_ORDER: tuple[TypedChangeType, ...] = (
    "price",
    "date",
    "stock_status",
    "number",
)
_CURRENCY = (
    r"(?:US\$|CA\$|AU\$|R\$|\$|€|£|₹|Rs\.?|"
    r"USD|EUR|INR|GBP|CAD|AUD|JPY|CNY|CHF|NZD|SGD|ZAR|BRL|MXN|"
    r"SEK|NOK|DKK|PLN|RUB|KRW|AED|SAR)"
)
_PRICE_NUMBER = (
    r"(?:\d{1,3}(?:[.,\s\u00a0\u202f]\d{3})+(?:[.,]\d+)?"
    r"|\d+(?:[.,]\d+)?)"
)
_PRICE_PATTERN = re.compile(
    rf"(?<![\w])(?:"
    rf"(?P<prefix>{_CURRENCY})\s*(?P<amount_before>{_PRICE_NUMBER})"
    rf"|(?P<amount_after>{_PRICE_NUMBER})\s*(?P<suffix>{_CURRENCY})"
    rf")(?![\w])",
    re.IGNORECASE,
)
_NUMBER_PATTERN = re.compile(r"(?<![\w])[-+]?\d+(?:[.,\s\u00a0\u202f]\d+)*(?![\w])")
_YEAR_PATTERN = re.compile(r"\b\d{4}\b")
_YEAR_ONLY_PATTERN = re.compile(r"\s*\d{4}\s*")
_RELATIVE_DATE_PATTERN = re.compile(
    r"\b(?:today|yesterday|tomorrow|"
    r"\d+\s+(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\s+ago)\b",
    re.IGNORECASE,
)
_STATUS_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:out[\s-]+of[\s-]+stock|sold[\s-]+out|unavailable|not[\s-]+available|not[\s-]+in[\s-]+stock)\b", re.IGNORECASE), "out_of_stock"),
    (re.compile(r"\b(?:in[\s-]+stock|available)\b", re.IGNORECASE), "in_stock"),
)
_COMMA_DECIMAL_LANGUAGES = {
    "bg",
    "cs",
    "da",
    "de",
    "el",
    "es",
    "fi",
    "fr",
    "hr",
    "hu",
    "it",
    "nl",
    "no",
    "pl",
    "pt",
    "ro",
    "ru",
    "sk",
    "sr",
    "sv",
    "tr",
    "uk",
}
_CURRENCY_CODES = {
    "AED",
    "AUD",
    "BRL",
    "CAD",
    "CHF",
    "CNY",
    "DKK",
    "EUR",
    "GBP",
    "INR",
    "JPY",
    "KRW",
    "MXN",
    "NOK",
    "NZD",
    "PLN",
    "RUB",
    "SAR",
    "SEK",
    "SGD",
    "USD",
    "ZAR",
}
_CURRENCY_ALIASES = {
    "$": "USD",
    "us$": "USD",
    "€": "EUR",
    "£": "GBP",
    "₹": "INR",
    "rs": "INR",
    "r$": "BRL",
}


@dataclass(frozen=True)
class ExtractedValue:
    value: TypedValue
    start: int
    end: int
    currency: str | None = None


@dataclass(frozen=True)
class TypedChange:
    type: TypedChangeType
    before: TypedValue | None
    after: TypedValue | None
    currency: str | None = None


def _currency_code(currency: str | None) -> str | None:
    if currency is None:
        return None
    label = currency.strip().rstrip(".")
    normalized = label.casefold()
    if normalized in _CURRENCY_ALIASES:
        return _CURRENCY_ALIASES[normalized]
    code = label.upper()
    return code if code in _CURRENCY_CODES else None


def extract_prices(text: str) -> list[ExtractedValue]:
    values: list[ExtractedValue] = []
    for match in _PRICE_PATTERN.finditer(text):
        parsed = Price.fromstring(match.group())
        if parsed.amount is None:
            continue
        values.append(
            ExtractedValue(
                value=parsed.amount,
                start=match.start(),
                end=match.end(),
                currency=_currency_code(parsed.currency),
            )
        )
    return values


def _overlaps(
    start: int,
    end: int,
    excluded_spans: Sequence[tuple[int, int]],
) -> bool:
    return any(start < excluded_end and excluded_start < end for excluded_start, excluded_end in excluded_spans)


def _find_source_span(text: str, source: str, start_from: int) -> tuple[int, int] | None:
    start = text.find(source, start_from)
    if start < 0:
        start = text.casefold().find(source.casefold(), start_from)
    if start < 0:
        return None
    return start, start + len(source)


def _extract_dates(
    text: str,
    languages: Sequence[str],
    excluded_spans: Sequence[tuple[int, int]],
) -> list[ExtractedValue]:
    if not text.strip():
        return []
    if not languages:
        raise ValueError("At least one date language is required")

    matches = dateparser.search.search_dates(
        text,
        languages=languages,
        settings={
            "PREFER_DAY_OF_MONTH": "first",
            "PREFER_MONTH_OF_YEAR": "first",
        },
    )
    values: list[ExtractedValue] = []
    cursor = 0
    for source, parsed_date in matches or []:
        if (
            not _YEAR_PATTERN.search(source)
            or _YEAR_ONLY_PATTERN.fullmatch(source)
            or _RELATIVE_DATE_PATTERN.search(source)
        ):
            continue
        span = _find_source_span(text, source, cursor)
        if span is None:
            continue
        start, end = span
        cursor = end
        if _overlaps(start, end, excluded_spans):
            continue
        values.append(
            ExtractedValue(
                value=parsed_date.date().isoformat(),
                start=start,
                end=end,
            )
        )
    return values


def extract_dates(
    text: str,
    *,
    languages: Sequence[str] = ("en",),
) -> list[ExtractedValue]:
    return _extract_dates(text, languages, ())


def extract_stock_statuses(text: str) -> list[ExtractedValue]:
    candidates: list[tuple[int, int, str]] = []
    for pattern, status in _STATUS_PATTERNS:
        candidates.extend(
            (match.start(), match.end(), status)
            for match in pattern.finditer(text)
        )

    candidates.sort(key=lambda candidate: (candidate[0], -(candidate[1] - candidate[0])))
    selected: list[tuple[int, int, str]] = []
    for candidate in candidates:
        if any(
            candidate[0] < end and start < candidate[1]
            for start, end, _ in selected
        ):
            continue
        selected.append(candidate)

    selected.sort(key=lambda candidate: candidate[0])
    return [
        ExtractedValue(value=status, start=start, end=end)
        for start, end, status in selected
    ]


def _locale_separators(number_locale: str) -> tuple[str, str, bool]:
    locale_name = number_locale.replace("-", "_")
    language = locale_name.split("_", 1)[0].casefold()
    decimal_separator = "," if language in _COMMA_DECIMAL_LANGUAGES else "."
    group_separator = "." if decimal_separator == "," else ","
    return decimal_separator, group_separator, locale_name.upper().endswith("_IN")


def _valid_grouping(groups: list[str], indian: bool) -> bool:
    if len(groups) < 2 or not all(group.isdigit() for group in groups):
        return False
    if indian:
        return (
            1 <= len(groups[0]) <= 2
            and all(len(group) == 2 for group in groups[1:-1])
            and len(groups[-1]) == 3
        )
    return 1 <= len(groups[0]) <= 3 and all(len(group) == 3 for group in groups[1:])


def _parse_number(value: str, number_locale: str) -> Decimal | None:
    decimal_separator, group_separator, indian = _locale_separators(number_locale)
    raw = value.strip().replace("\u00a0", " ").replace("\u202f", " ")
    sign = ""
    if raw.startswith(("-", "+")):
        sign, raw = raw[0], raw[1:]
    if not raw:
        return None

    if raw.count(decimal_separator) > 1:
        return None
    if decimal_separator in raw:
        integer_part, fraction = raw.rsplit(decimal_separator, 1)
        if not fraction.isdigit():
            return None
    else:
        integer_part, fraction = raw, ""

    if " " in integer_part:
        groups = integer_part.split()
        if not _valid_grouping(groups, indian):
            return None
        integer_part = "".join(groups)

    if group_separator in integer_part:
        groups = integer_part.split(group_separator)
        if not _valid_grouping(groups, indian):
            return None
        integer_part = "".join(groups)

    if not integer_part.isdigit():
        return None

    normalized = sign + integer_part
    if fraction:
        normalized += "." + fraction
    try:
        return Decimal(normalized)
    except InvalidOperation:
        return None


def _extract_numbers(
    text: str,
    number_locale: str,
    excluded_spans: Sequence[tuple[int, int]],
) -> list[ExtractedValue]:
    if not number_locale.strip():
        raise ValueError("number_locale cannot be empty")

    values: list[ExtractedValue] = []
    for match in _NUMBER_PATTERN.finditer(text):
        if _overlaps(match.start(), match.end(), excluded_spans):
            continue
        parsed_number = _parse_number(match.group(), number_locale)
        if parsed_number is not None:
            values.append(
                ExtractedValue(
                    value=parsed_number,
                    start=match.start(),
                    end=match.end(),
                )
            )
    return values


def extract_numbers(
    text: str,
    *,
    number_locale: str = "en_US",
) -> list[ExtractedValue]:
    return _extract_numbers(text, number_locale, ())


def _values_for_block(
    text: str,
    languages: Sequence[str],
    number_locale: str,
) -> dict[TypedChangeType, list[ExtractedValue]]:
    prices = extract_prices(text)
    price_spans = [(value.start, value.end) for value in prices]
    dates = _extract_dates(text, languages, price_spans)
    excluded_number_spans = [
        *price_spans,
        *((value.start, value.end) for value in dates),
    ]
    return {
        "price": prices,
        "date": dates,
        "stock_status": extract_stock_statuses(text),
        "number": _extract_numbers(text, number_locale, excluded_number_spans),
    }


def _single_side_change(
    change_type: TypedChangeType,
    value: ExtractedValue,
    *,
    before: bool,
) -> TypedChange:
    return TypedChange(
        type=change_type,
        before=value.value if before else None,
        after=None if before else value.value,
        currency=value.currency,
    )


def _changes_for_added_or_removed(
    block: ContentBlock,
    *,
    before: bool,
    languages: Sequence[str],
    number_locale: str,
) -> list[TypedChange]:
    values = _values_for_block(block.text, languages, number_locale)
    return [
        _single_side_change(change_type, value, before=before)
        for change_type in _EXTRACTOR_ORDER
        for value in values[change_type]
    ]


def _changes_for_modified(
    change: ModifiedBlock,
    languages: Sequence[str],
    number_locale: str,
) -> list[TypedChange]:
    old_values = _values_for_block(change.old.text, languages, number_locale)
    new_values = _values_for_block(change.new.text, languages, number_locale)
    typed_changes: list[TypedChange] = []

    for change_type in _EXTRACTOR_ORDER:
        old_occurrences = old_values[change_type]
        new_occurrences = new_values[change_type]
        occurrence_count = max(len(old_occurrences), len(new_occurrences))
        for occurrence_index in range(occurrence_count):
            old_value = (
                old_occurrences[occurrence_index]
                if occurrence_index < len(old_occurrences)
                else None
            )
            new_value = (
                new_occurrences[occurrence_index]
                if occurrence_index < len(new_occurrences)
                else None
            )

            if old_value is None and new_value is not None:
                typed_changes.append(
                    _single_side_change(change_type, new_value, before=False)
                )
                continue
            if new_value is None and old_value is not None:
                typed_changes.append(
                    _single_side_change(change_type, old_value, before=True)
                )
                continue
            if old_value is None or new_value is None:
                continue
            if (
                old_value.value == new_value.value
                and old_value.currency == new_value.currency
            ):
                continue
            if change_type == "price" and old_value.currency != new_value.currency:
                typed_changes.append(
                    _single_side_change(change_type, old_value, before=True)
                )
                typed_changes.append(
                    _single_side_change(change_type, new_value, before=False)
                )
                continue
            typed_changes.append(
                TypedChange(
                    type=change_type,
                    before=old_value.value,
                    after=new_value.value,
                    currency=old_value.currency,
                )
            )
    return typed_changes


def extract_typed_changes(
    report: ChangeReport,
    *,
    languages: Sequence[str] = ("en",),
    number_locale: str = "en_US",
) -> list[TypedChange]:
    if not languages:
        raise ValueError("At least one date language is required")
    if not number_locale.strip():
        raise ValueError("number_locale cannot be empty")

    changes: list[TypedChange] = []
    for block in report.added:
        changes.extend(
            _changes_for_added_or_removed(
                block,
                before=False,
                languages=languages,
                number_locale=number_locale,
            )
        )
    for block in report.removed:
        changes.extend(
            _changes_for_added_or_removed(
                block,
                before=True,
                languages=languages,
                number_locale=number_locale,
            )
        )
    for change in report.modified:
        changes.extend(_changes_for_modified(change, languages, number_locale))
    return changes
