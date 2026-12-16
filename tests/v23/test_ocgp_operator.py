"""Public application signing and local-only guardian recommendation."""
import asyncio
import json

import pytest

from omunta import keys
from omunta.cli import main
from omunta.core.codec import Reject
from omunta.node.api import build
from omunta.node.logic import NodeLogic
from omunta.ocgp.messages import application_hash
from ocgp_world import World


def test_sign_application_and_read_certified_status(tmp_path, capsys):
    world = World()
    applicant = world.new_applicant()
    for kind, seed in applicant["seeds"].items():
        keys.write_key(str(tmp_path / (kind + ".key")), kind, seed)
    main(["ocgp", "sign-application", "--keys", str(tmp_path), "--chain", world.chain,
          "--confirm-chain", world.chain, "--head", world.reg.head, "--region", "r0",
          "--label", "applicant", "--epoch", "0", "--expires", "3"])
    signed = json.loads(capsys.readouterr().out)
    app = application_hash(world.chain, signed["change"]["application"])
    world.step(signed["change"])

    node = NodeLogic(world.genesis, guardian_seed=world.ops[0].guardian_seed)
    node.ledger.reg = world.reg
    try:
        handler, _ = build(node).match("GET", "/v1/ocgp")
        state = json.loads(asyncio.run(handler(None)).body)
        assert state["applications"] == [{"id": app, "cred": applicant["cid"], "expires": 3}]
        with pytest.raises(Reject, match="unknown application"):
            node.endorse("ee"*32, applicant["cid"], "accept", "ok")
        recommendation = node.endorse(app, applicant["cid"], "accept", "ok")
        assert recommendation["endorsement"]["seat"] == world.ops[0].seat
        assert world.reg.s["ocgp"]["counters"]["admitted"] == 0
    finally:
        node.signer.close()
