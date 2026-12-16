"""Private loopback process test. Uses disposable keys and local endorsement sockets."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from omunta import keys
from omunta.cli import _admin
from omunta.core import coins, messages, pq
from omunta.core.codec import decode, encode, require
from omunta.ocgp.messages import application_hash


API_BASE = 24180
P2P_BASE = 24160


def fetch(index, route, payload=None):
    request = Request(f"http://127.0.0.1:{API_BASE + index}/v1/{route}",
                      data=encode(payload) if payload else None, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=3) as response:
        return decode(response.read())


def wait(predicate, seconds=100):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            seen = predicate()
            if seen:
                return seen
        except (URLError, OSError):
            pass
        time.sleep(0.2)
    raise RuntimeError("cooperative lab did not reach " + predicate.__name__)


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def service_payment(chain, provider_path):
    provider = 5
    service_seed = keys.read_key(str(provider_path / "keys/service.key"), "service")
    payout_seed = keys.read_key(str(provider_path / "keys/payout.key"), "payout")
    operator = pq.key_id(pq.public_key(service_seed))
    amount = 10000
    account = wait(lambda: row if (row := fetch(provider, "guardian/" + operator))["available"] >= amount else None)
    sender = pq.new_seed()
    owner = pq.key_id(pq.public_key(sender))
    outputs = [{"owner": owner, "amount": amount}]
    nonce = account["claim_nonce"]
    signature = pq.sign(payout_seed, messages.claim(chain, operator, nonce, outputs))
    require(fetch(provider, "submit", {"t": "claim", "claim": {
        "op": operator, "outputs": outputs, "nonce": nonce, "sig": signature}})["accepted"], "claim rejected")
    cid = coins.claim_coin_id(operator, nonce, 0)
    coin = wait(lambda: fetch(provider, "coin/" + cid)["coin"], 30)
    destination = pq.key_id(pq.public_key(pq.new_seed()))
    unsigned = coins.make_tx(chain, [coin], [{"owner": destination, "amount": amount - 1, "memo": None}], 1, "35"*16)
    tx = coins.sign_tx(unsigned, {owner: sender})
    txid = fetch(provider, "submit", dict(t="tx", tx=tx))["txid"]
    wait(lambda: fetch(4, "tx/" + txid)["status"] == "finalized", 30)
    return dict(claim_atoms=amount, paid_atoms=amount-1, txid=txid)


def check_browser(successor, chromium):
    from playwright.sync_api import expect, sync_playwright
    url = f"http://127.0.0.1:{API_BASE + 10}/"
    token = (successor / "operator.token").read_text().strip()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.add_init_script(script="sessionStorage.setItem('operator', " + json.dumps(token) + ")")
        page.goto(url)
        expect(page.locator("#metrics")).to_contain_text("Wahlperiode")
        expect(page.locator("#metrics")).to_contain_text("Amtsbeginn")
        page.select_option("#lang", "en")
        expect(page.locator("#metrics")).to_contain_text("Election epoch")
        expect(page.locator("#metrics")).to_contain_text("Term start")
        browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", help="also check the operator view using this Chromium executable")
    parser.add_argument("--with-service", action="store_true", help="add a separate paid Full Node and verify claim and payment")
    args = parser.parse_args()
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as work, ExitStack() as cleanup:
        root = Path(work)
        roster = root / "roster.json"
        provider_path = root / "full1"
        rewards = []
        if args.with_service:
            rewards.append({kind + "_key": keys.write_key(str(provider_path / "keys" / (kind + ".key")),
                                                          kind, pq.new_seed())
                            for kind in ("service", "payout")})
        roster.write_text(json.dumps(rewards))
        cli = [sys.executable, "-m", "omunta.cli"]
        init = subprocess.check_output(cli + ["devnet", "init", "--dir", work, "--sizes", "4", "--full-nodes", str(1 + int(args.with_service)),
            "--round-seconds", "3", "--delay", "8", "--p2p-base", str(P2P_BASE), "--api-base", str(API_BASE),
            "--profile", "v23-cooperative", "--qualification-min-rounds", "0", "--qualification-min-tasks", "0",
            "--full-reward-roster", str(roster)])
        manifest = json.loads(init)
        chain = manifest["fingerprint"]
        node_names = manifest["nodes"]
        successor = root / node_names[4]
        if args.chromium:
            config = successor / "node.toml"
            config.write_text(config.read_text().replace("[node]", f"[node]\noperator_port = {API_BASE + 10}"))
        for kind in ("guardian", "payout", "p2p"):
            keys.ensure_key(str(successor / "keys" / (kind + ".key")), kind)

        def launch(i):
            process = subprocess.Popen([sys.executable, "-m", "omunta.node.daemon",
                                        "-c", str(root / node_names[i] / "node.toml")], stdout=sys.stderr)
            cleanup.callback(stop, process)
            return process

        n = len(node_names)
        nodes = [launch(i) for i in range(n)]

        def common_first_head():
            rows = [fetch(i, "ocgp") for i in range(n)]
            return rows[4] if rows[4]["step"] >= 1 and len({r["head"] for r in rows}) == 1 else None

        anchor = wait(common_first_head, 30)
        require(anchor["chain"] == chain, "wrong network")
        subprocess_args = ["ocgp", "sign-application", "--keys", str(successor / "keys"), "--chain", chain,
                           "--confirm-chain", chain, "--head", anchor["head"], "--epoch", str(anchor["summary"]["election"]),
                           "--expires", str(anchor["rounds"] + 10), "--region", "r0", "--label", "laboratory"]
        signed = decode(subprocess.check_output(cli + subprocess_args))
        application = signed["change"]["application"]
        target = application_hash(chain, application)
        credential = pq.key_id(application["keys"]["guardian"])
        require(fetch(4, "submit", signed)["accepted"], "submission")
        wait(lambda: all(any(a["id"] == target for a in fetch(i, "ocgp")["applications"]) for i in range(n)), 20)
        for i in range(3):
            result = _admin(str(root / node_names[i]), "ocgp_endorse", chain=chain, target=target,
                            credential=credential, decision="accept", reason="ok")
            require(result.get("status") == "locally-endorsed", "endorsement: " + result.get("error", "unexpected result"))

        def successor_active():
            return fetch(4, "status")["role"] == "guardian" and all(fetch(i, "status")["version"] == 1 for i in range(n))

        wait(successor_active)
        slot = fetch(4, "status")["seat"]
        stop(nodes[4])
        launch(4)
        wait(successor_active, 20)

        def certified_prefix():
            rows = [fetch(i, "status") for i in range(n)]
            return rows if min(r["registry"]["rounds"] for r in rows) >= 21 and len({r["head"] for r in rows}) == 1 else None

        rows = wait(certified_prefix, 20)
        require(all(r["supply"]["conserved"] and not r["halted"] for r in rows), "balance or conflict")
        paid = service_payment(chain, provider_path) if args.with_service else None
        if paid:
            rows = wait(certified_prefix, 20)
            require(all(r["supply"]["conserved"] for r in rows), "balance after payment")
        if args.chromium:
            check_browser(successor, args.chromium)
        print(json.dumps({"processes": n, "operator_browser": bool(args.chromium), "service_payment": paid, "head": rows[0]["head"], "steps": rows[0]["step"],
                          "successor_seat": slot, "version": 1, "conserved": True,
                          "restart": True, "seconds": round(time.monotonic() - start, 3)}))


if __name__ == "__main__":
    main()
