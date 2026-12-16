#!/usr/bin/env python3
"""Read resource counters from inside selected running lab containers."""
import argparse
import json
from pathlib import Path
import subprocess
import time

PROBE = """
import json, os, pathlib
pid = next(p for p in pathlib.Path('/proc').iterdir() if p.name.isdigit()
           and (p / 'comm').read_text().strip() in ('omuntad', 'omunta-wallet', 'omunta-explorer'))
status = dict(line.split(':', 1) for line in (pid / 'status').read_text().splitlines())
stat = (pid / 'stat').read_text().rsplit(')', 1)[1].split()
net = {line.split(':', 1)[0].strip(): line.split(':', 1)[1].split() for line in
       pathlib.Path('/proc/net/dev').read_text().splitlines()[2:]}
files = pathlib.Path('/var/lib/omunta').rglob('*')
print(json.dumps({'peak_rss_kib': int(status['VmHWM'].split()[0]), 'rss_kib': int(status['VmRSS'].split()[0]),
                  'cpu_seconds': (int(stat[11]) + int(stat[12])) / os.sysconf('SC_CLK_TCK'),
                  'volume_file_bytes': sum(p.stat().st_size for p in files if p.is_file()),
                  'rx_bytes': sum(int(v[0]) for k, v in net.items() if k != 'lo'),
                  'tx_bytes': sum(int(v[8]) for k, v in net.items() if k != 'lo')}))
"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compose', default='docker/compose.v20-lab.yml')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('services', nargs='*', default=['r0-g0', 'full0', 'full27', 'wallet', 'wallet-b', 'explorer'])
    a = p.parse_args()
    result = {'sampled_unix': int(time.time()), 'services': {}}
    for service in a.services:
        raw = subprocess.check_output(['docker', 'compose', '-f', a.compose, 'exec', '-T', service,
                                       'python', '-c', PROBE], text=True, timeout=15)
        result['services'][service] = json.loads(raw)
    a.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
