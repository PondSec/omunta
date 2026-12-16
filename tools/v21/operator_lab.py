"""Loopback administration, signed destination and real manual claim, disposable keys."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from urllib.error import HTTPError

from playwright.sync_api import sync_playwright, expect
from omunta import keys
from omunta.core import pq
from omunta.node.payout import sign_policy
from omunta.wallet.address import encode


def wait(fn):
    stop = time.monotonic()+120
    while time.monotonic() < stop:
        try:
            if value := fn():
                return value
        except OSError:
            pass
        time.sleep(0.5)
    raise RuntimeError('operator lab timeout')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--model', default='weighted', choices=['weighted','weighted-cursor','fixed-70-30'])
    args = parser.parse_args()
    offline = args.offline
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)
        state = json.loads(subprocess.check_output([sys.executable,'-m','omunta.cli','devnet','init','--dir',d,
                  '--profile','v21-custody','--reward-model',args.model,'--sizes','4','--full-nodes','1','--delay','5','--round-seconds','6',
                  '--p2p-base','25400','--api-base','25410']))
        config = path/'full0/node.toml'
        config.write_text(config.read_text().replace('[node]','[node]\noperator_port = 25420'))
        if offline:
            (path/'cold').mkdir(mode=0o700)
            (path/'full0/keys/payout.key').rename(path/'cold/payout.key')
        procs = []
        def get(route):
            with urlopen('http://127.0.0.1:25414/v1/'+route,timeout=4) as response:
                return json.load(response)
        try:
            for name in state['nodes']:
                procs.append(subprocess.Popen([sys.executable,'-m','omunta.node.daemon','-c',str(path/name/'node.toml')]))
            op = wait(lambda:get('rewards')['local_operator'])
            token = (path/'full0/operator.token').read_text().strip()
            url = 'http://127.0.0.1:25420/'
            try:
                urlopen(url+'api/state')
                raise AssertionError('missing authentication')
            except HTTPError as e:
                assert e.code == 401
            dest = encode(pq.key_id(pq.public_key(pq.new_seed())))
            if offline:
                wait(lambda:get('guardian/'+op)['available'] >= 1000000)
                signed = json.loads(subprocess.check_output([sys.executable,'-m','omunta.cli','payout','sign-claim',
                    '--keys',str(path/'cold'),'--chain',state['fingerprint'],'--confirm-chain',state['fingerprint'],
                    '--operator',op,'--to',dest,'--amount','0.01','--nonce','0']))
            else:
                seed = keys.read_key(path/'full0/keys/payout.key','payout')
                signed = sign_policy(state['fingerprint'],op,dest,1,seed)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path='/usr/bin/chromium')
                page = browser.new_page(viewport=dict(width=390,height=844))
                page.on('dialog',lambda dialog:dialog.accept())
                page.goto(url+'#token='+token)
                expect(page.locator('h1')).to_have_text('Knotenverwaltung')
                page.select_option('#lang','en')
                expect(page.locator('h1')).to_have_text('Node management')
                expect(page.locator('#metrics')).to_contain_text(args.model)
                expect(page.locator('#metrics')).to_contain_text('Process · CPU seconds')
                expect(page.locator('#metrics')).to_contain_text('Databases · MiB')
                page.fill('[name=payout_address]',dest)
                page.check('[name=opt_in]')
                page.click('#settings button')
                expect(page.locator('#notice')).to_contain_text('Accepted')
                page.reload()
                expect(page.locator('[name=opt_in]')).to_be_checked()
                expect(page.locator('[name=payout_address]')).to_have_value(dest)
                page.set_input_files('#policy',dict(name='policy.json',mimeType='application/json',
                                                      buffer=json.dumps(signed).encode()))
                expect(page.locator('#notice')).to_contain_text('Angenommen')
                if offline:
                    expect(page.locator('#claim')).to_be_hidden()
                    earned = 1000000
                else:
                    earned = wait(lambda:get('guardian/'+op)['available'])
                    page.click('#claim')
                paid = wait(lambda:get('address/'+dest)['unspent'])
                assert (paid == earned if offline else paid >= earned)
                expect(page.locator('#history')).to_contain_text('bestätigt',timeout=40000)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                print(json.dumps(dict(profile='v21-custody', mobile_width=390, languages=['de','en'],
                     model=args.model, offline=offline, unauthenticated=401, certified_payout_atoms=paid, conserved=get('supply')['conserved'])))
                browser.close()
        finally:
            for p in procs:
                if p.poll() is None:
                    p.terminate()
            for p in procs:
                try:
                    p.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()


if __name__ == '__main__':
    main()
