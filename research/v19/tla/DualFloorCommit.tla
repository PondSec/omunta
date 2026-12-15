---------------------------- MODULE DualFloorCommit ----------------------------
(* Safety core of the C3T v0.19 consensus for one object step.

   * Certificates need the dual floor: at least F signers overall and at least
     R regions in which at least q[r] seats signed (Geometry.satisfied).
   * Honest seats sign at most one value per (view, phase) and COMMIT at most
     one value per step across all views (persistent signer journal).
   * Byzantine seats sign anything: a certificate counts them as present.
   * Honest seats COMMIT only after a PREPARE certificate in the same view.

   Invariants:
     Agreement      - no two COMMIT certificates for different values.
     HonestNoFraud  - honest behaviour never produces a fraud proof
                      (same view+phase conflict, or conflicting COMMITs);
                      in particular legitimate view changes are not fraud.
   With |Byz| < min_conflict_keys TLC finds no violation; with
   |Byz| = min_conflict_keys it finds an Agreement counterexample, showing
   the computed bound is exact for the checked geometry. *)
EXTENDS Naturals, FiniteSets

CONSTANTS Seats, Region, Regions, Flat, RegionFloor, Local, Byz, Values, Views,
          CommitOnce   \* TRUE: persistent commit-once journal (v0.19). FALSE: mutant without it.

Phases == {"prepare", "commit"}
Honest == Seats \ Byz

VARIABLES votes   \* set of honest votes <<seat, view, phase, value>>

Sat(Q) ==
  /\ Cardinality(Q) >= Flat
  /\ Cardinality({r \in Regions : Cardinality({s \in Q : Region[s] = r}) >= Local[r]}) >= RegionFloor

Signs(s, v, ph, x) == s \in Byz \/ <<s, v, ph, x>> \in votes

QC(v, ph, x) == \E Q \in SUBSET Seats : Sat(Q) /\ \A s \in Q : Signs(s, v, ph, x)

Voted(s, v, ph) == \E x \in Values : <<s, v, ph, x>> \in votes
CommittedOther(s, x) == \E v \in Views, y \in Values : y # x /\ <<s, v, "commit", y>> \in votes

Init == votes = {}

Prepare(s, v, x) ==
  /\ ~Voted(s, v, "prepare")
  /\ votes' = votes \cup {<<s, v, "prepare", x>>}

Commit(s, v, x) ==
  /\ ~Voted(s, v, "commit")
  /\ (CommitOnce => ~CommittedOther(s, x))
  /\ QC(v, "prepare", x)
  /\ votes' = votes \cup {<<s, v, "commit", x>>}

Next == \E s \in Honest, v \in Views, x \in Values : Prepare(s, v, x) \/ Commit(s, v, x)

Spec == Init /\ [][Next]_votes

TypeOK == votes \subseteq (Honest \X Views \X Phases \X Values)

Agreement == \A x, y \in Values :
                ((\E v \in Views : QC(v, "commit", x)) /\ (\E w \in Views : QC(w, "commit", y))) => x = y

Fraud(s) ==
  \/ \E v \in Views, ph \in Phases, x, y \in Values :
        x # y /\ <<s, v, ph, x>> \in votes /\ <<s, v, ph, y>> \in votes
  \/ \E v, w \in Views, x, y \in Values :
        x # y /\ <<s, v, "commit", x>> \in votes /\ <<s, w, "commit", y>> \in votes

HonestNoFraud == \A s \in Honest : ~Fraud(s)
=============================================================================
