# Contributing to Omunta

* Work on `dev`; changes reach `main` through a pull request with a merge commit. No force pushes.
* Small commits, one logical change each, with tests.
* Consensus or money changes need: a test that fails before and passes after, an update of `docs/v19/PROTOCOL.md`, and a note in `CHANGELOG.md`. Never lower a threshold, add a mint path or a burn path.
* Never implement cryptographic primitives; use OpenSSL through `omunta.core.pq` or pyca/cryptography. No classical fallback.
* Never commit private keys, wallets, databases, `.env` files or devnet state (`.gitignore`, `.dockerignore`).
* Keep counterexamples. A failing research result is evidence, not something to delete to make CI green.
* Run `make v19-test` (and `make v19-e2e` for node changes) before opening a pull request.
* Historical code in `src/omunta_legacy/` is frozen research; change it only to keep it runnable.
* The license is not decided yet (`LICENSE-DECISION.md`); contributions are accepted only from people who agree that the owner may license them once a license is chosen.
