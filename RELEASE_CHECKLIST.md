# Release checklist

> Release status per stage (lab, private testnet, public testnet, mainnet) is maintained in **[TODO.md](TODO.md)** (section „Freigaben je Stufe“, task RELEASE-001). Step 0 of every release: `make todo-check` passes and no P0 entry is open for the target stage.
The checklist below describes the historical v0.19 lab. The cooperative
research branch uses the separate [v0.23 release gates](docs/v23/KNOWN_LIMITATIONS.md)
and [test report](docs/v23/TEST_REPORT.md).

1. All work merged on `dev`; `git status` clean; no keys, wallets, databases or devnet state tracked (`git ls-files | grep -E '\.key$|wallet|sqlite'` is empty).
2. `make v19-test` green.
3. `make v19-e2e` → 30/30; copy the report to `research/v19/e2e-acceptance.md`.
4. `make v19-tla` → exactly the three expected violations, no others.
5. `make v19-image && make v19-interop` → both directions OK.
6. `docker compose up -d --build`: all services healthy, a claim and a payment work in the wallet UI; `docker compose down -v`.
7. Version bumped in `pyproject.toml` and `src/omunta/__init__.py`; `CHANGELOG.md` entry.
8. `make v19-release` → sdist, wheel, SBOM, `SHA256SUMS` in `release-artifacts/` (git-ignored). Inspect the wheel: no keys or state.
9. `TEST_REPORT.md` and `KNOWN_LIMITATIONS.md` updated with what was actually run.
10. Pull request `dev → main`, CI green, merge with a merge commit (keeps history). Tag `v0.19.x` only after the owner agrees. Never force-push.
11. Ship the `LICENSE` (Apache-2.0) and `NOTICE` files with every image and package.
