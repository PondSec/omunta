#!/usr/bin/env python3
"""Certify and claim an isolated weighted delivery with actual node processes."""
import argparse
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from omunta import keys
from omunta.core import pq, rewards
from omunta.core.codec import H


def base_port():
    for _ in range(100):
        sockets = [socket.socket() for _ in range(5)]
        try:
            sockets[0].bind(('127.0.0.1', 0))
            port = sockets[0].getsockname()[1]
            for i, sock in enumerate(sockets[1:], 1):
                sock.bind(('127.0.0.1', port + i))
            return port
        except (OverflowError, OSError):
            continue
        finally:
            for sock in sockets:
                sock.close()
    raise RuntimeError('five adjacent loopback ports unavailable')


def request(base, path, body=None):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body else None,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=5) as response:
        return json.load(response)


def wait(operation, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            result = operation()
            if result:
                return result
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(0.1)
    raise RuntimeError('weighted network test timed out')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='omunta-weighted-') as name:
        root = Path(name)
        funding = pq.new_seed()
        payout = pq.new_seed()
        roster = root / 'roster.json'
        roster.write_text(json.dumps([{'service_key': pq.public_key(funding), 'payout_key': pq.public_key(payout)}]))
        operator = pq.key_id(pq.public_key(funding))
        p2p, api = base_port(), base_port()
        while abs(p2p - api) < 5:
            api = base_port()
        nodes = root / 'nodes'
        cmd = [sys.executable, '-m', 'omunta.cli']
        state = json.loads(subprocess.check_output(cmd + ['devnet', 'init', '--dir', str(nodes), '--sizes', '4',
                           '--full-nodes', '1', '--profile', 'v20-weighted-experiment', '--round-seconds', '6',
                           '--full-reward-roster', str(roster), '--p2p-base', str(p2p), '--api-base', str(api)],
                                                   text=True))
        processes = []
        try:
            for node in state['nodes']:
                proc = subprocess.Popen([sys.executable, '-m', 'omunta.node.daemon', '-c', str(nodes / node / 'node.toml')],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                processes.append(proc)
            guardian = f'http://127.0.0.1:{api}'
            full = f'http://127.0.0.1:{api + 4}'
            assignment = wait(lambda: (a if operator in (a := request(guardian, '/v1/rewards')['assignment'])['operators'] else None))
            base = rewards.delivery_message(assignment['chain'], assignment['parent'], assignment['step'],
                                            assignment['slot'], operator, assignment['content'], assignment['config'])
            acknowledgment = [rewards.DOMAIN, 'received', H(base)]
            signatures = []
            for node in sorted(state['nodes'])[-4:-1]:
                assert node.startswith('r0-g')
                seed = keys.read_key(str(nodes / node / 'keys' / 'guardian.key'), 'guardian')
                signatures.append([node, pq.sign(seed, acknowledgment)])
            receipt = {'op': operator, 'content': assignment['content'], 'signature': pq.sign(funding, base),
                       'acknowledgments': signatures}
            submitted = request(guardian, '/v1/submit', {'t': 'full_delivery',
                                'delivery': {'slot': assignment['slot'], 'receipt': receipt}})
            assert submitted['status'] == 'awaiting-certification'
            account = wait(lambda: (a if (a := request(full, '/v1/guardian/' + operator))['minted'] else None))
            assert account['available'] + account['locked'] == account['minted']
            assert account['locked'] == account['minted'] * 46 // 100
            receiver = pq.key_id(pq.public_key(pq.new_seed()))
            outputs = [{'owner': receiver, 'amount': account['available']}]
            from omunta.core import messages as M
            nonce = account['claim_nonce']
            signed = pq.sign(payout, M.claim(state['fingerprint'], operator, nonce, outputs))
            assert request(full, '/v1/submit', {'t': 'claim', 'claim': {'op': operator, 'nonce': nonce,
                           'outputs': outputs, 'sig': signed}})['accepted']
            credited = wait(lambda: (a if (a := request(full, '/v1/address/' + receiver))['unspent'] else None))
            assert credited['unspent'] == account['available']
            assert request(full, '/v1/supply')['conserved']
            report = {'profile': 'v20-weighted-experiment', 'guardians': 4, 'full_nodes': 1,
                      'guardian_weight': 20, 'guardian_floor_percent': 40,
                      'slot': assignment['slot'], 'full_earned_atoms': account['minted'],
                      'full_locked_atoms': account['locked'], 'claimed_atoms': credited['unspent'],
                      'elapsed_seconds': round(time.monotonic() - started, 3), 'conserved': True,
                      'attestations': 'explicit isolated fixture by three local Guardian test keys'}
            args.output.write_text(json.dumps(report, indent=2) + '\n')
            print(json.dumps(report))
        finally:
            for proc in processes:
                if proc.poll() is None:
                    proc.terminate()
            for proc in processes:
                try:
                    proc.wait(5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


if __name__ == '__main__':
    main()
