#!/usr/bin/env python3
"""Generate and check the TLA+ model of AQ7 finalisation and reconfiguration (Q7-001a).

Usage:
  python3 tools/v32/aq7_tla.py gen                      # (re)write research/v32/formal/tla/AQ7Protocol.tla
  python3 tools/v32/aq7_tla.py check [--length 8] [--only NAME]
                                                        # run Apalache, write research/v32/formal/aq7_tla.json

Tools (not vendored): Apalache 0.63.0 (``APALACHE_HOME``, default
/tmp/tools/apalache) and TLA+ tools 1.8.0 (``TLA2TOOLS``, default
/tmp/tools/tla2tools.jar), both from their GitHub releases.

The spec is generated because the counter abstraction needs one variable per
journal state; the generator keeps the states, signer sets and honest rules
in one table below, which is the part to review. The generated spec is
checked in so that it can be read and re-checked without Python.

Model (abstraction of src/omunta/v32/epochs.py):
  * epoch 0 (n = N0 seats per region) finalises height 1 with value A or B;
  * reconfiguration proposals p = 1..6: P0X, P0Y bind height 0, PAX, PAY,
    PBX, PBY bind height 1 with value A/B; X and Y are two competing
    successor configurations (simultaneous guardian changes, e.g. a grow
    step and another seat lottery), each with n = N1 seats per region and
    its own Byzantine seats;
  * COMMIT needs an old quorum, READY a new quorum; COMMIT + READY = TC;
  * under P0c the successor finalises height 1 again.
Honest seats of a region are interchangeable for the rule, so the state
counts honest seats per region and journal state (counter abstraction).
Byzantine seats sign everything. Regions are on side 1, side 2 or down (0);
any repartition is allowed (partition, regional outage, reunification).
A certificate formed on a side counts the honest signers of that side plus
all Byzantine seats. Honest rules use "certificate formed" instead of
"certificate known locally": the adversary may deliver a formed certificate
to any seat at any time, so both give the same reachable signing behaviour.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TLA_DIR = os.path.join(ROOT, "research", "v32", "formal", "tla")
OUT_JSON = os.path.join(ROOT, "research", "v32", "formal", "aq7_tla.json")

PROPS = range(1, 7)


def PH(p):
    return 0 if p <= 2 else 1


def PV(p):
    return 0 if p <= 2 else (1 if p <= 4 else 2)


def PC(p):
    return 1 if p % 2 == 1 else 2


PNAME = {1: "P0X", 2: "P0Y", 3: "PAX", 4: "PAY", 5: "PBX", 6: "PBY"}
VNAME = {1: "A", 2: "B"}
CNAME = {1: "X", 2: "Y"}

# ----------------------------------------------------------------- tables
# old journal states: (signed finality value, committed proposal)
OLD = [(0, 0), (1, 0), (2, 0)] + [(0, p) for p in PROPS] + [(f, p) for f in (1, 2) for p in PROPS if PH(p) == 1]


def oname(f, p):
    return "o" + ("I" if f == 0 else VNAME[f]) + ("" if p == 0 else "_" + PNAME[p])


# new journal states per configuration c: ("I"), ("R", q), ("F", v)
def new_states(c):
    return [("I",)] + [("R", q) for q in PROPS if PC(q) == c] + [("F", v) for v in (1, 2)]


def nname(c, st):
    if st[0] == "I":
        return f"n{CNAME[c]}_I"
    if st[0] == "R":
        return f"n{CNAME[c]}_R_{PNAME[st[1]]}"
    return f"n{CNAME[c]}_F{VNAME[st[1]]}"


def old_steps():
    """(from, to, guard) honest steps in the old epoch.
    sign_finality: I -> A/B (one value per height, never after COMMIT).
    sign_commit:  one proposal per epoch; height-0 proposals only without a
    signed height-1 block (max_fin <= height); height-1 proposals only if the
    node holds the certified block, i.e. the FinOld certificate exists."""
    out = [((0, 0), (1, 0), "TRUE"), ((0, 0), (2, 0), "TRUE")]
    for f in (0, 1, 2):
        for p in PROPS:
            if PH(p) == 0 and f != 0:
                continue
            guard = "TRUE" if PH(p) == 0 else f'"FinOld{VNAME[PV(p)]}" \\in certs'
            out.append(((f, 0), (f, p), guard))
    return out


def new_steps(c):
    """sign_ready: one per epoch, after Node.freeze saw the COMMIT certificate.
    sign_finality (new epoch, height 1): only under the TC of P0c, one value.
    A seat that accepted the TC without signing READY is merged into the
    READY state of P0c (it then also counts for READY of P0c, which only
    matters once that READY certificate exists anyway)."""
    out = []
    for q in PROPS:
        if PC(q) == c:
            out.append((("I",), ("R", q), f'"Commit{PNAME[q]}" \\in certs'))
    for v in (1, 2):
        tc = f'"Commit{PNAME[c]}" \\in certs /\\ "Ready{PNAME[c]}" \\in certs'
        out.append((("I",), ("F", v), tc))
        out.append((("R", c), ("F", v), tc))
    return out


def certs():
    """certificate name -> (n constant, Byzantine constant, honest signer states)"""
    out = {}
    for v in (1, 2):
        out[f"FinOld{VNAME[v]}"] = ("N0", "Z0", [oname(f, p) for f, p in OLD if f == v])
    for p in PROPS:
        out[f"Commit{PNAME[p]}"] = ("N0", "Z0", [oname(f, q) for f, q in OLD if q == p])
    for q in PROPS:
        c = PC(q)
        s = [nname(c, ("R", q))] + ([nname(c, ("F", v)) for v in (1, 2)] if q == c else [])
        out[f"Ready{PNAME[q]}"] = ("N1", f"Z{CNAME[c]}", s)
    for c in (1, 2):
        for v in (1, 2):
            out[f"FinNew{CNAME[c]}{VNAME[v]}"] = ("N1", f"Z{CNAME[c]}", [nname(c, ("F", v))])
    return out


# ----------------------------------------------------------------- generator
HEADER = r"""---------------------------- MODULE AQ7Protocol ----------------------------
(***************************************************************************)
(* GENERATED by tools/v32/aq7_tla.py gen -- do not edit by hand.           *)
(* Finalisation and reconfiguration under AQ7 (Q7-001a), abstraction of    *)
(* src/omunta/v32/epochs.py. See the generator docstring for the model.    *)
(* Old journal states o<f>[_<p>]: f = signed finality value (I = none),    *)
(* p = committed reconfiguration proposal. New journal states per          *)
(* successor configuration X/Y: I, R_<p> (READY for p), F<v> (accepted     *)
(* the TC of P0<c> and signed value v at height 1).                        *)
(* Variable <state>_<i> is the number of honest seats of region i in that   *)
(* journal state. Certificates are kept by name in the set certs.          *)
(***************************************************************************)
EXTENDS Integers, AQ7Rule

