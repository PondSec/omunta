"""Q7-003a: registry transitions in the opt-in live profile."""
import pytest

from omunta.core.codec import Reject
from omunta.core.quorum import Geometry
from omunta.v32.live import POLICY, check_step, layout


def test_live_ladder():
    for a, b in zip(POLICY.ladder, POLICY.ladder[1:]):
        check_step(layout(a), layout(b))
        check_step(layout(b), layout(a))
    for n in (0, 5, 16, 121, 4.0):
        with pytest.raises(Reject):
            layout(n)
    with pytest.raises(Reject):
        check_step(layout(4), layout(12))
    with pytest.raises(Reject):
        check_step(layout(4), Geometry(layout(8).regions))
    with pytest.raises(Reject):
        check_step(layout(4), Geometry(layout(8).regions[::-1], "aq7"))
