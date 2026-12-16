#!/usr/bin/env python3
"""Sample the running local Compose lab without modifying its volumes."""
import argparse
import datetime
import json
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.request


def get(url):
    with urllib.request.urlopen(url, timeout=8) as response:
        return json.load(response)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--api', default='http://127.0.0.1:8645')
    p.add_argument('--project', default='omunta-v20-lab')
    p.add_argument('--minutes', type=int, default=7 * 24 * 60)
    p.add_argument('--interval', type=int, default=60)
    p.add_argument('--samples', type=int, help='optional shorter sample limit')
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    stop = time.monotonic() + 60 * a.minutes
    commands = ['docker', 'ps', '-q', '--filter', f'label=com.docker.compose.project={a.project}']
    with a.output.open('a', buffering=1) as log:
        count = 0
        while time.monotonic() < stop and (a.samples is None or count < a.samples):
            record = {'utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
            try:
                status = get(a.api + '/v1/status')
                record.update({k: status[k] for k in ('step', 'head', 'profile', 'halted', 'coin_sync', 'peers_connected')})
                record['conserved_locally'] = status['supply']['conserved']
                ids = subprocess.check_output(commands, text=True, timeout=10).split()
                if ids:
                    stats = subprocess.check_output(['docker', 'stats', '--no-stream', '--format', '{{json .}}', *ids],
                                                    text=True, timeout=20)
                    record['containers'] = [json.loads(row) for row in stats.splitlines()]
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                record['error'] = str(error)
            log.write(json.dumps(record) + '\n')
            count += 1
            if a.samples is None or count < a.samples:
                time.sleep(min(a.interval, max(0, stop - time.monotonic())))
    print(f'{count} samples written')


if __name__ == '__main__':
    main()
