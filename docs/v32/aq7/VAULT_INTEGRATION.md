# Tresor (Vault) und AQ7

* **Kein Geld wird vernichtet.** Das v0.31-Tresorprotokoll kennt kein `burn_permille`
  (`tests/v31/test_storage_market.py::test_payout_conserves_fee`). Die Laborengine teilt
  Gebühren vollständig auf, und `supply_check` prüft die Geldmenge nach jedem Block.
* Ein Übergang ändert die Tresorbuchhaltung nicht
  (`test_vault_accounting_is_untouched_by_reconfiguration`). Die Erhaltungssumme ist
  Einlage plus Gebühr, weil die Gebühr nicht von der Einlage abgezogen wird.
* Tresorspeicher zählt nicht für PoCC (POCC.md).
* Tresorknoten brauchen mindestens 14 verschiedene Regionen. Das ist unabhängig von den
  7 Guardian-Regionen.

Offen bleiben im Gesamtauftrag VAULT-001 … VAULT-002 (Mehrprozess-Tresordienst,
Fragmentvarianten, Löschung).