CONSTANTS
    \* @type: Int;
    N0,
    \* @type: Int;
    N1,
    \* @type: Int -> Int;
    Z0,
    \* @type: Int -> Int;
    ZX,
    \* @type: Int -> Int;
    ZY
"""


def generate() -> str:
    """Scalar variables <state>_<region> (region 1..7): Apalache then works on
    plain integers, without function values (the function-valued first draft
    needed minutes per transition)."""
    R = range(1, 8)
    olds = [oname(f, p) for f, p in OLD]
    news = [nname(c, st) for c in (1, 2) for st in new_states(c)]
    allv = olds + news
    nconst = {v: "N0" for v in olds}
    nconst.update({v: "N1" for v in news})
    scal = [f"{v}_{i}" for v in allv for i in R]
    sides = [f"side_{i}" for i in R]
    L = [HEADER.replace("\\* @type: Int -> Int;\n    Z0", "\\* @type: Int -> Int;\n    Z0"), "VARIABLES"]
    for x in scal:
        L.append(f"    \\* @type: Int;\n    {x},")
    for x in sides:
        L.append(f"    \\* @type: Int;\n    {x},")
    L.append("    \\* @type: Set(Str);\n    certs\n")
    tup = "<<" + ", ".join(["Int"] * len(scal)) + ">>"
    L.append(f"\\* @type: {tup};")
    L.append("seats == <<" + ", ".join(scal) + ">>")
    L.append("\\* @type: <<" + ", ".join(["Int"] * 7) + ">>;")
    L.append("sides == <<" + ", ".join(sides) + ">>")
    L.append("vars == <<seats, sides, certs>>\n")
    L.append("Init ==")
    for v in allv:
        for i in R:
            if v == "oI":
                val = f"N0 - Z0[{i}]"
            elif v.endswith("_I") and v.startswith("n"):
                val = f"N1 - Z{v[1]}[{i}]"
            else:
                val = "0"
            L.append(f"    /\\ {v}_{i} = {val}")
    for i in R:
        L.append(f"    /\\ side_{i} = 1")
    L.append("    /\\ certs = {}\n")

    def move(name, a, b, guard, doc):
        n = nconst[a]
        others = [f"{v}_{i}" for v in allv if v not in (a, b) for i in R]
        L.append(f"\\* {doc}")
        L.append(f"{name} ==")
        L.append(f"    /\\ {guard}")
        L.append("    /\\ \\E " + ", ".join(f"k{i} \\in 0..{n}" for i in R) + " :")
        L.append("        /\\ " + " + ".join(f"k{i}" for i in R) + " > 0")
        for i in R:
            L.append(f"        /\\ k{i} <= {a}_{i} /\\ (k{i} > 0 => side_{i} # 0)")
            L.append(f"        /\\ {a}_{i}' = {a}_{i} - k{i} /\\ {b}_{i}' = {b}_{i} + k{i}")
        L.append("    /\\ UNCHANGED <<" + ", ".join(others + sides + ["certs"]) + ">>\n")

    acts = []
    for (fa, pa), (fb, pb), g in old_steps():
        a, b = oname(fa, pa), oname(fb, pb)
        what = "sign finality" if pa == pb == 0 else f"sign COMMIT {PNAME[pb]}"
        move(f"Step_{a}_{b}", a, b, g, f"old epoch: {what}")
        acts.append(f"Step_{a}_{b}")
    for c in (1, 2):
        for sa, sb, g in new_steps(c):
            a, b = nname(c, sa), nname(c, sb)
            what = f"sign READY {PNAME[sb[1]]}" if sb[0] == "R" else f"sign finality {VNAME[sb[1]]} at height 1"
            move(f"Step_{a}_{b}", a, b, g, f"configuration {CNAME[c]}: {what}")
            acts.append(f"Step_{a}_{b}")

    L.append("\\* a certificate on side s counts the honest signers of that side and every Byzantine seat")
    for name, (n, z, states) in certs().items():
        def cnt(i, side_filter):
            h = " + ".join(f"{x}_{i}" for x in states)
            return f"(IF side_{i} = s THEN {h} ELSE 0) + {z}[{i}]" if side_filter else f"{h} + {z}[{i}]"
        L.append(f"Form_{name} == \\E s \\in 1..2 :")
        L.append(f"    /\\ \"{name}\" \\notin certs")
        L.append(f"    /\\ Quorum7({n}, " + ", ".join(cnt(i, True) for i in R) + ")")
        L.append(f"    /\\ certs' = certs \\cup {{\"{name}\"}} /\\ UNCHANGED <<seats, sides>>")
        acts.append(f"Form_{name}")
    L.append("")
    L.append("\\* partition, regional outage (side 0) and reunification: any new assignment")
    L.append("Repartition ==\n    /\\ \\E " + ", ".join(f"t{i} \\in 0..2" for i in R) + " :\n        /\\ "
             + " /\\ ".join(f"side_{i}' = t{i}" for i in R) + "\n    /\\ UNCHANGED <<seats, certs>>\n")
    acts.append("Repartition")
    L.append("Next ==\n" + "\n".join(f"    \\/ {a}" for a in acts) + "\n")
    L.append("Spec == Init /\\ [][Next]_vars\n")

    P = [PNAME[p] for p in PROPS]
    L.append("\\* ------------------------------------------------------------- properties")
    for p in P:
        L.append(f'TC_{p} == "Commit{p}" \\in certs /\\ "Ready{p}" \\in certs')
    L.append(r"""
