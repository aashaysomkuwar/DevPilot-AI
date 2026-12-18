"""Use a fresh browser profile against a running DevPilot demo."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

url = os.getenv("DEV_URL", "http://127.0.0.1:5173")
out = os.getenv("CAPTURE_DIR")


def capture(page, name):
    if out:
        Path(out).mkdir(exist_ok=True, parents=True)
        page.screenshot(path=str(Path(out) / (name + ".png")))


def test_workspace():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH")
        )
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(18000)
        page.goto(url)
        try:
            expect(page.locator("h1")).to_have_text("orbit-pay", timeout=60000)
            page.wait_for_timeout(380)
            capture(page, "workspace")
            page.get_by_text("Explain the checkout flow").click()
            expect(page.locator(".answer")).to_contain_text("checkout")
            page.locator(".citations button").first.click()
            expect(page.locator(".monaco-editor").first).to_be_visible()
            expect(page.locator(".fileBar select")).to_have_value("ledger/checkout.py")
            page.get_by_title("Search", exact=True).click()
            page.get_by_label("Search code").fill("average_order_value")
            page.locator(".searchForm button").click()
            expect(page.locator(".result").first).to_contain_text("analytics.py")
            page.locator(".result").first.click()
            expect(page.locator(".fileBar select")).to_have_value("ledger/analytics.py")
            page.get_by_title("Overview", exact=True).click()
            page.get_by_text("Division by zero on empty input").click()
            page.get_by_role("button", name="Generate fix").click()
            expect(page.get_by_text("Apply to demo")).to_be_visible(timeout=90000)
            expect(page.locator(".test").last).to_contain_text("Passed")
            expect(page.locator(".monaco-diff-editor").first).to_be_visible()
            page.locator(".diffs").scroll_into_view_if_needed()
            page.wait_for_timeout(650)
            capture(page, "review")
            page.get_by_text("Regression test", exact=True).click()
            expect(page.locator(".diff")).to_contain_text("test_devpilot")
            page.get_by_text("Apply to demo").click()
            page.get_by_text("Confirm approval").click()
            expect(page.locator(".info").first).to_contain_text("applied")
            page.get_by_title("Overview", exact=True).click()
            expect(page.locator(".metric2 strong")).to_have_text("2")
            page.get_by_text("Run tests", exact=True).click()
            expect(page.locator(".test").last).to_contain_text("Passed", timeout=60000)
            page.get_by_title("Toggle theme").click()
            page.get_by_title("Toggle sidebar").click()
            expect(page.locator(".side")).to_have_class("side mini")
            page.reload()
            expect(page.locator(".answer")).to_contain_text("checkout")
            page.get_by_title("Close assistant").click()
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(400)
            assert page.locator("main").bounding_box()["width"] <= 390
            capture(page, "mobile")
            page.get_by_title("Open sidebar").click()
            page.get_by_title("Issues", exact=True).click()
            expect(page.locator("h2").first).to_have_text("Issues")
            page.get_by_title("Reset demo").click()
            page.get_by_role("dialog").get_by_role("button", name="Reset demo").click()
            expect(page.locator(".metric2 strong")).to_have_text("3")
            if errors:
                raise AssertionError(errors)
            print(
                "PASS desktop and mobile, chat, citations, search, diff, patch approval, tests, theme, navigation, persistence and reset"
            )
        except Exception:
            print(page.locator("body").inner_text()[:2300], errors)
            capture(page, "failed")
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    test_workspace()
