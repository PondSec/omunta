from omunta.core.params import shares
from omunta.core.rewards import assignment_ids
from research.v21.rotation import distribution


def test_dust_rotation_against_direct_accounting():
    for n in (28, 32):
        for amount in (0, 1, 2, 3, 5, 95_238_096):
            paid = [0]*n
            for slot in range(321):
                for i, reward in zip(assignment_ids(range(n), slot, 4), shares(amount, slot, 4)):
                    paid[i] += reward
            assert paid == distribution(n, 4, 321, amount, 'slot')
    assert distribution(32, 4, 32, 1, 'slot').count(0) == 24
    assert distribution(32, 4, 32, 1, 'cursor') == [1]*32


def test_cursor_balances_complete_service_cycles_including_wraparound():
    from math import gcd
    import pytest
    from omunta.core.codec import Reject
    from omunta.core.params import weighted_experiment
    from omunta.core.rewards import remainder_offset

    with pytest.raises(Reject, match='requires v21'):
        weighted_experiment(model='weighted-cursor')
    for n in (5, 28, 32, 63, 64):
        for width in range(1, min(n, 8)+1):
            period = n // gcd(n, width)
            for amount in (1, 3, 10):
                paid = [0]*n
                for r in range(period*width):
                    offset = remainder_offset(r, n, width, amount)
                    for i, value in zip(assignment_ids(range(n), r, width), shares(amount, offset, width)):
                        paid[i] += value
                assert len(set(paid)) == 1
                assert sum(paid) == period*width*amount