DecidedA == \/ "FinOldA" \in certs \/ TC_PAX \/ TC_PAY
            \/ ("FinNewXA" \in certs /\ TC_P0X) \/ ("FinNewYA" \in certs /\ TC_P0Y)
DecidedB == \/ "FinOldB" \in certs \/ TC_PBX \/ TC_PBY
            \/ ("FinNewXB" \in certs /\ TC_P0X) \/ ("FinNewYB" \in certs /\ TC_P0Y)

\* no two different values are final at height 1, across both epochs
Agreement == ~(DecidedA /\ DecidedB)

\* the old epoch never finalises beyond the height its COMMIT froze
NoFinalityAfterFreeze ==
    ~(("FinOldA" \in certs \/ "FinOldB" \in certs) /\ ("CommitP0X" \in certs \/ "CommitP0Y" \in certs))
""")
    pairs = [(a, b) for i, a in enumerate(P) for b in P[i + 1:]]
    L.append("\\* at most one reconfiguration per epoch (else Node.freeze raises SafetyHalt)")
    L.append("OneCommit ==\n" + "\n".join(f'    /\\ ~("Commit{a}" \\in certs /\\ "Commit{b}" \\in certs)' for a, b in pairs))
    L.append("\n\\* at most one transition certificate")
    L.append("OneTransition ==\n" + "\n".join(f"    /\\ ~(TC_{a} /\\ TC_{b})" for a, b in pairs))
    L.append("\nSafety == Agreement /\\ NoFinalityAfterFreeze /\\ OneCommit /\\ OneTransition\n")

    L.append("\\* honest seats are conserved per region and never negative")
    cons = []
    for i in R:
        cons.append("    /\\ " + " + ".join(f"{v}_{i}" for v in olds) + f" = N0 - Z0[{i}]")
        for c in (1, 2):
            cons.append("    /\\ " + " + ".join(f"{nname(c, st)}_{i}" for st in new_states(c))
                        + f" = N1 - Z{CNAME[c]}[{i}]")
    L.append("ConservationEq ==\n" + "\n".join(cons) + "\n")
    L.append("NonNegative == " + " /\\ ".join(f"{x} >= 0" for x in scal) + "\n")
    L.append("\\* grouped with \"= TRUE\" so that Apalache checks each group as one condition")
    L.append("\\* instead of 300 trivial ones per transition (which dominated the run time)")
    L.append("Conservation == (ConservationEq = TRUE) /\\ (NonNegative = TRUE)\n")

    L.append("\\* ------------------------------------------------- inductive invariant")
    L.append("\\* a formed certificate had a quorum when it formed; signer sets only grow")
    L.append("\\* and the rule is monotone, so it still has one counting every side")
    sound = []
    for name, (n, z, states) in certs().items():
        args = ", ".join(" + ".join(f"{x}_{i}" for x in states) + f" + {z}[{i}]" for i in R)
        sound.append(f'    /\\ ("{name}" \\in certs => Quorum7({n}, {args}))')
    L.append("CertsSound ==\n" + "\n".join(sound) + "\n")
    L.append("\\* honest seats leave the initial state only when the guard of their step held")
    g = []
    for (fa, pa), (fb, pb), guard in old_steps():
        if guard != "TRUE":
            tgt = oname(fb, pb)
            g.append("    /\\ ((" + " + ".join(f"{tgt}_{i}" for i in R) + f" > 0) => ({guard}))")
    for c in (1, 2):
        for sa, sb, guard in new_steps(c):
            tgt = nname(c, sb)
            g.append("    /\\ ((" + " + ".join(f"{tgt}_{i}" for i in R) + f" > 0) => ({guard}))")
    L.append("GuardsHeld ==\n" + "\n".join(dict.fromkeys(g)) + "\n")
    L.append("Sides == " + " /\\ ".join(f"side_{i} \\in 0..2" for i in R) + "\n")
    L.append("IndInv == Conservation /\\ Sides /\\ CertsSound /\\ GuardsHeld /\\ Safety\n")

    names = list(certs().keys())
    L.append("\\* arbitrary state of the right shape, for the inductiveness check")
    L.append("IndInit ==")
    for v in allv:
        for i in R:
            L.append(f"    /\\ {v}_{i} \\in 0..{nconst[v]}")
    for i in R:
        L.append(f"    /\\ side_{i} \\in 0..2")
    L.append("    /\\ certs \\in SUBSET {" + ", ".join(f'"{x}"' for x in names) + "}")
    L.append("    /\\ IndInv\n")
    L.append("=============================================================================\n")
    return "\n".join(L)


# ----------------------------------------------------------------- checking
MC = r"""-------------------------- MODULE MC_AQ7Protocol --------------------------
(* GENERATED by tools/v32/aq7_tla.py check. ConstInit chooses the Byzantine *)
(* placement symbolically, so one run covers every placement it allows.     *)
EXTENDS AQ7Protocol

