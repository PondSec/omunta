"""Browser check of the operator GUI for the v0.24 open-participation flow.

Real processes on loopback (4 guardians + genesis Full Node, profile
v24-open) plus a newcomer node that only has fresh service/payout keys and
no capital. Everything after starting the processes is done in Chromium:

1. newcomer registers for the service pool (GUI form, German),
2. waits until the pool shows it as active and its delivered tasks grow,
3. switches the page to English and checks the same view,
4. a guardian GUI shows handover/term/application sections.

    python tools/v24/gui_check.py --output research/v24/gui-check.json [--chromium PATH]
"""
import argparse
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "v22"))
from join_lab import Lab  # noqa: E402

from omunta import keys  # noqa: E402
from omunta.core import pq  # noqa: E402


def set_operator_port(lab, node, port):
    path = os.path.join(lab.root, node, "node.toml")
    text = open(path).read()
    if "operator_port" in text:
        text = "\n".join(ln for ln in text.splitlines() if not ln.startswith("operator_port")) + "\n"
    open(path, "w").write(text.replace("[node]\n", f"[node]\noperator_port = {port}\n", 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    ap.add_argument("--base", type=int, default=33000)
    ap.add_argument("--chromium", default=None)
    ap.add_argument("--screenshots", default=None)
    a = ap.parse_args()
    from playwright.sync_api import expect, sync_playwright
    root = tempfile.mkdtemp(prefix="omunta-v24-gui-")
    lab = Lab(root, a.base, 4, 6, "v24-open")
    res = {"kind": "browser (Chromium, real daemons on loopback)", "steps": {}}
    t0 = time.monotonic()
    try:
        g0 = lab.guardians()[0]
        newbie = lab.add_node("newbie", 7, f"invites = [{json.dumps(lab.invite([g0]))}]")
        d = os.path.join(root, newbie, "keys")
        for kind in ("service", "payout"):
            keys.write_key(os.path.join(d, kind + ".key"), kind, pq.new_seed())
        op = pq.key_id(keys.public_of(os.path.join(d, "service.key"), "service"))
        ports = {newbie: a.base + 900, g0: a.base + 901}
        for n, port in ports.items():
            set_operator_port(lab, n, port)
        for n in lab.nodes + [newbie]:
            lab.start(n)
        lab.wait(lambda: lab.api(newbie, "status")["step"] >= 2, 180)
        if a.screenshots:
            os.makedirs(a.screenshots, exist_ok=True)
        with sync_playwright() as pw:
            kw = {"executable_path": a.chromium} if a.chromium else {}
            browser = pw.chromium.launch(**kw)

            def page_for(node):
                token = open(os.path.join(root, node, "operator.token")).read().strip()
                page = browser.new_page(viewport={"width": 1100, "height": 1600})
                page.add_init_script(script="sessionStorage.setItem('operator', " + json.dumps(token) + ")")
                page.on("dialog", lambda dlg: dlg.accept())
                page.goto(f"http://127.0.0.1:{ports[node]}/")
                return page

            p = page_for(newbie)
            expect(p.locator("#openTitle")).to_contain_text("Offene Teilnahme")
            p.get_by_role("button", name="Für Service-Pool anmelden").click()
            expect(p.locator("#notice")).to_contain_text("Angenommen", timeout=15000)
            res["steps"]["register_clicked"] = True
            lab.wait(lambda: lab.api(newbie, "service/" + op)["status"] == "full-reward", 120)
            lab.wait(lambda: lab.api(newbie, "service/" + op)["delivered"] >= 2, 180)
            p.reload()
            expect(p.locator("#openMetrics")).to_contain_text("Aktiv im Pool", timeout=20000)
            expect(p.locator("#openMetrics")).to_contain_text("Service-Rechte geben nie eine Guardian-Stimme")
            if a.screenshots:
                p.screenshot(path=os.path.join(a.screenshots, "gui-newbie-de.png"), full_page=True)
            p.select_option("#lang", "en")
            expect(p.locator("#openMetrics")).to_contain_text("Active in pool")
            expect(p.locator("#openMetrics")).to_contain_text("Locked reserve (46 %)")
            if a.screenshots:
                p.screenshot(path=os.path.join(a.screenshots, "gui-newbie-en.png"), full_page=True)
            res["steps"]["newbie_view"] = lab.api(newbie, "service/" + op)
            g = page_for(g0)
            expect(g.locator("#openMetrics")).to_contain_text("Mandat")
            expect(g.locator("#openMetrics")).to_contain_text("Übergabe")
            expect(g.locator("#appsTitle")).to_contain_text("Guardian-Bewerbungen")
            g.select_option("#lang", "en")
            expect(g.locator("#openMetrics")).to_contain_text("Handover")
            if a.screenshots:
                g.screenshot(path=os.path.join(a.screenshots, "gui-guardian-en.png"), full_page=True)
            res["steps"]["guardian_view"] = True
            browser.close()
        res["pass"] = True
    finally:
        res["seconds"] = round(time.monotonic() - t0, 1)
        for n in list(lab.procs):
            lab.stop(n)
        with open(a.output, "w") as f:
            json.dump(res, f, indent=1)
    print(json.dumps({"pass": res.get("pass", False), "seconds": res["seconds"]}))


if __name__ == "__main__":
    main()
