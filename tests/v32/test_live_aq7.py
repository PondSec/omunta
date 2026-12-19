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


def test_profile_is_genesis_bound():
    from omunta import devnet
    from omunta.core import params as P
    from omunta.core.registry import Registry

    ops = devnet.make_operators([4] * 7)

    def registry(profile, **kwargs):
        params = P.cooperative(profile=profile, **kwargs)
        return Registry(devnet.make_genesis(ops, params=params, start_unix=1000))

    live = registry(P.AQ7_LIVE_PROFILE)
    assert live.geometry == layout(4)
    assert live.params.cohort_cap and live.params.reserve_obligations
    assert P.parse(live.params.wire()) == live.params
    original = dict(live.genesis, params=P.cooperative(profile="v32-adaptive-q7").wire())
    assert live.chain != Registry(original).chain
    with pytest.raises(Reject, match="cohort"):
        registry(P.AQ7_LIVE_PROFILE, cohort_seat_cap=layout(4).min_blocking_keys())
