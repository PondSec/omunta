"""SYBIL-001. TCP application pacing in a disposable internal Docker network."""
import hashlib
import json
import os
import socket
import socketserver
import struct
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

IMAGE = "python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7"
LEAD, WINDOW = 4, 20
# kbit/s delivered to each of three receivers. Four fixed shares below 10 Mbit/s total.
CASES = {"balanced": (2800,) * 3, "unequal": (1650, 1650, 0),
         "stall": (2800,) * 3, "disconnect": (2800,) * 3,
         **{f"split{i}": (833,) * 3 for i in range(4)}}


def payload(nonce, name):
    return hashlib.shake_256(b"OMUNTA/v0.32-pocc/probe-stream" + nonce + name.encode()).digest(10_000_000)


class Receiver(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(40)
        start, name = json.loads(self.rfile.readline(256))
        nonce = os.urandom(32)
        self.wfile.write(nonce)
        expected = payload(nonce, name)
        offset = counted = 0
        while data := self.rfile.read1(65536):
            elapsed = time.monotonic() - start
            if data != expected[offset:offset + len(data)]:
                raise ValueError("invalid payload")
            offset += len(data)
            if LEAD <= elapsed < LEAD + WINDOW:
                counted += len(data)
        self.wfile.write(struct.pack("!QQ", offset, counted))


def link(args):
    start, host, name, j, rate = args
    with socket.create_connection((host, 9646), timeout=40) as sock:
        sock.sendall((json.dumps([start, name]) + "\n").encode())
        with sock.makefile("rb") as f:
            data = payload(f.read(32), name)
            if time.monotonic() >= start:
                raise RuntimeError("missed common start")
            sent = 0
            for tick in range((LEAD + WINDOW) * 50):
                if name == "disconnect" and j == 2 and tick >= 400:
                    break
                if name == "stall" and 400 <= tick < 700:
                    continue
                # Fixed path offset per receiver and deterministic 0..8 ms jitter.
                deadline = start + tick / 50 + (0.01, 0.06, 0.15)[j] + (tick % 5) * 0.002
                time.sleep(max(0, deadline - time.monotonic()))
                size = rate * 1000 // 400
                sock.sendall(data[sent:sent + size])
                sent += size
            sock.shutdown(socket.SHUT_WR)
            received, counted = struct.unpack("!QQ", f.read(16))
            if received != sent:
                raise RuntimeError("incomplete stream")
            return counted * 8 // WINDOW


def measure(hosts):
    start = time.monotonic() + 3
    work = [(start, hosts[j], name, j, rate) for name, rates in CASES.items()
            for j, rate in enumerate(rates)]
    with ThreadPoolExecutor(len(work)) as pool:
        rates = list(pool.map(link, work))
    print(json.dumps({name: rates[i*3:i*3+3] for i, name in enumerate(CASES)}))


def run():
    net = "omunta-" + uuid.uuid4().hex[:12]
    hosts = [f"{net}-{j}" for j in range(3)]
    base = ["docker", "run", "--rm", "--network", net, "--cap-drop=ALL", "--read-only",
            "--user", "10001:10001", "-v", f"{Path(__file__).resolve()}:/probe.py:ro"]
    command = [IMAGE, "python", "/probe.py"]
    sender = net + "-sender"
    started = []
    subprocess.run(["docker", "network", "create", "--internal", net], check=True, stdout=subprocess.DEVNULL)
    try:
        for host in hosts:
            subprocess.run(base + ["-d", "--name", host] + command + ["receive"],
                           check=True, stdout=subprocess.DEVNULL)
            started.append(host)
        return json.loads(subprocess.check_output(base + ["--name", sender] + command + ["send", *hosts], timeout=90))
    finally:
        # The Docker client may time out while the sender is still alive.
        subprocess.run(["docker", "rm", "-f", sender], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for host in started:
            subprocess.run(["docker", "rm", "-f", host], stdout=subprocess.DEVNULL)
        subprocess.run(["docker", "network", "rm", net], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    if sys.argv[1:] == ["receive"]:
        socketserver.ThreadingTCPServer.request_queue_size = 32
        with socketserver.ThreadingTCPServer(("0.0.0.0", 9646), Receiver) as server:
            server.serve_forever()
    elif sys.argv[1:2] == ["send"]:
        measure(sys.argv[2:])
    else:
        print(json.dumps(run(), indent=2))
