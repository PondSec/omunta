"""Fresh loopback processes, one guardian group at a time. No synthetic votes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen


def run(n, base, timeout, sparse=False):
    with tempfile.TemporaryDirectory(prefix='omunta-scale-') as name:
        cmd = [sys.executable, '-m', 'omunta.cli', 'devnet', 'init', '--dir', name, '--sizes', str(n),
               '--full-nodes', '1', '--profile', 'v21-custody', '--round-seconds', '15',
               '--full-task-limit','1','--delay', '6', '--p2p-base', str(base), '--api-base', str(base+100)]
        state = json.loads(subprocess.check_output(cmd))
        if sparse:
            # Base-four offsets, with an additional diagonal. Only laboratory
            # topology changes. Consensus and transport budgets stay fixed.
            for i in range(n):
                path = Path(name,f'r0-g{i}','node.toml')
                targets = [f'127.0.0.1:{base+(i+j)%n}' for j in (1,4,11,16) if j<n]
                path.write_text(path.read_text().replace('bootstrap = []',
                    'connect_guardians = false\nbootstrap = '+json.dumps(targets)))
        procs = []
        start = time.monotonic()
        result = dict(sparse=sparse,guardians=n, success=False, max_step=0)
        try:
            for node in state['nodes']:
                procs.append(subprocess.Popen([sys.executable, '-m', 'omunta.node.daemon', '-c',
                    str(Path(name, node, 'node.toml'))], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

            def get(i, route="status"):
                with urlopen(f'http://127.0.0.1:{base+100+i}/v1/{route}', timeout=5) as f:
                    return json.load(f)
            def sample(i):
                try:
                    status = get(i)
                    if status['step'] < 2:
                        return status, None
                    return status, get(i, 'registry/step/1')['record']['qc']['value']
                except (OSError, ValueError):
                    return None, None

            result.update(responded=0, certified=0, budget_seconds=timeout)
            with ThreadPoolExecutor(max_workers=n+1) as pool:
                while time.monotonic()-start < timeout:
                    time.sleep(1)
                    try:
                        last = get(n)
                    except OSError:
                        continue
                    result['max_step'] = max(last['step'], result['max_step'])
                    if last['step'] < 2:
                        continue
                    rows = list(pool.map(sample, range(n+1)))
                    statuses = [s for s, _ in rows if s]
                    certified = [v for _, v in rows if v is not None]
                    result['responded'] = max(len(statuses), result['responded'])
                    result['certified'] = max(len(certified), result['certified'])
                    if len(set(certified)) > 1 or any(s['halted'] for s in statuses):
                        result['conflict_or_halt'] = True
                        break
                    if len(certified) == n+1 and time.monotonic()-start <= timeout:
                        result.update(success=True, common_step_one=certified[0], minimum_peers=min(
                            s['peers_connected'] for s in statuses))
                        break
            result['elapsed'] = round(time.monotonic()-start, 3)
            result['early_exits'] = sum(p.poll() is not None for p in procs)
            return result
        finally:
            for p in procs:
                if p.poll() is None:
                    p.terminate()
            for p in procs:
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--sizes', nargs='+', type=int, default=[4,7,10,16,25,32,64])
    parser.add_argument('--timeout', type=int, default=65)
    parser.add_argument('--sparse',action='store_true')
    a = parser.parse_args()
    for i, size in enumerate(a.sizes):
        print(json.dumps(run(size, 21800 + 200*i, a.timeout, a.sparse)), flush=True)
