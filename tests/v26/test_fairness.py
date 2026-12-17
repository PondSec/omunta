"""F5 (work counted once) on real node logic in the v26 profile: one
certified service record backs at most one credential, also when its owner
applies a second time with fresh guardian keys."""
import os
import sys

import pytest

from omunta.core import pq
from omunta.ocgp import messages as OM

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "v24"))
from test_open_participation import Lab  # noqa: E402

sys.path.pop(0)


def _application(lab, keys, label):
    s = lab.observer.reg.s
    svc = pq.key_id(pq.public_key(keys["service"]))
    seeds = {"guardian": keys["guardian"], "payout": keys["gpayout"], "p2p": keys["p2p"]}
    body = {"credential": None, "region": "r0", "keys": {k: pq.public_key(v) for k, v in seeds.items()},
            "endpoint": None, "label": label, "registry_head": s["head"], "epoch": s["ocgp"]["election"],
            "expires": s["rounds"] + 30, "service": svc, "disclosure": None}
    m = OM.application(lab.observer.chain, body)
    sigs = {k: pq.sign(v, m) for k, v in seeds.items()}
    sigs["service"] = pq.sign(keys["service"], m)
    return {"kind": "apply", "application": body, "sigs": sigs}, pq.key_id(body["keys"]["guardian"])


def test_one_service_record_backs_one_credential_in_v26(tmp_path):
    lab = Lab(tmp_path, profile="v26-decentralized")
    assert lab.observer.reg.params.cohort_cap == 1
    lab.until(lambda: lab.observer.reg.step >= 2)
    keys = lab.join("a")
    svc = lab.register("a", keys)
    lab.until(lambda: lab.observer.reg.s["ops"].get(svc, {}).get("status") == "full-reward")
    app, cid1 = lab.apply("a", keys)
    lab.until(lambda: app in lab.observer.reg.s["ocgp"]["apps"], 60)
    # the same person, same service record, fresh guardian/payout/p2p keys
    again = dict(keys, guardian=pq.new_seed(), gpayout=pq.new_seed(), p2p=pq.new_seed())
    second, cid2 = _application(lab, again, "second")
    assert cid1 != cid2
    with pytest.raises(Exception, match="service record already linked"):
        lab.observer.submit_change(second)
