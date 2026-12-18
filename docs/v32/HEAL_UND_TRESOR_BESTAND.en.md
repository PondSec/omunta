# Inventory of Heal and vault (HEAL-001a, VAULT-001a)

*English version of [HEAL_UND_TRESOR_BESTAND.md](HEAL_UND_TRESOR_BESTAND.md). If the two differ, the German file is the reference.*

State: 2026-12-17, code `c8bac69` + `dev-todo`. Working state: [TODO.md](../../TODO.md). Results from the baseline
run (heal, v24, v28 green) and the follow-up run with OpenSSL 3.5.4 and numpy (v31: all green except the
non-reproducible single case BASE-001f), see [research/v32/BASELINE.md](../../research/v32/BASELINE.md).

## 1. Heal (joint recovery of checkpoints)

| Check item from the assignment | Test(s) | Result | Remaining gap |
|---|---|---|---|
| Manifest binding | `tests/heal/test_operational.py::test_manifest_independent_of_coin_order_and_signature_subsets`, `tests/v28/test_q7_heal_integration.py::test_r3_vault_checks_q7_manifest_quorum` | green | – |
| Active and historical configuration | `test_configs_digest_unchanged_below_limit_and_rowwise_above`, `test_r1_compact_rows_keep_the_q7_rule` | green | new checkpoint chain after every configuration change (`previous = null`) |
| Quorum for release | `test_gate_needs_fresh_quorum_fence_and_catch_up` | green | – |
| Time state / freshness | `test_freshness_rule_rejects_isolated_old_pin` | green | – |
| Restart | `test_apply_staged_is_idempotent`, `test_predecessor_comes_from_released_bundles_and_restart_does_not_split`, `test_stage_restore_isolated_reopen_compare` | green | – |
| Missing fragments | `test_msr_repair_from_six_helper_halves`, `test_parallel_fetch_failover_and_floor`, `tests/heal/test_heal.py::test_bad_helper` | green | – |
| Old backup | `test_locked_floor_and_quarantine`, `test_journal_vs_certified_history` | green | a journal from an old backup cannot be recognized locally; floor and quarantine only limit the window (STATUS §5) |
| Key instance started more than once | `test_fence_file`, `tests/heal/test_heal.py::test_fence` | green | a second instance on another machine cannot be excluded technically; only a fence declaration |
| Protection against rollback | `test_locked_floor_and_quarantine`, `test_sign_checkpoint_typed_and_once` | green | – |
| Return after a longer separation | `test_r6_return_queue_prefers_q7_score`, `test_r6_dual_priority_unchanged`, lab `tools/heal/return_lab.py` | green (unit), lab not run again | WAN not measured |
| Finalized payments and reserves are preserved | `test_stage_restore_isolated_reopen_compare` (comparison of the restored ledger) | green | a dedicated money-supply test across recovery is missing (ECON-001b) |
| Snapshot above 64 MiB | – | **not supported**: proposer refuses the checkpoint | HEAL-001b |
| 21 region pairs at the final state | `tools/heal/process_probe.py --all-pairs …` | not repeated (≈ 100 min) | HEAL-001c |
| Placement for large geometries | `tests/v32/test_heal_planner_scale.py` | green, new | – |

## 2. Vault (document storage, v0.31 lab)

| Function | Test(s) | Result |
|---|---|---|
| Key management (same master → same keys) | `tests/v31/test_vault.py::test_same_master_same_keys` | green |
| Paper code with typo detection | `test_paper_code_roundtrip_and_typo` | green |
| Shamir t-of-n, no mixing, two shares reveal nothing | `test_shamir_any_three_of_five`, `test_shares_of_two_splits_do_not_mix`, `test_two_shares_do_not_determine_a_byte` | green |
| Encrypted fragments, another owner reads nothing | `test_other_owner_sees_nothing_and_cannot_read`, `tests/v31/test_storage_market.py::test_plaintext_not_in_fragments` | green |
| Repair, device loss, damaged fragment | `test_device_loss_repair_and_restore`, `test_corrupted_fragment_is_ignored`, `test_too_many_offline_fails_cleanly` | green |
| Settlement without burn | `test_unearned_payment_goes_to_repair_reserve_not_burned`, `test_no_coin_is_ever_burned`, `test_payout_conserves_fee`, `test_retrieval_is_paid_per_verified_fragment` | green |
| Wallet side (paper code, slip) | `tests/v31/test_wallet_vault.py` | green |
| CLI split/join/store/get | `test_cli_split_join_store_get` | green |

**Separation of the Heal checkpoint store and the document vault:** the checkpoint store is in
`src/omunta/heal/service.py` (class `Vault`), the document vault in `src/omunta/research/vault*.py` and
`storage_market.py`. The implementations are separate, but the same name `Vault` for both is easy to confuse;
renaming is recorded as VAULT-001e.

**Not present** (confirmed): vault service in the node, storing and retrieving via the wallet side, a time limit for
repairs, holder selection via proof-of-space tickets (VAULT-001b, POCC-001).
