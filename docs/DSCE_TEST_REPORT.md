# C³T Cash v0.10 — actual test evidence

**Linux/Python 3.13.5, cryptography 46.0.4, pytest 9.0.2.** All experiments are local and research-only. The legacy v0.9 archive is unchanged. No HSM, special hardware or real funds. Test assertion success is not a safety certification; several assertions intentionally reproduce attacks.

## Automated tests

- Initial integrated regression run: 187 passed (147 legacy + 40 DSCE), recorded in `research/v10/pytest-initial-full.log` and `.xml`.
- Final focused DSCE run after adding exact-decision archived recovery and mint-handoff checks: **42 passed**, `research/v10/dsce-pytest.log` and `.xml`. The legacy modules/tests were not modified by the final DSCE additions. The union of tested cases is 147 legacy + 42 new (189), not a claim that the final combined invocation ran all 189 together.
- DSCE guard crash worker invokes `os._exit(73)` before and after SQLite commit in separate processes; pre-commit leaves no vote; post-commit preserves the same signature. No arbitrary power-loss/fsync certification.

Selected concrete scenarios:

| Scenario | Observed outcome |
|---|---|
| Normal restart, no per-object keys | Mint and split payment succeed |
| All seven old transaction witness keys available | Conflicting authorized spend cannot collect guard finality after first payment |
| One/two guard faults, silence, or actual DB rollback | Second certificate rejected in tested cases |
| Three guardian DBs restored after first certificate | **Two conflicting certificates reproduced** |
| Three old guard keys copied sequentially | **Alternative valid proof reproduced**; retained client history detects conflict |
| Competing proposals split 4:3 | **No progress even after connectivity restored**, no two final certificates |
| Five votes, coordinator never received receipt, all guards restart | Final certificate reconstructed from votes |
| Two original votes lost, three remain + two other guards available | Explicit expected-decision retry completes same payment |
| Independent coin after competing proposal stalls | Payment succeeds; independent proof ordering same unspent state |
| 100 logical identities, 90 noncooperative | Five honest transaction witnesses and five honest guardians suffice; 86 nonmember keys gain no votes |
| 100 untrusted relay prefixes (60 invalid, 30 stale, 10 current) | Invalid prefixes dropped; valid compatible proofs merged; no false freshness claim |
| Stale read / challenge replay | No `QUORUM_OBSERVED_UNLOCKED` after known finalization under model |
| TAP handoff | Rotated transaction witness recognized, old roster insufficient; mint handoff preserves epoch/supply |
| Stolen witness keys attempt early mint | Guard clock gate rejects under tested honest clocks |
| Replay/cross-domain, signature corruption, duplicate slots, malformed spend, inflation | Rejected |
| Two genesis guard groups | Wrong group cannot certify; no claim about random safe selection |

## Exhaustive model

`python tools/dsce_model.py --output research/v10/model.json`: 24,389 pairs of quorum/fault configurations, 12,393 lock assignments; 0 conflicting quorum assignments and 0 post-lock unlocked-quorum assignments at fault budget <=2, 29 unique-proposal availability fault sets. Explicit 3-fault and split-lock counterexamples. This is an abstract static per-input register model, not machine-checked proof of the complete executable network or an adaptive membership model.

## Real local TCP test

`python tools/dsce_smoke.py --output research/v10/tcp-smoke.json`: 7 actual witness and 7 actual guard processes. All 14 killed/relaunched after mint, 5 guards killed/relaunched again after collecting votes without receipt; total **19 abrupt restarts**. During subsequent payments 2 witnesses and 2 guards remain stopped. Authentication token rejection, zero premine, first mint, early second mint refusal, exact proof reconstruction from votes, conflict rejection, stale status, normal manual payment and value conservation all pass. Single physical host, loopback only; not 14 independent hardware failure domains. No external HSM or TPM used. The existing legacy graph results are archived, not advertised as rerun for DSCE.

Reproduce: `make dsce`. For all original tests as well: `make check`. The GitLab configuration is included but has not been run on a live GitLab instance by this session.
