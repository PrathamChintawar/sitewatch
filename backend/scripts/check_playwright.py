from pathlib import Path

from playwright.sync_api import sync_playwright


def main() -> None:
    screenshot_path = Path(__file__).resolve().parent.parent / "test.png"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto("https://example.com", wait_until="networkidle")
        page.screenshot(path=str(screenshot_path), full_page=True)
        browser.close()
    print(f"Playwright screenshot: {screenshot_path}")


if __name__ == "__main__":
    main()
