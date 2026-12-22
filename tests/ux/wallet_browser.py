"""Run from the repo root using Python Playwright, with Chromium and WebKit installed."""
import os
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

STATIC = Path("src/omunta/wallet/static")
ACCOUNT = "omt" + "1" * 72
ROWS = [
    dict(direction="in", status="finalized", time=1770000000, amount=1000000000,
         coin="a"*64, txid="c"*64, recipient=ACCOUNT, sources=["omt"+"3"*72],
         message="Hello <img> " + "y"*150, has_message=True, fee=10000),
    dict(direction="out", status="finalized", time=1769999990, amount=24000000000,
         txid="b"*64, recipient="omt"+"3"*72, sources=[ACCOUNT], change=1500000000,
         change_address=ACCOUNT, fee=10000)]
PREVIEW = dict(amount=8000000000, step=42, observed=1770000000)
OPEN = dict(activity=ROWS, addresses=[dict(address=ACCOUNT, index=0, label="Main", kem_public="f"*2368)])
FRESH = dict(OPEN, sync=dict(sync="synchronized", verified_step=99), coins=[],
             balance=dict(spendable=9000000000, unverified_incoming=0, pending_outgoing=0,
                          coins=1, largest_coin=9000000000))


def run(browser, width, language, scheme):
    page = browser.new_page(viewport=dict(width=width, height=844), locale=language, color_scheme=scheme)
    page.set_default_timeout(5000)
    calls, errors = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def route(r):
        path = urlparse(r.request.url).path
        if not path.startswith("/api/"):
            return r.fulfill(path=STATIC / (path[1:] or "index.html"))
        calls.append(path)
        response = {"/api/state": dict(unlocked=True, network_fingerprint="e"*64, node="local", idle_lock_seconds=600),
                    "/api/balance-preview": dict(OPEN, preview=PREVIEW),
                    "/api/dashboard": FRESH if calls.count(path) > 1 else dict(checking=True, progress=[42, 99])}
        r.fulfill(json=response[path])

    page.route("http://localhost/**", route)
    page.goto("http://localhost/#overview")
    page.wait_for_selector("#recent .movement")
    assert "80" in page.inner_text("#bal-spendable")
    assert page.inner_text("#send-available") == "–"
    assert not page.locator("#recent img").count()
    page.locator("#recent a").first.click()
    page.wait_for_selector("#tx-detail bdi")
    assert "Hello <img>" in page.inner_text("#tx-detail")
    assert "2026" in page.inner_text("#tx-detail")
    page.click('[data-filter="message"]')
    assert page.locator("#history-list a").count() == 1
    page.click('[data-filter="out"]')
    page.locator("#history-list a").first.click()
    page.wait_for_function('document.querySelector("#tx-detail").innerText.includes("240")')
    assert "15" in page.inner_text("#tx-detail") and "240" in page.inner_text("#tx-detail")
    page.wait_for_function('document.querySelector("#send-available").textContent.includes("90")')
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors and "/api/history" not in calls
    print(browser.browser_type.name, width, language, scheme, calls)
    if os.getenv("WALLET_VIEWS"):
        page.screenshot(path=f"{os.environ['WALLET_VIEWS']}/{width}.png")
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        for engine in [pw.chromium, pw.webkit]:
            opts = {}
            if engine == pw.webkit and os.getenv("WALLET_WEBKIT"):
                opts["executable_path"] = os.environ["WALLET_WEBKIT"]
            engine_browser = engine.launch(**opts)
            for case in [(360, "de-DE", "dark"), (768, "de-DE", "light"), (1366, "en-US", "light")]:
                run(engine_browser, *case)
            engine_browser.close()
