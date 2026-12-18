# Resource model

*English version of [RESOURCE_MODEL.md](RESOURCE_MODEL.md). If the two differ, the German file is the reference.*

## Resources and their role

| Resource | counts for candidacy | Reason |
|---|---|---|
| proof of space bound to the key (k ≥ 32) | yes (S) | not cheaply multipliable, cryptographically verifiable |
| simultaneously measured upload | yes (B) | a connection can be shown only once per window |
| vault storage (user files) | no | self-dealing possible |
| OMT balance, reserve | no | no stake, no vote weight |
| operating age, number of keys | no | would favour founders or Sybils |

## Capacity and non-amplification

C(S, B) = min(⌊S/S0⌋, ⌊B/B0⌋) with Σ C(S_i, B_i) ≤ C(ΣS_i, ΣB_i) (Theorem P1).
Taking the minimum prevents a lot of storage from replacing missing bandwidth or vice versa.

## What the model does not achieve

* It binds resources, not people. An operator with large infrastructure receives
  proportionally many units. This is limited only by the cohort cap and the region structure
  ([ROTATION](ROTATION.en.md)), not by PoCC itself.
* An attacker with already existing, unused storage and upload has no marginal cost
  ([ECONOMIC_SECURITY](ECONOMIC_SECURITY.en.md), provable lower bound €0).
* Professional operators pay less per unit (assumed: 35 % of household costs).

## Unit mix (ASSUMED, for the economics)

55 % of participants with 1 unit, 25 % with 2, 15 % with 4, 5 % with 8.
