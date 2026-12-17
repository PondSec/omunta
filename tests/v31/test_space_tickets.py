"""v0.31 proof-of-space tickets: binding, epoch proofs, replay, lottery."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from omunta.core import pq                                  # noqa: E402
from omunta.core.codec import Reject                        # noqa: E402
from omunta.research import space_tickets as P              # noqa: E402

chiapos = pytest.importorskip("chiapos")
GiB = 1 << 30


@pytest.fixture(scope="module")
def plotted(tmp_path_factory):
    d = str(tmp_path_factory.mktemp("plots"))
    pub, _ = pq.keypair()
    chiapos.DiskPlotter().create_plot_disk(d, d, d, "a.plot", 18, bytes(48), P.plot_id(pub, 0), 200, 32, 2000, 2, False)
    return pub, chiapos.DiskProver(os.path.join(d, "a.plot"))


def test_epoch_proofs_verify_and_bind(plotted):
    pub, pr = plotted
    proofs = P.Ticket(pub, {0: pr}).prove_epoch("b1", 1, 24)
    assert len(proofs) >= 8
    plots = {0: 18}
    assert P.verify_epoch("b1", 1, pub, plots, proofs, 24, min_k=18) == len(proofs)
    assert P.verify_epoch("b2", 2, pub, plots, proofs, 24, min_k=18) == 0         # replay
    other, _ = pq.keypair()
    assert P.verify_epoch("b1", 1, other, plots, proofs, 24, min_k=18) == 0       # theft
    assert P.verify_epoch("b1", 1, pub, plots, proofs + proofs, 24, min_k=18) == len(proofs)   # duplicates
    assert P.verify_epoch("b1", 1, pub, plots, proofs, 24) == 0                    # below production k


def test_plot_for_other_ticket_rejected(plotted):
    _, pr = plotted
    other, _ = pq.keypair()
    with pytest.raises(Reject):
        P.Ticket(other, {0: pr})


def test_weight_floor_and_cap():
    assert P.weight(50 * GiB, 1024 * GiB, 100 * GiB) == 0
    assert P.weight(500 * GiB, 1024 * GiB, 100 * GiB) == 500 * GiB
    assert P.weight(9000 * GiB, 1024 * GiB, 100 * GiB) == 1024 * GiB


def test_draw_reproducible_and_weighted():
    pool = {f"t{i}": (4 if i < 50 else 1) for i in range(1000)}
    a = P.draw("beacon", 1, pool, 28)
    assert a == P.draw("beacon", 1, dict(reversed(list(pool.items()))), 28)
    assert len(set(a)) == 28
    heavy = sum(1 for e in range(300) for s in P.draw("beacon", e, pool, 28) if int(s[1:]) < 50)
    # 50 tickets with weight 4 among 950 with weight 1: expected share about 200/1150
    assert 0.12 < heavy / (300 * 28) < 0.23


def test_honest_fail_probability_small():
    assert P.honest_fail_probability(1, 32, 16) < 1e-3
