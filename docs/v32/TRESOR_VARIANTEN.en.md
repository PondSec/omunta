# Vault: fragment variants 5/7, 8/14, 20/50, 34/85 (VAULT-001c)

*English version of [TRESOR_VARIANTEN.md](TRESOR_VARIANTEN.md). If the two differ, the German file is the reference.*

State: 2026-12-18. Working state: [TODO.md](../../TODO.md), VAULT-001c. Model
[src/omunta/research/vault_variants.py](../../src/omunta/research/vault_variants.py), tool
[tools/v32/vault_variants.py](../../tools/v32/vault_variants.py), data
[research/v32/vault_variants.json](../../research/v32/vault_variants.json), tests
[tests/v32/test_vault_variants.py](../../tests/v32/test_vault_variants.py).

Reproduction: `PYTHONPATH=src python tools/v32/vault_variants.py --out research/v32/vault_variants.json` (≈ 6 s).

Labels: probabilities, traffic and network times are **MODEL**; the codec times are **measured locally** (one CPU of
the test container, synthetic 4 MiB file, median of 3 runs) and are not a hardware measurement in the sense of
PERF-001b. Every codec run discards exactly n−k fragments and checks the byte-identical reconstruction.

## Results

| Variant | Storage factor | tolerated losses | whole regions (of 7) | unreachable, a = 98 % | loss/year, 0.3 %/day, repair 7 days | encode / reconstruct 4 MiB |
|---|---:|---:|---:|---:|---:|---:|
| 5/7 | 1.40 | 2 | 2 | 2.6·10⁻⁴ | 3.5·10⁻² | 0.04 s / 0.04 s |
| 8/14 | 1.75 | 6 | 3 | 3.9·10⁻⁹ | 1.1·10⁻⁶ | 0.10 s / 0.05 s |
| 20/50 | 2.50 | 30 | 4 | 4.5·10⁻⁴⁰ | 3.9·10⁻³⁷ | 0.42 s / 0.17 s |
| 34/85 | 2.50 | 51 | 4 | 9.4·10⁻⁶⁶ | 1.6·10⁻⁶² | 0.65 s / 0.29 s |

**Correlated failures** (same data):

| Variant | unreachable with 1 % region failure (a = 98 %) | … at 5 % | loss if an operator with 20 % of the holders disappears | … with 33 % |
|---|---:|---:|---:|---:|
| 5/7 | 8.5·10⁻⁴ | 9.3·10⁻³ | 0.148 | 0.422 |
| 8/14 | 7.2·10⁻⁶ | 7.6·10⁻⁴ | 0.012 | 0.143 |
| 20/50 | 1.6·10⁻⁸ | 1.4·10⁻⁵ | 1.1·10⁻¹⁰ | 2.5·10⁻⁵ |
| 34/85 | 9.8·10⁻⁹ | 1.0·10⁻⁵ | 1.4·10⁻¹⁶ | 9.6·10⁻⁸ |

**Repair:** a lost fragment is recomputed with Reed-Solomon from k fragments of size F/k. Every repair therefore
downloads **the whole file F**, regardless of the variant; each helper sends F/k. At 50 Mbit/s download and 10 Mbit/s
upload (assumption, not measured) the network transfer for 4 MiB takes 0.67 s in all variants, limited by the
repairer's download. Wider codes lower the load per helper (819 KiB at 5/7, 120 KiB at 34/85), but not the total
traffic per repair.

## Findings

1. **The storage factor mainly buys independence, not regions.** With seven regions each region carries up to 8
   fragments at 20/50 and up to 13 at 34/85. Both survive only four simultaneously failed regions, although 34/85
   tolerates 51 losses.
2. **From 20/50 on, correlated failures determine the risk.** The independent model gives values below 10⁻³⁹,
   whereas region failures of 1 % give about 10⁻⁸. Below 10⁻⁹ the independent numbers are meaningless.
3. **5/7 is weak against a large operator.** If one operator holds 20 % of the holders, a randomly placed 5/7 object
   loses data with 15 % probability when that operator disappears. 8/14 lowers this to 1.2 %. This assumes that
   holders cannot be spread by operator: operators are invisible to the protocol (SYBIL-001).
4. **20/50 and 34/85 have the same storage factor of 2.5.** 34/85 only wins against operator concentration and
   doubles the fragment count, verification effort and codec time. Without reliable operator numbers 20/50 is the
   more economical of the two wide variants.

## Limits and open points

* Failure rates, repair times, region and operator shares are assumptions. Field values only come from PERF-001c/d.
* The model counts permanent departures and temporary unreachability separately. Joint departures of whole regions
  are only modelled as unreachability.
* The verification cost per fragment and epoch (Merkle probes) rises with n and is not assessed here.
* Choosing the default variant is a parameter decision of the owner. The code (`storage_market.K, N = 5, 7`) stays
  unchanged.
