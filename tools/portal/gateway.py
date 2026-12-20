"""Small testnet proof endpoint. No wallet state or generic RPC forwarding."""
from collections import OrderedDict
from threading import Lock
import json
import os
import re
import ssl
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from omunta.core.coins import check_tx
from omunta.core.codec import MAX_WIRE, Reject, encode
from sample import CHAIN, NoRedirect

ID = r"[0-9a-f]{64}"
NUM = r"(?:0|[1-9][0-9]{0,8})"
READ = re.compile(
    rf"/v1/(?:txs|supply|coin/{ID}|tx/{ID}(?:\?from={NUM})?"
    rf"|address/(?:{ID}|omt[0-9a-f]{{72}})(?:\?after={ID})?"
    rf"|registry/steps(?:\?from={NUM}&limit=(?:1|12))?"
    rf"|registry/records\?from={NUM}&limit=32)"
)
PRIVATE = re.compile(rb'(?:[0-9]{1,3}\.){3}[0-9]{1,3}|::|(?:[a-fA-F0-9]{1,4}:){3}|"(?:ip|host|port|peers|invite|token|secret|password)"\s*:')


def signed(data):
    obj = json.loads(data)
    if type(obj) is not dict or set(obj) != {"t", "tx"} or obj["t"] != "tx":
        raise ValueError()
    return check_tx(obj["tx"], CHAIN), encode(obj)


def public(raw):
    if len(raw) > MAX_WIRE:
        raise ValueError()
    data = encode(json.loads(raw))
    if PRIVATE.search(data) or re.search(rb'"endpoint":(?!null)', data):
        raise ValueError()
    return data


# Cache only interior register pages. The original total is a lower bound
# strictly beyond "next", so clients always request a fresh final page.
pages = OrderedDict()
lock = Lock()


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data=b'{"error":"unavailable"}'):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not READ.fullmatch(self.path):
            return self.reply(404)
        with lock:
            cached = pages.get(self.path)
        if cached is not None:
            return self.reply(200, cached)
        self.fetch()

    def do_POST(self):
        if self.path != "/v1/submit" or self.headers.get("Origin"):
            return self.reply(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= MAX_WIRE or self.headers.get_content_type() != "application/json":
                raise ValueError()
            tid, body = signed(self.rfile.read(n))
        except (ValueError, Reject, TypeError, KeyError, RecursionError, OverflowError):
            return self.reply(400, b'{"error":"invalid signed testnet payment"}')
        self.fetch(tid, body)

    def fetch(self, tid=None, body=None):
        try:
            req = urllib.request.Request(self.server.origin + self.path, data=body,
                                         headers={"Content-Type": "application/json"})
            with self.server.client.open(req, timeout=9) as r:
                raw = r.read(MAX_WIRE + 1)
            if tid:
                if json.loads(raw).get("txid") != tid:
                    raise ValueError()
                raw = encode({"txid": tid})
            data = public(raw)
            if self.path.startswith("/v1/registry/records?"):
                page = json.loads(data)
                if page["total"] > page["next"] and not page["blocked"] and page["records"]:
                    with lock:
                        pages[self.path] = data
                        if len(pages) > 60:
                            pages.popitem(last=False)
            self.reply(200, data)
        except urllib.error.HTTPError as e:
            self.reply(e.code if e.code in (400, 404, 409, 413, 429) else 502)
        except Exception:
            self.reply(502)


if __name__ == "__main__":
    keys = Path(os.environ["CREDENTIALS_DIRECTORY"])
    ctx = ssl.create_default_context(cafile=keys/"ca")
    ctx.load_cert_chain(keys/"cert", keys/"key")
    server = ThreadingHTTPServer(("localhost", 18679), Endpoint)
    server.origin = os.environ["ORIGIN"]
    if not server.origin.startswith("https://"):
        raise ValueError()
    server.client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect,
                                                urllib.request.HTTPSHandler(context=ctx))
    server.serve_forever()
