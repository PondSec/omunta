# Vault and AQ7

*English version of [VAULT_INTEGRATION.md](VAULT_INTEGRATION.md). If the two differ, the German file is the reference.*

* **No money is destroyed.** The v0.31 vault protocol has no `burn_permille`
  (`tests/v31/test_storage_market.py::test_payout_conserves_fee`). The lab engine distributes
  fees completely, and `supply_check` verifies the money supply after every block.
* A transition does not change vault accounting
  (`test_vault_accounting_is_untouched_by_reconfiguration`). The conserved sum is deposit plus
  fee, because the fee is not deducted from the deposit.
* Vault storage does not count for PoCC ([POCC](POCC.en.md)).
* Vault nodes need at least 14 different regions. This is independent of the 7 guardian
  regions.

Still open in the overall assignment: VAULT-001 … VAULT-002 (multi-process vault service,
fragment variants, deletion).