\* every placement with at most Overlap - 1 Byzantine seats per configuration
CInitBound ==
    /\ N0 = {n0} /\ N1 = {n1}
    /\ Z0 \in [Regions -> 0..{n0}] /\ Sum7(Z0) <= Overlap({n0}) - 1
    /\ ZX \in [Regions -> 0..{n1}] /\ Sum7(ZX) <= Overlap({n1}) - 1
    /\ ZY \in [Regions -> 0..{n1}] /\ Sum7(ZY) <= Overlap({n1}) - 1

\* any number of Byzantine seats, but only in regions 1 and 2 (by symmetry any two)
CInitTwoRegions ==
    /\ N0 = {n0} /\ N1 = {n1}
    /\ Z0 \in [Regions -> 0..{n0}] /\ \A i \in 3..7 : Z0[i] = 0
    /\ ZX \in [Regions -> 0..{n1}] /\ \A i \in 3..7 : ZX[i] = 0
    /\ ZY \in [Regions -> 0..{n1}] /\ \A i \in 3..7 : ZY[i] = 0

\* non-vacuity: Overlap Byzantine seats in the old configuration must break safety
CInitOverOld ==
    /\ N0 = {n0} /\ N1 = {n1}
    /\ Z0 \in [Regions -> 0..{n0}] /\ Sum7(Z0) = Overlap({n0})
    /\ ZX = [i \in Regions |-> 0] /\ ZY = [i \in Regions |-> 0]

