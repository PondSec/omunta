# Bestandsaufnahme Heal und Tresor (HEAL-001a, VAULT-001a)

Stand: 2026-12-17, Code `c8bac69` + `dev-todo`. Arbeitsstand: [TODO.md](../../TODO.md).
Ergebnisse aus dem Baseline-Lauf (heal, v24, v28 grün) und dem Nachlauf mit OpenSSL 3.5.4 und numpy
(v31: alle grün bis auf den nicht reproduzierbaren Einzelfall BASE-001f), siehe
[research/v32/BASELINE.md](../../research/v32/BASELINE.md).

## 1. Heal (gemeinsame Wiederherstellung von Checkpoints)

| Prüfpunkt aus dem Auftrag | Test(s) | Ergebnis | Verbleibende Lücke |
|---|---|---|---|
| Manifestbindung | `tests/heal/test_operational.py::test_manifest_independent_of_coin_order_and_signature_subsets`, `tests/v28/test_q7_heal_integration.py::test_r3_vault_checks_q7_manifest_quorum` | grün | – |
| Aktive und historische Konfiguration | `test_configs_digest_unchanged_below_limit_and_rowwise_above`, `test_r1_compact_rows_keep_the_q7_rule` | grün | neue Checkpoint-Kette nach jedem Konfigurationswechsel (`previous = null`) |
| Quorum für die Freigabe | `test_gate_needs_fresh_quorum_fence_and_catch_up` | grün | – |
| Zeitstand / Frische | `test_freshness_rule_rejects_isolated_old_pin` | grün | – |
| Wiederanlauf | `test_apply_staged_is_idempotent`, `test_predecessor_comes_from_released_bundles_and_restart_does_not_split`, `test_stage_restore_isolated_reopen_compare` | grün | – |
| Fehlende Fragmente | `test_msr_repair_from_six_helper_halves`, `test_parallel_fetch_failover_and_floor`, `tests/heal/test_heal.py::test_bad_helper` | grün | – |
| Alte Sicherung | `test_locked_floor_and_quarantine`, `test_journal_vs_certified_history` | grün | Ein Journal aus einer alten Sicherung ist lokal nicht erkennbar; Untergrenze und Quarantäne begrenzen nur das Fenster (STATUS §5) |
| Mehrfach gestartete Schlüsselinstanz | `test_fence_file`, `tests/heal/test_heal.py::test_fence` | grün | Zweite Instanz auf anderem Rechner technisch nicht ausschließbar; nur Fence-Erklärung |
| Schutz vor Rücksetzung | `test_locked_floor_and_quarantine`, `test_sign_checkpoint_typed_and_once` | grün | – |
| Rückkehr nach längerer Trennung | `test_r6_return_queue_prefers_q7_score`, `test_r6_dual_priority_unchanged`, Labor `tools/heal/return_lab.py` | grün (Unit), Labor nicht erneut gelaufen | WAN nicht gemessen |
| Finalisierte Zahlungen und Reserven bleiben | `test_stage_restore_isolated_reopen_compare` (Vergleich des wiederhergestellten Ledgers) | grün | eigener Geldmengentest über Wiederherstellung fehlt (ECON-001b) |
| Snapshot über 64 MiB | – | **nicht unterstützt**: Proposer verweigert Checkpoint | HEAL-001b |
| 21 Regionspaare auf Endstand | `tools/heal/process_probe.py --all-pairs …` | nicht wiederholt (≈ 100 min) | HEAL-001c |
| Platzierung bei großen Geometrien | `tests/v32/test_heal_planner_scale.py` | grün, neu | – |

## 2. Tresor (Dokumentenablage, v0.31-Labor)

| Funktion | Test(s) | Ergebnis |
|---|---|---|
| Schlüsselverwaltung (gleicher Master → gleiche Schlüssel) | `tests/v31/test_vault.py::test_same_master_same_keys` | grün |
| Papiercode mit Tippfehlererkennung | `test_paper_code_roundtrip_and_typo` | grün |
| Shamir t-von-n, keine Vermischung, zwei Anteile verraten nichts | `test_shamir_any_three_of_five`, `test_shares_of_two_splits_do_not_mix`, `test_two_shares_do_not_determine_a_byte` | grün |
| Verschlüsselte Fragmente, fremder Besitzer liest nichts | `test_other_owner_sees_nothing_and_cannot_read`, `tests/v31/test_storage_market.py::test_plaintext_not_in_fragments` | grün |
| Reparatur, Geräteverlust, beschädigtes Fragment | `test_device_loss_repair_and_restore`, `test_corrupted_fragment_is_ignored`, `test_too_many_offline_fails_cleanly` | grün |
| Abrechnung ohne Burn | `test_unearned_payment_goes_to_repair_reserve_not_burned`, `test_no_coin_is_ever_burned`, `test_payout_conserves_fee`, `test_retrieval_is_paid_per_verified_fragment` | grün |
| Wallet-Seite (Papiercode, Zettel) | `tests/v31/test_wallet_vault.py` | grün |
| CLI split/join/store/get | `test_cli_split_join_store_get` | grün |

**Trennung Heal-Checkpoint-Speicher und Dokumententresor:** Die Checkpoint-Ablage liegt in
`src/omunta/heal/service.py` (Klasse `Vault`), der Dokumententresor in `src/omunta/research/vault*.py` und
`storage_market.py`. Die Implementierungen sind getrennt, aber der gleiche Name `Vault` für beide ist
verwechslungsträchtig; Umbenennung ist als VAULT-001e erfasst.

**Nicht vorhanden** (bestätigt): Tresordienst im Node, Speichern und Abrufen über die Wallet-Seite,
Zeitlimit für Reparaturen, Halterauswahl über Proof-of-Space-Tickets (VAULT-001b, POCC-001).
