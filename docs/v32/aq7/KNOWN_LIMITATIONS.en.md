# Known limitations (state v0.32, `dev-adaptive-q7`)

*English version of [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md). If the two differ, the German file is the reference.*

TODO.md is authoritative. This list summarises the state of this work package.

1. **At 28 seats F = 8 is missed.** The tolerance is 7, because Q7 itself is built that way.
2. **Maximality proven only for odd d.** For even d it is open whether a larger family that is
   not budget-shaped exists.
3. **Formal model** (Q7-001a): Z3 proofs and TLA+ models now exist (see
   [FORMAL_VERIFICATION](FORMAL_VERIFICATION.en.md)); exhaustive checks up to n = 20.
4. **Reconfiguration only in the lab engine** (Q7-003a). omuntad cannot change its size live.
   The user interface says so explicitly.
5. **Resumption after a halt** in the 28-seat network with AQ7 confirmed after a fix in the
   pilot run. The distribution of restart times and the process comparison with Q7 are still
   pending ([test report](TEST_REPORT.en.md)).
6. **Delivery receipts from 196 seats**: the genesis is rejected (SCALE-001b/f). Ladder levels
   from 196 seats can therefore not currently be started in the node.
7. **2 MiB frame** from ≈ 316 signatures (SCALE-001h): certificates and configurations from 560
   seats do not fit.
8. **Real multi-process networks measured only up to 28 seats.**
9. **Correlated failures** cannot be compensated by size ([THIRTY_YEAR_MODEL](THIRTY_YEAR_MODEL.en.md)).
10. **PoCC**: 64 GiB fits no k = 32 plot. Bandwidth is a measurement by verifiers, not a proof.
    The provable euro lower bound is 0.
11. **Vacancies** are not explicitly rejected (they do not arise in the lab).
12. **`conflict_possible` is conservative for n > 8** (reports "possible" if the global bound
    does not rule it out).
13. A sporadic failure in the v0.31 storage market test occurred once in the first baseline and
    was green 6 out of 6 times afterwards (BASE-001f, since fixed).
14. None of this is released for a public network or mainnet.
