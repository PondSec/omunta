------------------------------ MODULE AQ7Rule ------------------------------
(***************************************************************************)
(* The AQ7 quorum predicate over signature counts per region (Q7-001a).    *)
(* Same definition as src/omunta/core/aq7.py: seven regions with n seats,  *)
(* N = 7n, T = floor(2N/3)+1, F = floor(3N/10), d = floor(2F/5)+1 (d = 3   *)
(* for n = 4), h = floor((5d-1)/2). A count vector s is a quorum iff       *)
(* sum(s) >= T and every five-region group has capped deficit <= h. The    *)
(* worst five-group is the complement of the two regions with the least    *)
(* capped deficit, so "for all pairs {i,j}: total - m_i - m_j <= h" is the *)
(* same condition (proved for all n in tools/v32/aq7_smt.py, sorted_equiv).*)
(***************************************************************************)
EXTENDS Integers

Regions == 1..7

\* @type: (Int -> Int) => Int;
Sum7(f) == f[1] + f[2] + f[3] + f[4] + f[5] + f[6] + f[7]

NN(n) == 7 * n
TT(n) == (2 * NN(n)) \div 3 + 1
FF(n) == (3 * NN(n)) \div 10
DD(n) == IF n = 4 THEN 3 ELSE (2 * FF(n)) \div 5 + 1
HH(n) == (5 * DD(n) - 1) \div 2
\* minimal overlap of two quorums; Byzantine seats below this bound are safe
Overlap(n) == 2 * TT(n) - NN(n)

Min(a, b) == IF a < b THEN a ELSE b

\* @type: (Int, Int -> Int) => Bool;
Quorum(n, s) ==
    LET m == [i \in Regions |-> Min(n - Min(s[i], n), DD(n))]
        tot == Sum7(m)
    IN  /\ Sum7([i \in Regions |-> Min(s[i], n)]) >= TT(n)
        /\ \A i \in Regions : \A j \in Regions :
              i < j => tot - m[i] - m[j] <= HH(n)
=============================================================================
