# v0.14 executed evidence and limitations

Environment: Python 3.13.5, OpenSSL 3.5.5 (native ML-DSA-65). Reference tests run locally in the supplied environment. v0.13's SHA256 manifest was checked before modifications; the original archive is preserved unchanged under `research/archive/`.

## Reproduction

```
PYTHONPATH=src python -m pytest -q tests/test_resource_election.py tests/test_rioc.py tests/test_policy_codec.py
PYTHONPATH=src python tools/resource_election_model.py --output research/v14/resource-model.json
PYTHONPATH=src python -m c3t_cash.resource_cli --total 10000 --bad 2000 --seats 301
```

Targeted regression: **156 passed**, 55 new + 101 previous RIOC and policy/codec tests, in 14.29 seconds; see `research/v14/targeted-tests.log` and JUnit XML. The entire previous 377-test suite was NOT rerun in v14 (the previous baseline alone recorded over six minutes); its archived logs are retained, not counted as new executions. No actual storage-consensus network, native proof-of-space implementation, VDF, real-time resource benchmark, or external audit was executed. The native PQ signature tests are real; the sampled resources and election conditions are ideal-model inputs.

## Results

- 32,032 exhaustive committee/fault-count combinations, independent brute-force oracle matched the exact rational hypergeometric calculation.
- 150,000 sampled committees over five resource-fraction scenarios (30,000 each), independent seeded PRNG oracle. At 10/20/30/50/90% adversarial capacity, threshold violations were 2/1017/9448/28855/30000. These are threshold violations, not executed double-spends.
- 192,000 independent draws in 3,000 best-of-64 seed-grinding experiments at 20% adversarial capacity, 31 seats: 85/3000 first-seed violations, 2642/3000 best-of-64 violations. Exact unbiased single-draw probability 3.24905%, theoretical independent best-of-64 probability 87.92367%. This intentionally breaks the non-grindability assumption.
- 1,500 actual newly generated ML-DSA-65 keys, each signed a claim with a valid native signature for an already allocated ticket; all 1,500 rejected for not matching its owner commitment. This does NOT test actual storage admission, independence or fraudulent resource proof resistance. In the counterexample, one real owner controlling all 31 tickets successfully claims all 31.
- Three alias-splitting experiments (100, 1,500 and 10,000 tickets) leave selected IDs unchanged under fixed IDs and seed. Separate altered snapshots have different pins.
- Censorship counterexample: from 1,000 model tickets, 200 malicious, a specific seed selects four malicious seats. Withhold 700 honest tickets and authenticate a different local pin: 19 malicious seats. A previously authenticated original pin detects the alteration, but cannot make the missing resources available or prove snapshot completeness.
- Merkle counterexample: 4,194,304 nominal payload bytes, 128 identical valid block openings after discarding all payload. Tree hashes are 65,504 bytes plus 32 seed bytes (~1.56% of nominal payload, excluding Python overhead and transient proof buffers). SHA3 still correctly rejects changed data, paths, index and proof length. This is a deliberate demonstration of why simple Merkle proofs are NOT proof of reserved space.

## Exact risk examples (ideal population of 10,000 equal units)

| Adversarial capacity | 31 Guardians | 100 Guardians | 301 Guardians | 601 Guardians |
|---|---:|---:|---:|---:|
| 10% | 1.21684e-4 | 5.09709e-11 | 6.04007e-30 | 2.30854e-60 |
| 20% | 3.24905e-2 | 6.92776e-4 | 1.47136e-8 | 9.06333e-16 |
| 30% | 3.11878e-1 | 2.19653e-1 | 9.72106e-2 | 3.27040e-2 |

For 20% bad capacity, 10,000 elections, one unbiased draw per epoch, the example union-bound target 1e-9 requires at least 520 seats within the model's 601 ceiling. This is **not** a proposed default: ML-DSA certificates alone would be large, and network throughput, adversary mobility, liveness and actual resource proof soundness were not benchmarked. A larger committee cannot rescue a population controlled by a malicious majority. The CLI shows infeasibility where applicable.

All numbers in this report come from actual `research/v14/resource-model.json` or the targeted run logs. Counterexamples are passing assertions of known failures, not security successes. CI configuration has been updated but not run on the maintainer's GitLab.
