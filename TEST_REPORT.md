# Test report – Omunta v0.19.0

Everything below was actually executed on 2026-12-15, in a 4-core cloud
container (Python 3.13, pyca/cryptography with OpenSSL 4.0.2) and in Docker
(`python:3.13-slim-trixie`, system OpenSSL 3.5.9), and on GitHub Actions.
Development keys only; no independent operators.

| Area | What | Result | Evidence |
|---|---|---|---|
| Unit, simulation, property, fuzz, Sybil | `pytest tests/v19` (registry, discipline, membership, consensus sims with loss/partition/crash, payments incl. refunds, byzantine, restart, Hypothesis properties, mutation fuzzing, economics to end of emission, 1500 Sybil identities) | **69 passed** | `tests/v19/` |
| End-to-end | 30 steps over 5 real `omuntad` processes with TLS P2P: genesis pin, mesh, emission, PoEA, wallets, claim, payment, multi-input, fees, double spend, replay, forged signature, wrong network, crash/restart, below-threshold halt, recovery, real equivocation → ban and confiscation, no key leaks | **30/30** (run twice on final code paths) | `research/v19/e2e-acceptance.md` |
| Docker devnet | `docker compose up` of 4 guardians + full node + wallet + explorer; health, consensus progress, wallet creation and guardian claim in the browser | all healthy, claim credited | this report, screenshots not committed |
| 16 guardians / 4 regions | Docker; whole-region loss, 11 of 16, 10 of 16, recovery | progress / progress / **halt without fallback** / recovery with bounded catch-up; 2 s rounds too fast for 4 cores, 8 s fine | `research/v19/docker-16-guardian-run.md` |
| Multi-host ceremony | `keygen` → `declare` → `assemble` → `verify` → 4 nodes with the normative 300 s profile, peers via genesis endpoints | works; found 150 s view-timeout stall, fixed (timeouts capped at 8 s) | regression test in `test_restart_sim.py` |
| Formal model | TLA+/TLC: dual-floor commit safety with sign-once/commit-once | no violation below the computed bound; violation exactly at it; violation without the journal | `research/v19/tla/README.md` |
| PQ interop | ML-DSA-65 and ML-KEM-768 libcrypto (OpenSSL 3.5.9) ↔ pyca (OpenSSL 4.0.2), both directions | OK | `tools/v19/pq_interop.py` |
| Browser UI | Playwright: wallet onboarding, unlock, send/review/confirm, receive QR, activity, network; explorer all pages, search; dark and light | no console errors | manual run |
| Security checks | wallet API: missing token 401, foreign Host 421, foreign Origin 403; explorer refuses POST; image runs as uid 10001, read-only rootfs, no keys in image | as expected | manual run |
| CI | GitHub Actions workflow `v0.19`: tests + E2E, TLC, amd64+arm64 image build | **green** on `dev` (jobs test, tla, image) | Actions tab |
| Historical baseline | v0.18 suite in Docker without libsodium | 600 passed, 80 failed/errors (libsodium missing) | `research/v19/baseline-v018.md` |
| Release artifacts | sdist, wheel, CycloneDX SBOM, SHA256SUMS | built locally, not published | `make v19-release` |

## Bugs found by this testing and fixed

1. Wallet balance label and history without sync (devnet run).
2. Explorer pagination showed old steps; pending-tx rendering (browser run).
3. Anti-eclipse: one network group could fill the address book and get several dials per pass (Sybil test).
4. Replay of a final transaction reported "pending" (E2E).
5. View timeout scaled with round length, 150 s stall with 300 s rounds (multi-host ceremony).
6. Compose: published API port on an internal network did not work (Docker run).

## Not run

GitLab CI (configured, no GitLab instance); arm64 runtime test (only built in
CI); a multi-day run; real multi-machine network; v0.18 suite with libsodium.
