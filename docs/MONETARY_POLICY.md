# Monetary policy — v0.8

## Normative arithmetic for the reference genesis

All quantities are unsigned positive atomic units represented as bounded integers (Python reference rejects booleans and floating-point values). 1 C³T = 100,000,000 atoms. Initial reward R0 = 2,000,000,000 atoms. Halving H = 420,420 emission rounds; target period T = 300 seconds. Genesis supply is zero. Epoch e is zero based; e=0 is the first emission. The owner does not set a market price. There is no price oracle, peg, founder allocation or exceptional minting key.

```
reward(e) = R0 >> min(floor(e/H), bit_length(R0))
cap = H * sum(R0 >> k for k in [0, bit_length(R0)))
```

`src/c3t_cash/policy.py` is the executable reference. The resulting total is **1,681,679,994,534,540 atoms = 16,816,799.94534540 C³T**. The ideal real-valued geometric limit of 16,816,800 differs by 0.05465460 C³T because fractional atoms are discarded. 31 positive reward eras; 13,033,020 positive rounds; the last reward is one atom. The first era creates 8,408,400 C³T; the next 4,204,200 C³T. The final cap assumes all eligible rounds eventually finalize.

At regular operation: 288 rounds/day, initially 5,760 C³T/day. H*T = 126,126,000 seconds = 1,459.791666... days (about four years). Payments do not wait for an emission round.

| Era | Reward / round | Rounds |
|---|---:|---:|
| 0 | 20 | 420420 |
| 1 | 10 | 420420 |
| 2 | 5 | 420420 |
| 3 | 2.5 | 420420 |
| 4 | 1.25 | 420420 |
| 30 | 0.00000001 | 420420 |
| 31+ | 0 | no further mint successor |

## Serialization of emission, not payments

Genesis introduces exactly one mint object with epoch zero. A valid `mint` transition consumes it, creates the exact deterministic reward outputs, and (unless reward is exhausted) creates one successor mint object at e+1. A `mint_handoff` consumes the current mint object, creates another at the SAME epoch with a new roster/payout binding, and creates no monetary output. All mint transitions use old commit and seal quorums. Honest state verification rejects replay, skipped inputs and inflation. A valid signature alone cannot override monetary conservation.

The manifest is pinned by its hash. The code accepts custom bounded genesis parameters for explicitly separate research chains; these are not an upgrade to an existing chain. A mainnet profile must lock the agreed constants and have its own domain and genesis, not reuse research receipts.

## Timing assumptions

The witness checks its own wall clock: `now >= start_unix + e * T`. A requester can impose an additional `max_epoch` bound but cannot use that bound to bypass the local clock. The operator CLI also rejects early proposals. A quorum includes at least three honest positions under f<=2, so if their clocks are within epsilon of true time, an early round cannot pass by more than epsilon. Offline verification of receipts trusts this honest-clock assumption; no timestamp authority or VDF proves absolute wall time. Time can move backwards, NTP can fail, clocks can be compromised, a halted chain can catch up multiple overdue rounds. **300 s is the target spacing and earliest schedule, not a measured guarantee of one round every 300 s.** Future work: authenticated time observations, skew alarms, round catch-up policy, and a formal time model. Do not equate signed timestamps with objective time.

## Research allocation — not final token economics

For each reward, divide atoms evenly over seven current configured payout addresses, distributing the remainder in a rotating deterministic order. Zero-valued outputs are omitted. Handoff updates one payout address with the new seat; old Coin ownership cannot be changed by administrative handoff. This mechanism provides testable deterministic issuance but is not a fair open distribution mechanism. Rewarding every transport identity is Sybil-vulnerable. Rewarding only a fixed set of seats can produce concentration and incentives to capture admission. Before any mainnet: choose and analyze distribution, participation costs, admission incentives, transaction fees after emission, inactive seat treatment, economic bribery and independently measured distribution. No guaranteed profit, no sale, no exchange listing, no economic security claim.
