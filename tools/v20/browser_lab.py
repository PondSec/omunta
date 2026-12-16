#!/usr/bin/env python3
"""Exercise the two local Compose wallets through Chromium using test funds."""
import argparse
import json
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def fetch(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.load(response)


def wait_for(operation, timeout=120):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            if value := operation():
                return value
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(1)
    raise RuntimeError('condition did not become true before the lab timeout')


def wallet(page, endpoint, password, token):
    page.goto(endpoint, wait_until='domcontentloaded')
    page.evaluate("token => sessionStorage.setItem('omunta-token', token)", token)
    page.reload(wait_until='domcontentloaded')
    page.locator('#form-unlock:not([hidden]), #onboard:not([hidden]), #app:not([hidden])').first.wait_for()
    if page.locator('#form-unlock').is_visible():
        page.fill('#unlock-pass', password)
        page.locator('#form-unlock button').click()
    elif not page.locator('#app').is_visible():
        page.fill('#create-pass', password)
        page.fill('#create-pass2', password)
        page.locator('#form-create button[type="submit"]').click()
        page.check('#recovery-ok')
        page.click('#recovery-done')
    page.locator('#app').wait_for()
    page.locator('a[data-view="receive"]').click()
    expect(page.locator('#addr-full')).to_have_text(re.compile(r'^omunta[0-9a-f]{72}$'), timeout=30_000)
    assert page.locator('#qr').evaluate("el => el.getContext('2d').getImageData(0,0,232,232).data.some(x => x > 0)")
    return page.locator('#addr-full').text_content()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--compose', default='docker/compose.v20-lab.yml')
    p.add_argument('--api', default='http://127.0.0.1:8645')
    p.add_argument('--wallet-a', default='http://127.0.0.1:8650')
    p.add_argument('--wallet-b', default='http://127.0.0.1:8651')
    p.add_argument('--explorer', default='http://127.0.0.1:8660')
    p.add_argument('--chromium', default='/usr/bin/chromium')
    args = p.parse_args()
    compose = ['docker', 'compose', '-f', args.compose]
    boot = time.monotonic()
    status = wait_for(lambda: (s if (s := fetch(args.api + '/v1/status'))['step'] >= 3 else None))
    assert status['profile'] in ('v20-experiment', 'v21-custody') and status['round_seconds'] == 15
    with sync_playwright() as browser_tools:
        browser = browser_tools.chromium.launch(executable_path=args.chromium)
        first = browser.new_page()
        second = browser.new_page()
        def ui_token(service):
            return subprocess.check_output(compose + ['exec', '-T', service, 'cat',
                                           '/var/lib/omunta/wallet-ui.token'], text=True).strip()

        first_address = wallet(first, args.wallet_a, 'omunta isolated lab test wallet A', ui_token('wallet'))
        second_address = wallet(second, args.wallet_b, 'omunta isolated lab test wallet B', ui_token('wallet-b'))
        assert first_address != second_address
        row = lambda owner: fetch(args.api + '/v1/address/' + owner)
        start_b = row(second_address)['unspent']
        full_claim = None
        if status['profile'] == 'v21-custody':
            op = fetch(args.api + '/v1/rewards')['local_operator']
            account = lambda: fetch(args.api + '/v1/guardian/' + op)
            before_credit = wait_for(lambda: (v if (v := account())['available'] > 0 else None), 200)
            result = subprocess.check_output(compose + ['exec', '-T', 'full0', 'omunta', 'guardian', 'claim',
                '--operator', op, '--keys', '/var/lib/omunta/keys', '--to', first_address], text=True)
            assert json.loads(result)['accepted']
            wait_for(lambda: account()['claim_nonce'] > before_credit['claim_nonce'])
            full_claim = before_credit['available']
            assert row(first_address)['unspent'] >= full_claim
        start_a = row(first_address)['unspent']
        claim = subprocess.check_output(compose + ['exec', '-T', 'r0-g0', 'omunta', 'guardian', 'claim',
                                        '--keys', '/var/lib/omunta/keys', '--to', first_address, '--amount', '5'], text=True)
        assert json.loads(claim)['accepted']
        wait_for(lambda: row(first_address)['unspent'] >= start_a + 500_000_000)
        first.locator('a[data-view="send"]').click()
        if first.locator('#send-qr').count():
            image = second.locator('#qr').screenshot()
            first.locator('#send-qr').set_input_files({'name': 'receiver.png', 'mimeType': 'image/png', 'buffer': image})
            expect(first.locator('#send-to')).to_have_value(second_address)
        else:
            first.fill('#send-to', second_address)
        first.fill('#send-amount', '1.25')
        first.locator('#form-send button[type="submit"]').click()
        expect(first.locator('#send-review')).to_be_visible(timeout=20_000)
        expect(first.locator('#send-summary')).to_contain_text(second_address)
        confirmed_at = time.monotonic()
        first.click('#send-confirm')
        link = first.locator('#send-result a')
        expect(link).to_be_visible(timeout=30_000)
        txid = link.get_attribute('href').rsplit('/', 1)[-1]
        final = wait_for(lambda: (tx if (tx := fetch(args.api + '/v1/tx/' + txid))['status'] == 'finalized' else None))
        latency = time.monotonic() - confirmed_at
        wait_for(lambda: row(second_address)['unspent'] == start_b + 125_000_000)
        explorer = browser.new_page()
        explorer.goto(args.explorer + '/#/tx/' + txid, wait_until='domcontentloaded')
        expect(explorer.locator('#main')).to_contain_text('finalized', timeout=20_000, ignore_case=True)
        explorer.goto(args.explorer + '/#/evidence', wait_until='domcontentloaded')
        expect(explorer.locator('#main')).to_contain_text('Certified convictions', timeout=20_000)
        second.locator('a[data-view="overview"]').click()
        expect(second.locator('#app')).to_contain_text('1.25', timeout=20_000)
        browser.close()
    before = fetch(args.api + '/v1/status')['step']
    restarted_at = time.monotonic()
    subprocess.run(compose + ['restart', 'full0', 'wallet-b'], check=True, stdout=subprocess.DEVNULL)
    after = wait_for(lambda: (s if (s := fetch(args.api + '/v1/status'))['step'] >= before else None))
    recovery = time.monotonic() - restarted_at
    assert row(second_address)['unspent'] == start_b + 125_000_000
    assert fetch(args.api + '/v1/tx/' + txid)['status'] == final['status']
    assert fetch(args.api + '/v1/supply')['conserved']
    report = {'full_claim_atoms': full_claim, 'profile': after['profile'], 'round_seconds': after['round_seconds'],
              'boot_verified_step': status['step'], 'later_step': after['step'], 'wallet_count': 2,
              'amount_atoms': 125_000_000, 'txid': txid, 'status': final['status'],
              'confirm_to_node_final_seconds': round(latency, 3), 'restart_seconds': round(recovery, 3),
              'elapsed_seconds': round(time.monotonic() - boot, 3), 'conserved': True,
              'qr_input': bool(image) if 'image' in locals() else False}
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