\* non-vacuity: Overlap Byzantine seats in successor X only must break safety
CInitOverNew ==
    /\ N0 = {n0} /\ N1 = {n1}
    /\ Z0 = [i \in Regions |-> 0] /\ ZY = [i \in Regions |-> 0]
    /\ ZX \in [Regions -> 0..{n1}] /\ Sum7(ZX) = Overlap({n1})

\* non-vacuity: Byzantine seats in three regions, unbounded in number
CInitThreeRegions ==
    /\ N0 = {n0} /\ N1 = {n1}
    /\ Z0 \in [Regions -> 0..{n0}] /\ \A i \in 4..7 : Z0[i] = 0
    /\ ZX = [i \in Regions |-> 0] /\ ZY = [i \in Regions |-> 0]
=============================================================================
"""

# (name, cinit, n0, n1, kind, expect); kind "init": Init => IndInv,
# "step": IndInv /\ Next => IndInv' (with IndInv => Safety this proves Safety
# for every reachable state, no depth bound), "bmc": bounded search for a
# reachable violation (non-vacuity of the model).
PAIRS = [(4, 8), (8, 4), (8, 12), (12, 20), (20, 28), (28, 44), (44, 60), (60, 80), (80, 120), (120, 80)]
RUNS = []
for _n0, _n1 in PAIRS:
    _tag = f"{7 * _n0}_{7 * _n1}"
    RUNS += [(f"init_{_tag}", "CInitBound", _n0, _n1, "init", "holds"),
             (f"step_bound_{_tag}", "CInitBound", _n0, _n1, "step", "holds"),
             (f"step_two_regions_{_tag}", "CInitTwoRegions", _n0, _n1, "step", "holds")]
RUNS += [("bmc_over_old_28_56", "CInitOverOld", 4, 8, "bmc", "violated"),
         ("bmc_over_new_28_56", "CInitOverNew", 4, 8, "bmc", "violated"),
         ("bmc_three_regions_28_56", "CInitThreeRegions", 4, 8, "bmc", "violated"),
         ("step_over_old_560_840", "CInitOverOld", 80, 120, "step", "violated")]


def apalache(args, cwd):
    home = os.environ.get("APALACHE_HOME", "/tmp/tools/apalache")
    cmd = [os.path.join(home, "bin", "apalache-mc")] + args
    t = time.perf_counter()
    env = dict(os.environ, JVM_ARGS=os.environ.get("JVM_ARGS", "-Xss512m -Xmx6g"))
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr, round(time.perf_counter() - t, 1)


def check(length: int, only: str | None) -> int:
    results = {}
    if os.path.exists(OUT_JSON):
        with open(OUT_JSON) as fh:
            results = json.load(fh).get("runs", {})
    ok = True
    for name, cinit, n0, n1, kind, expect in RUNS:
        if only and not re.fullmatch(only, name):
            continue
        with tempfile.TemporaryDirectory() as tmp:
            for f in ("AQ7Rule.tla", "AQ7Protocol.tla"):
                shutil.copy(os.path.join(TLA_DIR, f), tmp)
            with open(os.path.join(tmp, "MC_AQ7Protocol.tla"), "w") as fh:
                fh.write(MC.replace("{n0}", str(n0)).replace("{n1}", str(n1)))
            if kind == "init":
                opts = ["--init=Init", "--inv=IndInv", "--length=0"]
            elif kind == "step":
                opts = ["--init=IndInit", "--inv=IndInv", "--length=1"]
            else:
                opts = ["--init=Init", "--inv=Safety", f"--length={length}"]
            enc = os.environ.get("AQ7_SMT_ENCODING", "oopsla19")
            # skip the invariant at state 0 (IndInit already assumes it); check it after
            # every transition of step 1 (one large check over all transitions stalled)
            tune = ["--tuning-options=search.invariantFilter=1->.*"] if kind == "step" else []
            rc, out, secs = apalache(["check", f"--smt-encoding={enc}", *tune, f"--cinit={cinit}", "--next=Next", *opts,
                                      "MC_AQ7Protocol.tla"], tmp)
        got = "holds" if rc == 0 else ("violated" if rc == 12 else f"error rc={rc}")
        r = {"cinit": cinit, "N0": 7 * n0, "N1": 7 * n1, "kind": kind,
             "length": length if kind == "bmc" else (0 if kind == "init" else 1), "result": got,
             "expected": expect, "seconds": secs}
        if got.startswith("error"):
            r["tail"] = out[-2000:]
        if got == "violated":
            m = re.search(r"State \d+: (?:state )?invariant \d+ violated", out)
            r["note"] = m.group(0) if m else "counterexample found"
        results[name] = r
        ok &= got == expect
        print(f"{name:28s} N0={7*n0:4d} N1={7*n1:4d} {kind:4s} {got:10s} (expected {expect}) {secs:7.1f}s",
              flush=True)
        with open(OUT_JSON, "w") as fh:
            json.dump({"tool": "apalache 0.63.0", "spec": "research/v32/formal/tla/AQ7Protocol.tla",
                       "runs": results}, fh, indent=2, sort_keys=True)
            fh.write("\n")
    return 0 if ok else 1


# TLC runs of AQ7Liveness.tla (n = 4, 28 seats): crash vector per region and
# expectation for the invariant (safe stall) and for EventuallyFinal.
TLC_RUNS = [
    ("live_capped_3_3_1", (3, 3, 1, 0, 0, 0, 0), "holds"),        # sum 7 = tau, capped load 7 = h
    ("live_two_regions", (4, 4, 0, 0, 0, 0, 0), "holds"),         # two whole regions
    ("live_spread_1x7", (1, 1, 1, 1, 1, 1, 1), "holds"),          # 7 missing, one per region
    ("live_edge_9", (1, 1, 1, 1, 1, 1, 3), "holds"),              # 9 > tau missing, still a quorum
    ("stall_regional_3_3_2", (3, 3, 2, 0, 0, 0, 0), "liveness violated"),   # load 8 > h
    ("stall_global_10", (2, 2, 1, 1, 1, 1, 2), "liveness violated"),        # 18 < T = 19 alive
    ("stall_three_regions", (4, 4, 4, 0, 0, 0, 0), "liveness violated"),
]


def tlc(only: str | None) -> int:
    jar = os.environ.get("TLA2TOOLS", "/tmp/tools/tla2tools.jar")
    out_path = os.path.join(ROOT, "research", "v32", "formal", "aq7_tlc.json")
    results = {}
    if os.path.exists(out_path):
        with open(out_path) as fh:
            results = json.load(fh).get("runs", {})
    ok = True
    for name, crash, expect in TLC_RUNS:
        if only and not re.fullmatch(only, name):
            continue
        with tempfile.TemporaryDirectory() as tmp:
            for f in ("AQ7Rule.tla", "AQ7Liveness.tla"):
                shutil.copy(os.path.join(TLA_DIR, f), tmp)
            with open(os.path.join(tmp, "MC.tla"), "w") as fh:
                fh.write("---- MODULE MC ----\nEXTENDS AQ7Liveness\nMCCrash == <<"
                         + ", ".join(map(str, crash)) + ">>\n====\n")
            with open(os.path.join(tmp, "MC.cfg"), "w") as fh:
                fh.write("CONSTANT n = 4\nCONSTANT Crash <- MCCrash\nSPECIFICATION Spec\n"
                         "INVARIANT Inv\nPROPERTY EventuallyFinal\nCHECK_DEADLOCK FALSE\n")
            t = time.perf_counter()
            p = subprocess.run(["java", "-XX:+UseParallelGC", "-cp", jar, "tlc2.TLC", "-workers", "2",
                                "-cleanup", "-config", "MC.cfg", "MC.tla"], cwd=tmp, capture_output=True, text=True)
            secs = round(time.perf_counter() - t, 1)
        o = p.stdout + p.stderr
        if "No error has been found" in o:
            got = "holds"
        elif "Temporal properties were violated" in o or re.search(r"Temporal property \w+ was violated", o):
            got = "liveness violated"
        elif "is violated" in o:
            got = "invariant violated"
        else:
            got = f"error rc={p.returncode}"
        m = (re.findall(r"([\d,]+) distinct states found", o) or [None])[-1]
        r = {"crash": list(crash), "result": got, "expected": expect, "seconds": secs,
             "distinct_states": int(m.replace(",", "")) if m else None,
             "invariant_ok": "is violated" not in o}
        if got.startswith("error"):
            r["tail"] = o[-2000:]
        results[name] = r
        ok &= got == expect
        print(f"{name:24s} {got:18s} (expected {expect}) states={r['distinct_states']} {secs}s", flush=True)
        with open(out_path, "w") as fh:
            json.dump({"tool": "TLC (tla2tools.jar, GitHub release v1.8.0)",
                       "spec": "research/v32/formal/tla/AQ7Liveness.tla", "runs": results},
                      fh, indent=2, sort_keys=True)
            fh.write("\n")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gen")
    c = sub.add_parser("check")
    c.add_argument("--length", type=int, default=4)
    c.add_argument("--only")
    t = sub.add_parser("tlc")
    t.add_argument("--only")
    a = ap.parse_args()
    if a.cmd == "tlc":
        return tlc(a.only)
    if a.cmd == "gen":
        with open(os.path.join(TLA_DIR, "AQ7Protocol.tla"), "w") as fh:
            fh.write(generate())
        return 0
    return check(a.length, a.only)


if __name__ == "__main__":
    sys.exit(main())
