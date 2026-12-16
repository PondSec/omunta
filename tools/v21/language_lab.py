"""Offline onboarding smoke test. Never reuse an operator wallet."""
import json
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path="/usr/bin/chromium")
        page = browser.new_page(viewport={"width": 390, "height": 844})
        errors = []
        page.on("pageerror", errors.append)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        server = subprocess.Popen([sys.executable, "-m", "omunta.wallet.server",
                                   "--port", str(port), "--network", "ab" * 32,
                                   "--node", "http://127.0.0.1:1", "--data-dir", directory])
        try:
            token = Path(directory, "wallet-ui.token")
            for _ in range(100):
                if token.exists() and token.stat().st_size:
                    break
                time.sleep(.05)
            page.goto(f"http://127.0.0.1:{port}/")
            page.evaluate("t => sessionStorage.setItem('omunta-token', t)", token.read_text().strip())
            page.reload()
            title = page.locator("#gate-title")
            expect(title).to_have_text("Set up wallet")
            page.select_option("#gate .language", "de")
            expect(title).to_have_text("Wallet einrichten")
            password = secrets.token_hex(16)
            page.fill("#create-pass", password)
            page.fill("#create-pass2", password)
            page.click("#form-create button")
            expect(title).to_have_text("Wallet erstellt")
            expect(page.locator("#gate .language")).to_be_disabled()
            page.check("#recovery-ok")
            page.click("#recovery-done")
            expect(page.locator("#recovery-code")).to_be_empty()
            expect(page.locator("a[data-view=send]")).to_have_text("Senden")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.click("#lock")
            expect(title).to_have_text("Wallet entsperren")
            page.select_option("#gate .language", "en")
            expect(title).to_have_text("Unlock wallet")
            assert not errors
            print(json.dumps({"width": 390, "languages": ["en", "de", "en"],
                              "created": True, "recovery_cleared": True, "locked": True}))
        finally:
            server.terminate()
            server.wait(timeout=10)
            browser.close()


if __name__ == "__main__":
    main()
