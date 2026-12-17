import pytest

from epoch_lab import CHAIN, Lab, seed_of
from omunta.core import pq
from omunta.core.codec import H, Reject, encode
from omunta.v32 import decision_batch as batch


def sign(cfg, message):
    return sorted([s, pq.sign(seed_of(h), message)]
                  for s, h in zip(cfg.view.geometry.seats, cfg.holders, strict=True))


@pytest.mark.parametrize("n", [4, 44])
def test_certified_projection(n):
    cfg = Lab(n0=n, max_candidates_per_region=n).genesis
    ctx = CHAIN, cfg, 7, H(["head"])
    rows = sorted([H(["coin", i]), H(["tx", i])] for i in range(8))
    cert = sign(cfg, batch.statement(*ctx, rows))
    assert batch.verify(*ctx, rows, cert) == tuple(map(tuple, rows))
    before = 0
    for row in rows:
        single = sign(cfg, batch.statement(*ctx, [row]))
        assert batch.verify(*ctx, [row], single) == (tuple(row),)
        before += len(encode([[row], single]))
    after = len(encode([rows, cert]))
    print(cfg.view.geometry.n, before, after)
    assert after * 7 < before
    for bad in (rows[:-1], rows[::-1], rows + rows[-1:], [], rows * 513,
                [[rows[0][0], H(["changed"])]] + rows[1:]):
        with pytest.raises(Reject):
            batch.verify(*ctx, bad, cert)
    for wrong in ((H(["other"]), cfg, 7, ctx[3]), (CHAIN, cfg, 8, ctx[3]),
                  (CHAIN, cfg, 7, H(["fork"]))):
        with pytest.raises(Reject):
            batch.verify(*wrong, rows, cert)
    for bad in (cert[:1], cert + cert[:1], cert[:-1] + [[cert[-1][0], cert[0][1]]]):
        with pytest.raises(Reject):
            batch.verify(*ctx, rows, bad)
