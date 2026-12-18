# Final report v0.32 – Adaptive Q7 and PoCC

*English version of [ABSCHLUSSBERICHT.md](ABSCHLUSSBERICHT.md). If the two differ, the German file is the reference.*

Branch `dev-adaptive-q7`, start f33c73a, merged into `dev` together with `dev-todo`.

## Result in brief

* **AQ7** (7 × n, 28 … 5,628 seats) is implemented, independently cross-checked and
  exhaustively checked up to n = 20 without deviation. Proven are monotonicity, symmetry,
  tolerance min(N − T, h), global overlap 2T − N, regional overlap ≥ r in ≥ 3 regions, two
  whole regions and equality with Q7 at n = 4.
* **Maximality:** Q7 is maximal (brute force). AQ7 is uniquely maximal exactly for odd d;
  for even d the question is open.
* **Sizing:** factor 20 rejected. At ε = 1 % over 30 years: 84 / 140 / 308 seats for
  10 / 15 / 20 % are exactly minimal, for 25 % 812 (840) suffice, for 30 % 5,404 (5,628).
  Correlated failures (ρ ≥ 0.01 at 25 %) cannot be compensated by any size.
* **Reconfiguration:** lab engine with COMMIT/READY, lineage, journal, SafetyHalt and reserve
  without burn. 12 tests green. Not in omuntad.
* **PoCC:** lab profile. Non-amplification proven. 64 GiB fits no k = 32 plot
  (≈ 97.5 GiB). Bandwidth is only a measurement. Monetary floor €0.
* **Scaling:** cryptography is not the limit. First the delivery receipts limit
  (196 seats), then the 2 MiB frame (≈ 316 signatures). Real multi-process network with
  28 seats: tolerance and halt confirmed, **no resumption after halt** (fixed later, see
  [TEST_REPORT.en.md](TEST_REPORT.en.md)).
* **UI:** "Consensus & decentralization" in the explorer and operator UI, DE/EN, light/dark,
  every number labelled. The lab profile is not shown as mainnet-ready.

## Maturity

| Stage | Assessment |
|---|---|
| private lab (localhost) | AQ7 with 28 seats runnable, reconfiguration only in the lab engine |
| private test network with several participants | not ready (Q7-003a, Q7-003b, SCALE-001f) |
| public test network | not ready |
| mainnet | not ready |

## Open

Q7-001a, Q7-003a, Q7-003b, Q7-004 (paper), POCC-001 remaining work. See TODO.md.
