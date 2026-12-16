"""Loopback-only transport and certification measurements with disposable lab keys."""
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
import time
from urllib.error import HTTPError

from omunta import keys
from omunta.core import evidence, pq
from omunta.core.codec import require
from customer_lab import api, start_network, wait


def main():
    with tempfile.TemporaryDirectory() as directory, ExitStack() as cleanup:
        state = start_network(directory, cleanup)
        wait(lambda: api('status')['step'] >= 2)
        require(api('status')['genesis_fingerprint'] == state['fingerprint'], 'wrong lab')
        seed = keys.read_key(Path(directory, 'r0-g3/keys/guardian.key'), 'guardian')
        key = pq.public_key(seed)
        vote = {k: v for k, v in api('registry/step/0')['record']['qc'].items()
                if k in evidence.VOTE_FIELDS.split()}
        other = dict(vote, value='fe'*32, view=vote['view']+1)

        def proof():
            return evidence.make(key, vote, pq.sign(seed, evidence.message(vote)),
                                 other, pq.sign(seed, evidence.message(other)))

        initial = time.monotonic()
        for i in range(1500):
            try:
                api('submit', dict(t='evidence', proof=dict(report=i)))
            except HTTPError as exc:
                with exc:
                    require(exc.code == 422, 'unexpected rejection')
            else:
                raise RuntimeError('unsupported allegation accepted')
        rejected_seconds = time.monotonic()-initial
        for i in range(5):
            status = api('evidence', node=i)
            require(not status['pending_local'] and not status['convictions'], 'false accusation')
        data = proof()
        expected = evidence.verify(data, state['fingerprint'])['id']
        start = time.monotonic()
        require(api('submit', dict(t='evidence', proof=data))['status'] == 'locally-verified', 'submission')
        first, final = {}, {}

        def poll():
            for i in range(5):
                if i in final:
                    continue
                info = api('evidence', node=i)
                rows = info['convictions']
                ms = round(1000*(time.monotonic()-start), 1)
                if expected in info['pending_local'] or rows:
                    first.setdefault(i, ms)
                if rows:
                    require(len(rows) == 1 and rows[0]['evidence'] == expected and
                            rows[0]['confiscated'] > 0, 'incorrect conviction')
                    final[i] = ms
            return len(final) == 5

        wait(poll)
        api('submit', dict(t='evidence', proof=proof()))
        old_step = api('status')['step']
        wait(lambda: api('status')['step'] > old_step)
        rows = [api('evidence', node=i) for i in range(5)]
        require(all(not r['pending_local'] and r['convictions'] == rows[0]['convictions'] for r in rows),
                'duplicate or divergent evidence')
        require(all(api('supply', node=i)['conserved'] for i in range(5)), 'conservation')
        print(json.dumps(dict(rejected=1500, rejection_seconds=round(rejected_seconds, 3),
              first_seen_ms=first, certified_ms=final, convictions=rows[0]['convictions'],
              conserved=True, repeat_pending=False)))


if __name__ == '__main__':
    main()
