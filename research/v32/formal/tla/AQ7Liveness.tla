---------------------------- MODULE AQ7Liveness ----------------------------
(***************************************************************************)
(* Safe stall and resumption after reunification under AQ7 (Q7-001a),     *)
(* checked with TLC for the 28-seat geometry (n = 4).                      *)
(*                                                                         *)
(* One block value, proposed by a correct leader after reunification       *)
(* (conflicting values are covered by AQ7Protocol.tla). Crash holds the   *)
(* permanently failed seats per region. Before stabilisation regions go   *)
(* down and come back arbitrarily (regional outages, partitions). Any      *)
(* side of a partition with at most four regions misses three whole        *)
(* regions and can never form a quorum (3n > N - T, aq7_smt.py claim       *)
(* three_regions_block), so "on the main side" vs "cut off" (Up) loses no  *)
(* behaviour for liveness. After Stabilise every region is up for good.    *)
(* A certificate forms only from signatures of regions that are up.        *)
(***************************************************************************)
EXTENDS Integers, AQ7Rule

CONSTANTS n, Crash

ASSUME n = 4 /\ Crash \in [Regions -> 0..n]

Alive(i) == n - Crash[i]

VARIABLES signed, up, stable, final

vars == <<signed, up, stable, final>>

Init ==
    /\ signed = [i \in Regions |-> 0]
    /\ up = [i \in Regions |-> TRUE]
    /\ stable = FALSE
    /\ final = FALSE

\* a correct seat of an up region signs the block (once)
Sign(i) ==
    /\ up[i] /\ signed[i] < Alive(i)
    /\ signed' = [signed EXCEPT ![i] = @ + 1]
    /\ UNCHANGED <<up, stable, final>>

\* the certificate forms from the signatures that the up regions can deliver
Visible == [i \in Regions |-> IF up[i] THEN signed[i] ELSE 0]
Certify ==
    /\ ~final /\ Quorum(n, Visible)
    /\ final' = TRUE
    /\ UNCHANGED <<signed, up, stable>>

\* regional outage, partition or reunification before stabilisation
Flip(i) ==
    /\ ~stable
    /\ up' = [up EXCEPT ![i] = ~@]
    /\ UNCHANGED <<signed, stable, final>>

Stabilise ==
    /\ ~stable
    /\ stable' = TRUE /\ up' = [i \in Regions |-> TRUE]
    /\ UNCHANGED <<signed, final>>

Next == \/ \E i \in Regions : Sign(i) \/ Flip(i)
        \/ Certify \/ Stabilise

Fairness == /\ \A i \in Regions : WF_vars(Sign(i))
            /\ WF_vars(Certify) /\ WF_vars(Stabilise)

Spec == Init /\ [][Next]_vars /\ Fairness

\* safety: a certificate exists only if the up regions held a quorum
CertSound == final => Quorum(n, signed)
\* the network can never finalise when the correct seats are too few
NoQuorumNoFinal == ~Quorum(n, [i \in Regions |-> Alive(i)]) => ~final
Inv == CertSound /\ NoQuorumNoFinal

\* liveness after reunification: the block is eventually final
EventuallyFinal == <>final
=============================================================================
