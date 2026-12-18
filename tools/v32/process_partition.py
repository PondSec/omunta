"""Q7-003b: split live guardian processes across two loopback partitions."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
import time
from contextlib import AsyncExitStack
from pathlib import Path

from process_aq7 import Net, agree, wait_for_resume

LISTEN_OFFSET = 200


class Links:
    """Forward TLS bytes unchanged and cut only streams crossing the split."""

    def __init__(self, net):
        self.net = net
        self.left = {net.ips[n] for n in net.nodes[:14]}
        self.addresses = set(net.ips.values())
        self.active = set()
        self.split = False
        self.rejected = 0

    async def serve(self, stack):
        for node in self.net.nodes:
            host = self.net.ips[node]
            port = self.net.ports[node][0]
            server = await asyncio.start_server(
                lambda reader, writer, h=host, p=port: self.forward(reader, writer, h, p), host, port,
            )
            await stack.enter_async_context(server)

    async def forward(self, incoming, client, host, port):
        source = client.get_extra_info("peername")[0]
        crossing = (source in self.left) != (host in self.left)
        remote = None
        link = (crossing, client)
        try:
            if source not in self.addresses:
                return
            if self.split and crossing:
                self.rejected += 1
                return
            self.active.add(link)
            outgoing, remote = await asyncio.open_connection(host, port + LISTEN_OFFSET, local_addr=(source, 0))
            if self.split and crossing:
                return
            tasks = [asyncio.create_task(self.copy(incoming, remote)), asyncio.create_task(self.copy(outgoing, client))]
            try:
                await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        except OSError:
            pass
        finally:
            self.active.discard(link)
            client.close()
            if remote is not None:
                remote.close()

    @staticmethod
    async def copy(reader, writer):
        while data := await reader.read(64 * 1024):
            writer.write(data)
            await writer.drain()

    def cut(self):
        self.split = True
        clients = [client for crossing, client in self.active if crossing]
        for client in clients:
            client.transport.abort()
        return len(clients)


async def sample_common(net):
    snapshot = await asyncio.to_thread(net.steps)
    if not snapshot or any(item is None for item in snapshot.values()):
        raise RuntimeError("missing control API sample")
    if len(set(snapshot.values())) != 1:
        raise RuntimeError(f"different heads or steps: {snapshot}")
    return next(iter(snapshot.values()))


async def run(net, round_seconds, resume_deadline):
    links = Links(net)
    async with AsyncExitStack() as stack:
        await links.serve(stack)
        try:
            for node in net.nodes:
                net.start(node)
            if await asyncio.to_thread(wait_for_resume, net, 2, time.monotonic() + 600) is None:
                raise RuntimeError("network did not certify three steps before the split")
            cut = links.cut()
            if not cut:
                raise RuntimeError("no cross-partition stream was cut")
            print(f"split established: closed {cut} cross-partition streams", file=sys.stderr, flush=True)
            await asyncio.sleep(2 * round_seconds)
            before = await sample_common(net)
            await asyncio.sleep(2 * round_seconds)
            after = await sample_common(net)
            outstanding = sum(crossing for crossing, _ in links.active)
            halt = before == after and outstanding == 0 and await asyncio.to_thread(agree, net, before[0])
            links.split = False
            print(f"split lifted: observed steps {before[0]}, {after[0]}; common history: {halt}",
                  file=sys.stderr, flush=True)
            joined_at = time.monotonic()
            resumed = await asyncio.to_thread(wait_for_resume, net, before[0], joined_at + resume_deadline)
            steps = await asyncio.to_thread(net.steps)
            checked = min(item[0] for item in steps.values()) if all(item is not None for item in steps.values()) else 0
            return {"guardians_per_partition": [14, 14], "round_seconds": round_seconds,
                    "cross_partition_streams_closed": cut, "blocked_connection_attempts": links.rejected,
                    "halted_steps": [before[0], after[0]], "halted_with_common_history": halt,
                    "seconds_to_resume": None if resumed is None else round(resumed - joined_at, 2),
                    "resume_deadline_seconds": resume_deadline, "checked_steps": checked,
                    "agreed_after_merge": await asyncio.to_thread(agree, net, checked)}
        finally:
            await asyncio.to_thread(net.stop, *list(net.procs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("v28-q7", "v32-adaptive-q7"), default="v32-adaptive-q7")
    parser.add_argument("--base", type=int, default=34000)
    parser.add_argument("--round-seconds", type=int, default=15)
    parser.add_argument("--resume-deadline", type=int, default=360)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="q7partition-") as temp:
        net = Net(temp, args.profile, args.base, args.round_seconds, p2p_listen_offset=LISTEN_OFFSET)
        results = asyncio.run(run(net, args.round_seconds, args.resume_deadline))
    results["profile"] = args.profile
    output = json.dumps(results, indent=2) + "\n"
    if args.out:
        args.out.write_text(output)
    print(output, end="")
    return 0 if all((results["halted_with_common_history"], results["agreed_after_merge"],
                    results["seconds_to_resume"] is not None)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
