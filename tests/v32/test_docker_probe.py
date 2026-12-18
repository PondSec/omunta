"""SYBIL-001. Replay Docker receiver measurements in both PoCC registries."""
import json
import os
from pathlib import Path

import pytest

pytest.importorskip("chiapos")
from omunta.core.params import POCC_PROFILE, STRICT_POCC_PROFILE
from pocc_world import MBIT, Plots, PoccWorld

RATES = Path(__file__).resolve().parents[2] / "research/v32/sybil/docker-rates.json"
RATES = Path(os.environ.get("OMUNTA_DOCKER_RATES", RATES))


@pytest.fixture(scope="module")
def tickets(tmp_path_factory):
    plots = Plots(tmp_path_factory.mktemp("docker-plots"))
    return {name: plots.ticket(1) for name in json.loads(RATES.read_text())}


@pytest.mark.parametrize("profile", [POCC_PROFILE, STRICT_POCC_PROFILE])
def test_docker_rates_in_registry(profile, tickets):
    rates = json.loads(RATES.read_text())
    w = PoccWorld(profile=profile)
    ids = {name: w.admit(f"r{i % 7}") for i, name in enumerate(tickets)}
    for name, cid in ids.items():
        w.register(cid, tickets[name], name, settle=False)
    w.to_epoch_open()
    w.to_epoch_open()
    space, probes = [], []
    for name, cid in ids.items():
        space.extend(w.space(cid, tickets[name]))
        reports = dict(zip(w.assigned(name), [3 * b for b in rates[name]], strict=True))
        probes.append(w.probe(name, 0, {cid: 5 * MBIT}, reports=reports))
    w.evidence(space, probes)
    w.to_epoch_open()
    units = {name: w.book["history"][cid][-1] for name, cid in ids.items()}
    legacy = int(profile == POCC_PROFILE)
    assert units == {"balanced": 1, "unequal": legacy, "stall": legacy, "disconnect": legacy,
                     **{f"split{i}": 0 for i in range(4)}}
