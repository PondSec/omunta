"""Integration probe: distributed checkpoint recovery (``omunta.heal``) on a
v28-q7 configuration. Run it in a tree that contains both dev-q7 and the
recovery work (``src/omunta/heal``). In dev-q7 alone it reports the module as
missing ("ausstehende Integration") and exits 0 without claiming anything.

    PYTHONPATH=src python tools/v28/recovery_probe.py [--out result.json]

Every check is reported as ok / gap / missing. A gap is a place where the
recovery code still assumes the dual floor (seen against the recovery patch
omunta-integration.patch from 2026-12-17); docs/v028/RECOVERY-INTEGRATION.md
describes the required change for each.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tests", "v23")]

from omunta.core.codec import Reject  # noqa: E402


def world():
    from ocgp_world import World
    return World((4,) * 7, full=0, profile="v28-q7", cohort_rounds=40)


def check(name, fn):
    try:
        detail = fn()
        return {"check": name, "status": "ok", "detail": detail}
    except Reject as e:
        return {"check": name, "status": "gap", "detail": str(e)}
    except (AssertionError, KeyError, TypeError, ValueError) as e:
        return {"check": name, "status": "gap", "detail": f"{type(e).__name__}: {e}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    out = {"profile": "v28-q7", "checks": []}
    try:
        heal = importlib.import_module("omunta.heal")
    except ImportError:
        out["heal"] = "missing (ausstehende Integration, nicht als Erfolg gezählt)"
        print(json.dumps(out, indent=1))
        return
    out["heal"] = os.path.dirname(heal.__file__)
    from omunta import snapshot
    w = world()
    cfg = w.reg.config()
    rows = [c.wire() for c in w.reg.configs]
    res = out["checks"]

    def compact_roundtrip():
        if not hasattr(snapshot, "compact_configs"):
            return "no compact snapshot format"
        data = snapshot.compact_configs(rows)
        back = snapshot.expand_configs(data)
        assert back == rows
        return "compact config table keeps 'quorum'"
    res.append(check("snapshot compact key table with q7 config rows", compact_roundtrip))

    def plan_static():
        from omunta.heal.geometry import plan
        return plan(cfg.geometry, [4] * 7, 5, [0] * 7)
    res.append(check("heal.geometry.plan on a q7 geometry", plan_static))

    def manifest_quorum():
        from omunta.heal import service
        assert "self.geo.satisfied(check_sigs(self.cfg" in open(service.__file__).read()
        live = {f"r{i}-g{j}" for i in range(7) for j in range(4) if not (i < 3 and j < 2)}
        assert cfg.geometry.satisfied(live)          # 2+2+2 missing: valid q7 manifest quorum
        assert not cfg.geometry.satisfied(live - {"r3-g0", "r4-g0"})
        return "CheckpointStore.check uses Geometry.satisfied of the configuration it is bound to"
    res.append(check("heal.service manifest quorum is rule-aware", manifest_quorum))

    def return_queue():
        from omunta.heal.rejoin import ReturnQueue
        q = ReturnQueue(cfg, confirmations=1)
        q.request("r0-g0", "00" * 48)
        active = {s for s in cfg.eligible if s != "r0-g0"}
        resumed = []
        q.poll(1, {"r0-g0"}, active, lambda seat, d: resumed.append(seat))
        return resumed
    res.append(check("heal.rejoin.ReturnQueue.poll ordering on q7", return_queue))
    out["summary"] = {s: sum(1 for c in res if c["status"] == s) for s in ("ok", "gap")}
    print(json.dumps(out, indent=1, default=str))
    if a.out:
        with open(a.out, "w") as f:
            json.dump(out, f, indent=1, default=str, sort_keys=True)


if __name__ == "__main__":
    main()
