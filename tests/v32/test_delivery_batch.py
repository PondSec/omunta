import pytest

from epoch_lab import CHAIN, Lab, seed_of
from omunta.core import custody, pq
from omunta.core.codec import H, Reject
from omunta.v32 import delivery_batch as batch, cert_parts
from test_decision_batch import sign


def test_detached_custody():
    cfg = Lab(n0=4, max_candidates_per_region=4).genesis
    roster = {H([i]): pq.public_key(seed_of(str(i))) for i in range(4)}
    state = dict(last=True, rounds=1, head=H(["head"]), step=2,
                 fragments=[H(["fragment", i]) for i in range(4)])
    tasks = custody.snapshot(state, roster, 4)
    assignment = dict(chain=CHAIN, parent=state["head"], step=2, slot=3,
                      config=cfg.view.digest, tasks=tasks, operators=sorted(tasks))
    rows = []
    for i, op in enumerate(roster):
        digest = tasks[op]["digest"]
        msg = custody.message(assignment, op, digest)
        rows.append(dict(op=op, content=digest, signature=pq.sign(seed_of(str(i)), msg)))
    rows.sort(key=lambda r: r["op"])
    message = batch.statement(cfg, assignment, roster, rows)
    signatures = sign(cfg, message)
    pin, frames = cert_parts.split(cfg, message, signatures)
    rx = cert_parts.Receiver(cfg, message, len(signatures), pin)
    for frame in frames:
        rx.add(frame)
    cert = rx.finish()
    verify = batch.verified_operators
    assert verify(cfg, assignment, roster, rows, cert) == tuple(sorted(tasks))
    for bad in ([], rows[:-1], rows[::-1], [rows[0]] * 2, rows * 3,
                [dict(rows[0], content=H(["other"]))],
                [dict(rows[0], signature=rows[1]["signature"])] + rows[1:]):
        with pytest.raises(Reject):
            verify(cfg, assignment, roster, bad, cert)
    for bad in (dict(assignment, slot=4), dict(assignment, config=CHAIN),
                dict(assignment, chain=H(["different"]))):
        with pytest.raises(Reject):
            verify(cfg, bad, roster, rows, cert)
    with pytest.raises(Reject):
        verify(cfg, assignment, roster, rows, cert[:1])
    subset = rows[:-1]
    subcert = sign(cfg, batch.statement(cfg, assignment, roster, subset))
    assert verify(cfg, assignment, roster, subset, subcert) == tuple(sorted(tasks)[:-1])
