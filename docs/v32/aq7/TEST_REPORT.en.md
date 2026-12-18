# Test report v0.32 (AQ7/PoCC)

*English version of [TEST_REPORT.md](TEST_REPORT.md). If the two differ, the German file is the reference.*

## Baseline (starting point f33c73a)

Clean worktree, Python 3.13.18, pyca cryptography 50.0.1 (OpenSSL 4.0.2), system libcrypto
OpenSSL 3.5 via `LD_LIBRARY_PATH=/tmp/openssl35/lib`: **1,700 passed, 0 failed,
1,461.9 s**. A first run without OpenSSL 3.5 failed because of the environment. Details:
`research/v32/baseline/`.

## New tests (tests/v32, this thread)

| File | Tests |
|---|---|
| test_aq7_math.py | 35 |
| test_aq7_profile.py | 14 |
| test_reconfig.py | 12 |
| test_pocc.py | 11 |
| test_heal_vault.py | 7 |
| test_consensus_view.py | 2 |
| test_heal_planner_scale.py (AQ7 addition) | 5 |

## Final state

See the section "Final run" below. It is entered after the merge into `dev`.

## Q7-003b · Restart and partition with 28 guardians

Every attempt uses 28 separate guardian processes and one full node on loopback. The nodes
use ML-DSA-65 and ML-KEM-768 via OpenSSL 3.5.7. The round length is 15 seconds. The baseline
runs come from `17d7e4f`. The subsequent pilot runs use the start release from `c66b3a3`.

| Attempt | Observation |
|---|---|
| AQ7 and Q7 before the fix | Progress with seven failures in the pattern `[3,3,1,0,0,0,0]`. Both networks halted at step 13 on an eighth failure. After one seat returned, step 13 stayed put until the end of the observation. |
| AQ7 restart after the fix | The returning seat opened its signing release after 8.573 s. The 22 running processes then continued certifying and reported the same history up to the checked step 26. The old measuring routine gave no reliable data point for the restart time. |
| AQ7 partition after the fix | The probe closed 210 TLS streams between two groups of 14 guardians each. Both groups stayed at step 17. 21.74 s after the connections were released the network was past step 17, with matching certified history up to step 19. |

In both baseline runs the returned seat was connected to 21 peers and had 20 fresh seat
announcements. The regional quorum of the other seats was not enough for its signing
release. Exactly this seat was what the network lacked to reach the quorum again. In the
sample the views rose without the blocked seat being able to vote. With an intact ledger
the start release now counts the node's own eligible seat. The target height still comes
exclusively from authenticated peer announcements. The check of the signature journal, the
rules after ledger loss and the quorums for votes and certificates stay in force.

A first repetition under concurrent CPU load was aborted because API samples
were missing. The follow-up ran the profiles sequentially on `9c70f94`. The
same seat returned three times per profile. Each repetition started from an
observed halt and checked the complete common history of every live process.

| Profile | Restart times in trial order (s) | Median (s) | Signer gate (s) | Rejoin after a 14/14 split (s) |
|---|---:|---:|---:|---:|
| `v28-q7` | 167.9 / 293.9 / 19.3 | 167.9 | 8.478–8.515 | 13.14 |
| `v32-adaptive-q7` | 169.3 / 42.3 / 24.3 | 42.3 | 8.309–8.384 | 9.19 |

All six restarts recovered within the 360-second observation deadline. The
signer gate opened before the network started finalizing. Finalization also
depends on when a reachable leader can collect a valid view quorum. Three
samples per profile establish neither a general performance advantage nor a
WAN bound. The common step remained stable in both partition trials. The
probe found no conflicting certified steps during partition, restart or rejoin.

[Pilot data](../../../research/v32/scaling/q7-recovery-pilots.json) ·
[Repetition data](../../../research/v32/scaling/q7-recovery-repeats.json) ·
[Startup rules](../../v19/PROTOCOL.md#8-consensus)

The partition simulation triggered a separate diagnostic error in AQ7. The previous
transition report queried local regional thresholds for the dual rule. AQ7 now reports the
sum of the five largest capped deficits and the allowed budget. Regressions check the halt
patterns for 28 and 56 seats and the change across the limit when a seat returns.
