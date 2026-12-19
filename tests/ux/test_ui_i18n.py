"""UX-001a: the web apps are complete in German and English and share one design system.

Static checks only (no browser): every label in the wallet markup and every label the
wallet script passes through labelFor() has a German entry; the shared design files are
identical in all three apps; the strict CSP holds (no inline styles or scripts)."""
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "src" / "omunta"
APPS = {"wallet": ROOT / "wallet" / "static", "explorer": ROOT / "explorer" / "static", "node": ROOT / "node" / "static"}
SHARED = ("ui.css", "ui.js")
CSP_CLEAN = ("wallet", "explorer", "node")  # apps already moved to the shared design system
# text that is the same in both languages (brand, units, symbols, sample values, language names)
SAME = {"Omunta", "Wallet", "Explorer", "OMT", "O", "/", "…", "–", "Deutsch", "English", "omt…", "0.00", "System",
        "Status", "Version", "Coin"}


class Texts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "option"):
            self.skip += 1
        for k, v in attrs:
            if k in ("aria-label", "placeholder", "title") and v:
                self.found.append(v)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "option"):
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.found.append(data.strip())


def german_keys(js: str) -> set:
    body = js[js.index("const german = {"):js.index("\n};")]
    return set(re.findall(r'"((?:[^"\\]|\\.)*)"\s*:', body))


def wallet_labels() -> set:
    html = (APPS["wallet"] / "index.html").read_text()
    p = Texts()
    p.feed(html)
    labels = set(p.found)
    m = re.search(r"<title>(.*?)</title>", html)
    labels.add(m.group(1))
    js = (APPS["wallet"] / "app.js").read_text()
    labels |= set(re.findall(r'\bL\("((?:[^"\\]|\\.)*)"\)', js))
    # badge tables and kv() rows: ["English label", value]
    labels |= {x for x in re.findall(r'\["([^"]+)",', js) if not x.startswith("#")}
    for table in ("VIEW_TITLE", "G_STATUS"):
        block = re.search(table + r" = \{(.*?)\};", js, re.S).group(1)
        labels |= set(re.findall(r':\s*"([^"]+)"', block))
    return {x for x in labels if x not in SAME and re.search(r"[A-Za-z]", x)}


def test_wallet_has_german_for_every_label():
    keys = german_keys((APPS["wallet"] / "language.js").read_text())
    missing = sorted(wallet_labels() - keys)
    assert not missing, "wallet labels without German text: " + repr(missing)


def test_wallet_dictionary_has_no_dead_entries():
    keys = german_keys((APPS["wallet"] / "language.js").read_text())
    used = wallet_labels() | SAME
    dead = sorted(k for k in keys if k not in used)
    assert not dead, "German entries no label uses: " + repr(dead)


def test_wallet_keeps_the_ids_the_browser_labs_drive():
    html = (APPS["wallet"] / "index.html").read_text()
    for i in ("gate", "form-unlock", "onboard", "app", "unlock-pass", "create-pass", "create-pass2", "recovery-ok",
              "recovery-done", "recovery-code", "gate-title", "addr-full", "qr", "send-qr", "send-to", "send-amount",
              "send-review", "send-summary", "send-confirm", "send-result", "lock"):
        assert f'id="{i}"' in html, i
    for view in ("overview", "send", "receive", "activity", "guardian", "vault", "network", "settings"):
        assert f'data-view="{view}"' in html and f'data-page="{view}"' in html
    form = re.search(r'<form id="form-send".*?</form>', html, re.S).group(0)
    assert form.count('type="submit"') == 1


def test_wallet_accepts_real_addresses():
    """Addresses are omt + 64 hex key id + 8 hex checksum (wallet/address.py)."""
    from omunta.wallet import address
    js = (APPS["wallet"] / "app.js").read_text()
    rx = re.search(r"const ADDRESS = /(.*?)/;", js).group(1)
    assert re.fullmatch(rx, address.PREFIX + "ab" * 32 + "cd" * 4)
    assert not re.fullmatch(rx, "omunta" + "ab" * 36)


def test_no_inline_styles_or_scripts_under_the_csp():
    for app, d in ((a, APPS[a]) for a in CSP_CLEAN):
        for f in d.glob("*.html"):
            text = f.read_text()
            assert " style=" not in text, f
            assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", text), f
            assert not re.search(r"\son[a-z]+=", text), f
        for f in d.glob("*.js"):
            assert 'setAttribute("style"' not in f.read_text() and "style: `" not in f.read_text(), f


def test_shared_design_files_are_identical_in_all_apps():
    for name in SHARED:
        texts = {app: (d / name).read_bytes() for app, d in APPS.items()}
        assert len(set(texts.values())) == 1, name


def test_wallet_explorer_proxy_only_allows_explorer_endpoints():
    """UX-001a: /api/chain/ forwards only the read-only endpoints the public explorer allows."""
    from omunta.wallet import server
    ok = ["/v1/status", "/v1/registry/steps", "/v1/registry/step/12", "/v1/tx/" + "a" * 64, "/v1/address/omt" + "b" * 72]
    bad = ["/v1/submit", "/v1/registry/step/x", "/v1/claim", "/v1/tx/../status"]
    assert all(server.CHAIN_ALLOWED.match(p) for p in ok)
    assert not any(server.CHAIN_ALLOWED.match(p) for p in bad)
