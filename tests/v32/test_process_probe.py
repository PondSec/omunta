"""Q7-003b: the process probe must account for every live endpoint."""
from types import SimpleNamespace

from tools.v32 import process_aq7 as probe


def test_restart_requires_every_node_to_advance(monkeypatch):
    samples = iter([
        {"existing": (11, "head"), "restarted": None},
        {"existing": (11, "head"), "restarted": (10, "old")},
        {"existing": (11, "head"), "restarted": (11, "head")},
    ])
    now = 0

    def sleep(seconds):
        nonlocal now
        now += seconds

    monkeypatch.setattr(probe, "time", SimpleNamespace(monotonic=lambda: now, sleep=sleep))
    net = SimpleNamespace(steps=lambda: next(samples))
    assert probe.wait_for_resume(net, halted_step=10, deadline=5) == 2


def test_history_requires_all_endpoints():
    histories = {"existing": ["a", "b"], "restarted": ["a", "b"]}

    def heads(node, start, end):
        if node not in histories:
            raise OSError("unreachable")
        return histories[node][start:end]

    net = SimpleNamespace(procs=list(histories), heads=heads)
    assert probe.agree(net, 2)
    histories["restarted"] = ["a", "other"]
    assert not probe.agree(net, 2)
    del histories["restarted"]
    assert not probe.agree(net, 2)


def test_restart_sample_after_deadline_is_censored(monkeypatch):
    times = iter((0, 6))
    monkeypatch.setattr(probe, "time", SimpleNamespace(monotonic=lambda: next(times)))
    net = SimpleNamespace(steps=lambda: {"guardian": (11, "head")})
    assert probe.wait_for_resume(net, halted_step=10, deadline=5) is None
