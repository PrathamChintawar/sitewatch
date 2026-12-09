import gzip
import hashlib
import json
from pathlib import Path

from app.engine.extract import ContentBlock
from app.engine.fetcher import BrowserFetchResult, HttpFetchResult
from app.engine.volatility import Mask
from app.storage.disk import DiskStorage
import check


def _block(text: str, path: str = "html:nth-of-type(1) > p:nth-of-type(1)") -> ContentBlock:
    return ContentBlock(kind="paragraph", text=text, dom_path=path)


def _http_result(url: str, body: str) -> HttpFetchResult:
    return HttpFetchResult(
        final_url=url,
        status=200,
        headers={"content-type": "text/html; charset=utf-8"},
        body=body.encode("utf-8"),
        elapsed=0.0,
    )


def _snapshot_key(url: str) -> str:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return f"{digest}/snapshot.json.gz"


def test_main_saves_baseline_then_prints_exact_no_change(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    url = "https://example.com/product"
    storage = DiskStorage(tmp_path)
    monkeypatch.setattr(
        check,
        "fetch_http",
        lambda value: _http_result(value, "<p>Price: $99.00</p>"),
    )
    monkeypatch.setattr(
        check,
        "extract_main",
        lambda html: [_block("Price: $99.00")],
    )

    assert check.main([url], storage=storage) == 0
    assert capsys.readouterr().out == "baseline saved\n"
    saved_snapshot = storage.load(_snapshot_key(url))
    assert saved_snapshot is not None
    assert gzip.decompress(saved_snapshot)

    assert check.main([url], storage=storage) == 0
    assert capsys.readouterr().out == "no change\n"


def test_main_prints_full_diff_and_typed_price_change_then_saves(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    url = "https://example.com/product"
    storage = DiskStorage(tmp_path)
    current_html = "<p>Price: $99.00</p>"
    current_text = "Price: $99.00"
    monkeypatch.setattr(
        check,
        "fetch_http",
        lambda value: _http_result(value, current_html),
    )
    monkeypatch.setattr(check, "extract_main", lambda html: [_block(current_text)])

    check.run_check(url, storage=storage)
    capsys.readouterr()

    current_html = "<p>Price: $79.00</p>"
    current_text = "Price: $79.00"
    assert check.main([url], storage=storage) == 0
    output = capsys.readouterr().out
    assert "Modified:" in output
    assert "Price: $99.00 -> [paragraph] Price: $79.00" in output
    assert "price (USD): 99.00 -> 79.00" in output

    updated = check._decode_snapshot(storage.load(_snapshot_key(url)))
    assert updated.blocks == [_block("Price: $79.00")]


def test_main_uses_browser_and_selector_options(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    url = "https://example.com/app"
    storage = DiskStorage(tmp_path)
    calls: list[str] = []

    def fetch_browser(value: str) -> BrowserFetchResult:
        calls.append(value)
        return BrowserFetchResult(html="<main>rendered</main>", screenshot=None)

    monkeypatch.setattr(check, "fetch_browser", fetch_browser)
    monkeypatch.setattr(
        check,
        "extract_selector",
        lambda html, selector: [_block("Rendered content")],
    )

    assert check.main([url, "--selector", "main", "--js"], storage=storage) == 0

    assert calls == [url]
    assert capsys.readouterr().out == "baseline saved\n"
    snapshot = check._decode_snapshot(storage.load(_snapshot_key(url)))
    assert snapshot.selector == "main"
    assert snapshot.js


def test_learn_preserves_user_masks_replaces_auto_and_applies_now(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    url = "https://example.com/volatile"
    storage = DiskStorage(tmp_path)
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    masks_key = f"{digest}/masks.json"
    user_mask = Mask(
        selector="#ad",
        dom_path=None,
        source="user",
        reason="manual",
    )
    old_auto_mask = Mask(
        selector=None,
        dom_path="old-path",
        source="auto",
        reason="old",
    )
    storage.save(
        masks_key,
        json.dumps(
            [
                {
                    "selector": user_mask.selector,
                    "dom_path": user_mask.dom_path,
                    "source": user_mask.source,
                    "active": user_mask.active,
                    "reason": user_mask.reason,
                },
                {
                    "selector": old_auto_mask.selector,
                    "dom_path": old_auto_mask.dom_path,
                    "source": old_auto_mask.source,
                    "active": old_auto_mask.active,
                    "reason": old_auto_mask.reason,
                },
            ]
        ).encode("utf-8"),
    )
    ticker = _block("Ticker: 20", "html:nth-of-type(1) > span:nth-of-type(1)")
    price = _block("Price: $79.00")
    monkeypatch.setattr(
        check,
        "fetch_http",
        lambda value: _http_result(value, "<html>page</html>"),
    )
    monkeypatch.setattr(check, "extract_main", lambda html: [ticker, price])
    monkeypatch.setattr(
        check,
        "extract_selector",
        lambda html, selector: [ticker] if selector == "#ad" else [],
    )
    monkeypatch.setattr(
        check,
        "learn_volatility",
        lambda fetch_fn: [
            Mask(
                selector=None,
                dom_path=ticker.dom_path,
                source="auto",
                reason="ticker",
            )
        ],
    )

    assert check.main([url, "--learn"], storage=storage) == 0

    saved_masks = check._load_masks(storage.load(masks_key))
    assert saved_masks == [
        user_mask,
        Mask(
            selector=None,
            dom_path=ticker.dom_path,
            source="auto",
            reason="ticker",
        ),
    ]
    snapshot = check._decode_snapshot(storage.load(_snapshot_key(url)))
    assert snapshot.blocks == [price]
    assert capsys.readouterr().out == "baseline saved\n"


def test_option_change_resets_baseline_instead_of_reporting_diff(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    url = "https://example.com/options"
    storage = DiskStorage(tmp_path)
    current_text = "old content"
    monkeypatch.setattr(check, "fetch_http", lambda value: _http_result(value, "page"))
    monkeypatch.setattr(check, "extract_main", lambda html: [_block(current_text)])
    monkeypatch.setattr(
        check,
        "extract_selector",
        lambda html, selector: [_block(current_text)],
    )

    check.run_check(url, storage=storage)
    capsys.readouterr()
    current_text = "new content"

    assert check.main([url, "--selector", "p"], storage=storage) == 0

    assert capsys.readouterr().out == "baseline saved\n"
    snapshot = check._decode_snapshot(storage.load(_snapshot_key(url)))
    assert snapshot.blocks == [_block("new content")]
    assert snapshot.selector == "p"


def test_reordered_identical_blocks_print_no_change_and_refresh_snapshot(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    url = "https://example.com/reordered"
    storage = DiskStorage(tmp_path)
    current_blocks = [_block("First"), _block("Second", "html:nth-of-type(1) > p:nth-of-type(2)")]
    monkeypatch.setattr(check, "fetch_http", lambda value: _http_result(value, "page"))
    monkeypatch.setattr(check, "extract_main", lambda html: current_blocks)

    check.run_check(url, storage=storage)
    capsys.readouterr()
    current_blocks = list(reversed(current_blocks))

    assert check.main([url], storage=storage) == 0

    assert capsys.readouterr().out == "no change\n"
    snapshot = check._decode_snapshot(storage.load(_snapshot_key(url)))
    assert snapshot.blocks == current_blocks


def test_learn_masks_previous_ticker_and_reports_real_price_change(
    monkeypatch,
    capsys,
    tmp_path: Path,
) -> None:
    url = "https://example.com/learn-existing"
    storage = DiskStorage(tmp_path)
    ticker_path = "html:nth-of-type(1) > span:nth-of-type(1)"
    price_path = "html:nth-of-type(1) > p:nth-of-type(1)"
    current_price = 100

    def page_blocks() -> list[ContentBlock]:
        return [
            _block(f"Ticker: {current_price}", ticker_path),
            _block(f"Price: ${current_price}", price_path),
        ]

    monkeypatch.setattr(check, "fetch_http", lambda value: _http_result(value, "page"))
    monkeypatch.setattr(check, "extract_main", lambda html: page_blocks())

    check.run_check(url, storage=storage)
    capsys.readouterr()
    current_price = 101
    monkeypatch.setattr(
        check,
        "learn_volatility",
        lambda fetch_fn: [
            Mask(selector=None, dom_path=ticker_path, source="auto", reason="ticker")
        ],
    )

    assert check.main([url, "--learn"], storage=storage) == 0

    output = capsys.readouterr().out
    assert "Removed:" not in output
    assert "Ticker:" not in output
    assert "Price: $100 -> [paragraph] Price: $101" in output
    assert "price (USD): 100 -> 101" in output


def test_corrupt_snapshot_fails_without_overwriting_it(
    capsys,
    tmp_path: Path,
) -> None:
    url = "https://example.com/corrupt"
    storage = DiskStorage(tmp_path)
    key = _snapshot_key(url)
    corrupt_data = b"not-gzip"
    storage.save(key, corrupt_data)

    assert check.main([url], storage=storage) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("Error: Stored snapshot")
    assert storage.load(key) == corrupt_data
