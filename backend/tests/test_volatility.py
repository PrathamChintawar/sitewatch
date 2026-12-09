import pytest

from app.engine.diff import diff_blocks
from app.engine.extract import ContentBlock
from app.engine.volatility import Mask, apply_masks, learn_volatility

_TICKER_PATH = "html:nth-of-type(1) > body:nth-of-type(1) > span:nth-of-type(1)"
_PRICE_PATH = "html:nth-of-type(1) > body:nth-of-type(1) > p:nth-of-type(1)"


def _page(ticker: int, price: int = 100) -> list[ContentBlock]:
    return [
        ContentBlock(
            kind="paragraph",
            text=f"Ticker: {ticker}",
            dom_path=_TICKER_PATH,
        ),
        ContentBlock(
            kind="paragraph",
            text=f"Price: ${price}",
            dom_path=_PRICE_PATH,
        ),
    ]


def test_rotating_ticker_is_masked_but_price_remains_detectable() -> None:
    ticker_value = 0

    def fetch_fn() -> list[ContentBlock]:
        nonlocal ticker_value
        page = _page(ticker_value)
        ticker_value += 1
        return page

    masks = learn_volatility(fetch_fn, n=6, interval_seconds=0)

    assert masks == [
        Mask(
            selector=None,
            dom_path=_TICKER_PATH,
            source="auto",
            active=True,
            reason="Changed in 5/5 consecutive pairs.",
        )
    ]

    masked_old = apply_masks(_page(10, price=100), masks)
    masked_new = apply_masks(_page(11, price=101), masks)
    report = diff_blocks(masked_old, masked_new)

    assert report.added == []
    assert report.removed == []
    assert len(report.modified) == 1
    assert report.modified[0].old.dom_path == _PRICE_PATH
    assert report.modified[0].new.text == "Price: $101"


def test_volatility_uses_ceiling_of_sixty_percent_of_pairs() -> None:
    samples = iter([0, 1, 1, 2, 2, 3])
    masks = learn_volatility(
        lambda: [
            ContentBlock(
                kind="paragraph",
                text=f"Ticker: {next(samples)}",
                dom_path=_TICKER_PATH,
            )
        ],
        n=6,
        interval_seconds=0,
    )

    assert masks == [
        Mask(
            selector=None,
            dom_path=_TICKER_PATH,
            source="auto",
            reason="Changed in 3/5 consecutive pairs.",
        )
    ]


def test_volatility_does_not_mask_a_path_below_sixty_percent() -> None:
    samples = iter([0, 0, 1, 1, 2, 2])
    masks = learn_volatility(
        lambda: [
            ContentBlock(
                kind="paragraph",
                text=f"Ticker: {next(samples)}",
                dom_path=_TICKER_PATH,
            )
        ],
        n=6,
        interval_seconds=0,
    )

    assert masks == []


def test_apply_masks_matches_paths_and_selector_alias_and_ignores_inactive() -> None:
    ticker = _page(7)[0]
    price = _page(7)[1]
    masks = [
        Mask(selector=_TICKER_PATH, dom_path=None, source="user"),
        Mask(
            selector=None,
            dom_path=_PRICE_PATH,
            source="user",
            active=False,
        ),
    ]

    assert apply_masks([ticker, price], masks) == [price]


@pytest.mark.parametrize(
    ("selector", "dom_path"),
    [
        (None, None),
        ("", None),
        (None, " "),
        ("p", "p:nth-of-type(1)"),
    ],
)
def test_mask_requires_exactly_one_nonempty_selector_or_path(
    selector: str | None,
    dom_path: str | None,
) -> None:
    with pytest.raises(ValueError):
        Mask(selector=selector, dom_path=dom_path, source="user")


@pytest.mark.parametrize(
    ("n", "interval_seconds"),
    [(1, 0), (6, -1), (6, float("inf"))],
)
def test_learn_volatility_rejects_invalid_sampling_options(
    n: int,
    interval_seconds: float,
) -> None:
    with pytest.raises(ValueError):
        learn_volatility(lambda: [], n=n, interval_seconds=interval_seconds)


def test_learn_volatility_propagates_fetch_errors() -> None:
    def fetch_fn() -> list[ContentBlock]:
        raise RuntimeError("fetch failed")

    with pytest.raises(RuntimeError, match="fetch failed"):
        learn_volatility(fetch_fn, n=2, interval_seconds=0)
