"""Registry-level uniqueness of a service account under the v24-open profile."""

from omunta.core import pq, params
from omunta.core.registry import Registry
from omunta import devnet
from omunta.ocgp import messages
from omunta.ocgp.state import Cooperative
from omunta.core.codec import Reject
import pytest


def test_one_record_one_pending_application():
    service = pq.new_seed()
    pub = pq.public_key(service)
    g = devnet.make_genesis(
        devnet.make_operators([4] * 7),
        params=params.cooperative(15, profile="v24-open", qualification_min_tasks=3),
        start_unix=1000,
        full_rewards=[dict(service_key=pub, payout_key=pq.public_key(pq.new_seed()))],
    )
    reg = Registry(g)
    oc = Cooperative(reg)
    s = reg.s
    svc = pq.key_id(pub)
    assert not oc.service_record_ok(s, svc)

    def application(region):
        keys = {k: pq.new_seed() for k in ("guardian", "payout", "p2p")}
        a = dict(
            credential=None,
            region=region,
            keys={k: pq.public_key(v) for k, v in keys.items()},
            endpoint=None,
            label="fixture",
            registry_head=s["head"],
            epoch=s["ocgp"]["election"],
            expires=10,
            service=svc,
            disclosure=None,
        )
        msg = messages.application(reg.chain, a)
        return dict(
            kind="apply",
            application=a,
            sigs={k: pq.sign(v, msg) for k, v in dict(keys, service=service).items()},
        )

    oc.change(s, application("r0"), 0)
    for i in range(1, 1000):
        with pytest.raises(Reject, match="service record already linked"):
            oc.change(s, application("r" + str(i % 7)), 0)
    assert len(s["ocgp"]["apps"]) == 1 and len(reg.config().eligible) == 28
