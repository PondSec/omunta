"""WAN-003: signers can collect different valid quorums for one admission."""
from ocgp_world import World
from omunta.ledger import Ledger


def test_admission_clears_all_variants_before_next_leader():
    world = World(full=0)
    led = Ledger(world.genesis)
    world.reg = led.reg
    world.rounds(1)
    applicant = world.new_applicant()
    change, app = world.application(applicant)
    world.step(change)
    seats = sorted(world.reg.config().eligible)
    for group in (seats[:3], seats):
        decision = dict(kind="admit", app=app,
                        endorsements=world.endorse(app, applicant["cid"], seats=group))
        winner = led.submit_change(decision)
    assert len(led.mem_change) == 2
    eff = world.step(decision, with_round=False)
    led.mem_change.pop(winner)  # exact match removed by _apply_registry
    led._after_ocgp(eff, persist=False)
    assert not led.mem_change
    assert not led._registry_items()
