"""Publish a small allowlist from one testnet node. Never proxy its API."""
import json
import os
from pathlib import Path
import ssl
import time
import urllib.request

CHAIN = "626d4b8364b810add815398e659ab94516892a5ffa6103d5593d10a52538635b"


def summary(s, tx, now):
    reg = s["registry"]
    if s["genesis_fingerprint"] != CHAIN or s["profile"] != "v32-adaptive-q7":
        raise ValueError("unexpected network")
    gov = reg["ocgp"]
    window = tx["recent"][:50]
    counts = dict(sampled=now, step=s["step"], rounds=reg["rounds"],
                  guardians=gov["statuses"]["active"], services=reg["service_pool"]["active"],
                  queue=reg["service_pool"]["queue"], election=gov["election"],
                  nextElection=gov["next_election_round"], observed=len(window),
                  finalized=sum(x["status"]=="finalized" for x in window),
                  pending=len(tx["pending"]), skipped=reg["skipped_slots"])
    if any(type(n) is not int or not 0 <= n < 2**53 for n in counts.values()):
        raise ValueError("invalid counter")
    counts["current"] = bool(s["supply"]["conserved"] is True and not s["halted"]
                             and not s["ocgp_transport_blocker"] and not gov["frozen"]
                             and s["peers_connected"] and 0 <= s["slot_now"] - reg["last_slot"] <= 1)
    return counts


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def main():
    keys = Path(os.environ["CREDENTIALS_DIRECTORY"])
    ctx = ssl.create_default_context(cafile=keys/"ca")
    ctx.load_cert_chain(keys/"cert", keys/"key")
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect,
                                          urllib.request.HTTPSHandler(context=ctx))

    def get(path):
        with client.open(os.environ["ORIGIN"]+"/v1/"+path, timeout=9) as r:
            return json.loads(r.read(2_000_000))

    data = summary(get("status"), get("txs"), int(time.time()))
    path = Path(os.environ["STATE_DIRECTORY"])/"stats.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data)+"\n")
    temp.chmod(0o644)
    temp.replace(path)


if __name__ == "__main__":
    main()
