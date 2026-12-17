"""One real loopback TCP fragment response held open during a SimNet payment."""

import socket, socketserver, threading
from concurrent.futures import ThreadPoolExecutor


def overlap(vault, pin, online, holders, body, pay):
    entered, release = threading.Event(), threading.Event()
    seat = "r2-g0"
    h = holders[seat]
    raw = h.read(body, 2)

    class Server(socketserver.BaseRequestHandler):
        def handle(self):
            entered.set()
            if release.wait(120):
                self.request.sendall(raw)

    with socketserver.TCPServer(("127.0.0.1", 0), Server) as server:
        server.timeout = 120

        def delayed(b, r, target=None):
            assert b == body and r == 2 and target is None
            with socket.create_connection(server.server_address, timeout=125) as sock:
                with sock.makefile("rb") as f:
                    return f.read(len(raw) + 1)

        h.fetch = delayed
        with ThreadPoolExecutor(2) as pool:
            try:
                request = pool.submit(server.handle_request)
                job = pool.submit(vault.tick, pin, online.copy())
                assert entered.wait(120)
                result = pay()
                assert not job.done()
            finally:
                release.set()
                del h.fetch
            report = job.result()
            request.result()
            assert report["method"] == "MDS" and report["available"] == 6
            return report, result
