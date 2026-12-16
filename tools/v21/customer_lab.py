"""One real buyer-funded archive repair. Local pipes, disposable research keys."""
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen

from omunta import keys
from omunta.audit.contract import Buyer, deliver, order
from omunta.core import coins, messages, pq
from omunta.core.codec import decode, encode, require, sha3, MAX_WIRE
from omunta.core.registry import step_value
from omunta.ledger import Ledger


def api(route, body=None, node=4):
    req = Request(f'http://127.0.0.1:{27510+node}/v1/'+route,
                  data=encode(body) if body else None, headers={'Content-Type': 'application/json'})
    with urlopen(req, timeout=8) as response:
        return decode(response.read(MAX_WIRE+1))


def wait(check):
    end = time.monotonic()+120
    while time.monotonic() < end:
        try:
            if result := check():
                return result
        except OSError:
            pass
        time.sleep(.25)
    raise RuntimeError('customer lab timeout')


def seller():
    # The unregistered provider has no role in the testnet and receives no buyer key.
    service, payment = pq.new_seed(), pq.new_seed()
    destination = pq.key_id(pq.public_key(payment))
    print(json.dumps(dict(provider=pq.public_key(service), destination=destination)), flush=True)
    job = order(**decode(sys.stdin.buffer.readline(MAX_WIRE+1).strip()))
    require(job['provider'] == pq.public_key(service) and job['destination'] == destination, 'wrong provider')
    body = api('registry/step/0', node=0)['record']['body']
    require(job['chain'] == api('status', node=0)['genesis_fingerprint'] and
            job['head'] == step_value(body), 'unexpected archive')
    start = job['offset']
    data = encode(body)[start:start+job['length']]
    require(sha3(data) == job['digest'], 'unavailable range')
    print(json.dumps(deliver(job, data, service)), flush=True)


def stop(p):
    if p.poll() is None:
        p.terminate()
    try:
        p.wait(timeout=8)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()


def start_network(directory, cleanup):
    state = json.loads(subprocess.check_output([sys.executable, '-m', 'omunta.cli', 'devnet', 'init',
        '--dir', directory, '--profile', 'v21-custody', '--sizes', '4', '--full-nodes', '1',
        '--round-seconds', '8', '--delay', '5', '--api-base', '27510', '--p2p-base', '27500']))
    for name in state['nodes']:
        proc = subprocess.Popen([sys.executable, '-m', 'omunta.node.daemon', '-c',
                                 str(Path(directory, name, 'node.toml'))])
        cleanup.callback(stop, proc)
    return state


def main():
    with tempfile.TemporaryDirectory() as directory, ExitStack() as cleanup:
        state = start_network(directory, cleanup)
        op = wait(lambda: api('rewards')['local_operator'])
        ledger = Ledger(api('genesis')['genesis'])
        require(ledger.chain == state['fingerprint'], 'wrong network')
        wait(lambda: api('guardian/'+op)['available'] >= 10000)
        payer = pq.new_seed()
        outputs = [dict(owner=pq.key_id(pq.public_key(payer)), amount=10000)]
        payout = keys.read_key(Path(directory, 'full0/keys/payout.key'), 'payout')
        funding = dict(op=op, outputs=outputs, nonce=0,
                       sig=pq.sign(payout, messages.claim(ledger.chain, op, 0, outputs)))
        require(api('submit', dict(t='claim', claim=funding))['accepted'], 'failed claim')
        wait(lambda: api('guardian/'+op)['claim_nonce'] == 1)
        cid = coins.claim_coin_id(op, 0, 0)
        while cid not in ledger.coins:
            record = api('registry/step/'+str(ledger.reg.step))['record']
            ledger._apply_registry(record)
        vendor = subprocess.Popen([sys.executable, __file__, '--seller'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        cleanup.callback(stop, vendor)
        identity = json.loads(vendor.stdout.readline())
        require(pq.key_id(identity['provider']) not in ledger.reg.s['ops'], 'registered provider')
        body = ledger.records[0]['body']
        raw = encode(body)
        job = order(ledger.chain, step_value(body), 0, 4096, sha3(raw[:4096]),
                    **identity, price=42, expires=ledger.reg.step+3)
        # Simulate one missing range in a second archive, retaining a verified digest.
        suffix = raw[4096:]
        del raw
        start = time.monotonic()
        answer, _ = vendor.communicate(encode(job)+b'\n', timeout=20)
        require(vendor.returncode == 0, 'provider failed')
        reply = json.loads(answer)
        recovered = bytes.fromhex(reply['data'])+suffix
        require(step_value(decode(recovered)) == job['head'], 'repair failed')
        journal = Path(directory, 'buyer.db')
        buyer = Buyer(journal)
        tx = buyer.purchase(job, ledger.coins[cid], reply, api('status')['step'], payer)
        buyer.db.close()
        buyer = Buyer(journal)
        require(buyer.purchase(job, ledger.coins[cid], reply, api('status')['step'], payer) == tx, 'retry mismatch')
        buyer.db.close()
        tid = api('submit', dict(t='tx', tx=tx))['txid']
        wait(lambda: api('tx/'+tid)['status'] == 'finalized')
        ledger._apply_coin(dict(coin=cid, tx=tx, qc=api('tx/'+tid)['certificates'][cid]))
        paid = ledger.coins[coins.output_coin_id(tid, 0)]
        require(paid['owner'] == identity['destination'] and paid['amount'] == 42 and
                ledger.supply()['conserved'], 'payment mismatch')
        print(json.dumps(dict(repaired_bytes=job['length'], payment_atoms=paid['amount'], txid=tid,
              verified_commit=True, unregistered_provider=True, journal_retry=True,
              conserved=True, seconds=round(time.monotonic()-start, 3))))


if __name__ == '__main__':
    seller() if sys.argv[1:] == ['--seller'] else main()
