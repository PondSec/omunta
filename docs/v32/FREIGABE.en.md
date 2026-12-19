# Release criteria per stage and external review documents (RELEASE-001)

*English version of [FREIGABE.md](FREIGABE.md). If the two differ, the German file is the reference.*

State: 2026-12-17. Authoritative status of each stage: [TODO.md](../../TODO.md), section "Freigaben je Stufe"
(releases per stage). This file defines the **criteria**; a stage is only met when every criterion is listed as
ERLEDIGT (done) with evidence in TODO.md. The historical [RELEASE_CHECKLIST.md](../../RELEASE_CHECKLIST.md) (v0.19)
stays valid as a procedure list for a build; comparison in section 5.

## 1. Local lab (one machine, disposable keys)

| No. | Criterion | Check | TODO ID |
|---|---|---|---|
| L1 | All suites run; every failure is classified as environment or regression | `python -m pytest -q -n 3 tests` with OpenSSL ≥ 3.5 and `.[test,research]` | BASE-001c, BASE-001d |
| L2 | `make todo-check` green, no keys/wallets/databases in the index | `git ls-files \| grep -E '\.key$\|wallet\|sqlite'` empty | TODO-001 |
| L3 | Manifest matches | `python tools/v20/manifest.py verify` in a clean export | BASE-001d |
| L4 | Lab results carry the label "lab/accelerated/loopback" | reports under docs/v32 | DOC-001a |

## 2. Private test network (the owner's own machines, no outsiders)

| No. | Criterion | Check | TODO ID |
|---|---|---|---|
| P1 | Lab L1–L4 met | – | – |
| P2 | CI on GitHub green for all jobs on the commit to be released | Actions run | BASE-001b |
| P3 | Geometry, compensation and snapshot sizes of the chosen network size work end to end | e2e acceptance at the target size | SCALE-001g |
| P4 | Testnet identifier in the genesis fingerprint; wallet rejects a foreign genesis | test with disposable data | UX-001 |
| P5 | Start, observation and evaluation commands documented; hardware measured | measurement logs | PERF-001a, PERF-001b |
| P6 | Recovery after failure and restart checked on separate machines | run log | HEAL-001, PERF-001c |

## 3. Public test network (outside operators, worthless test coins)

| No. | Criterion | Check | TODO ID |
|---|---|---|---|
| Ö1 | Private test network P1–P6 met, 30-day run evaluated | evaluation | PERF-001d |
| Ö2 | All P0 entries ERLEDIGT | TODO.md overview | all P0 |
| Ö3 | Fair, reachable compensation and bounded wait for new participants | tests | PAY-001, PAY-001g |
| Ö4 | Sybil assumptions explicitly documented and visible in the UI | report, UI | SYBIL-001, SYBIL-002, UX-001 |
| Ö5 | External security review without open critical findings | review report | RELEASE-001d |
| Ö6 | Legal assessment, data protection, legal notice, licence | in writing | RELEASE-001e, RELEASE-001f |
| Ö7 | Reproducible builds, signed test artifacts, checksums | two identical builds | RELEASE-001b |
| Ö8 | Independent entry points (at least 7 operators, separate networks) and operation without founder access | run log | PERF-001c, ROT-001 |

## 4. Mainnet

| No. | Criterion | TODO ID |
|---|---|---|
| M1 | Public test network Ö1–Ö8 met and operated over a period fixed in advance without a security incident | all |
| M2 | A positive, evidenced monetary lower bound of economic security, or an explicit owner decision to launch without one | ECON-001 |
| M3 | Genesis ceremony with independent participants, publicly verifiable | RELEASE-001 |
| M4 | Procedure for protocol changes and operator changes without a central authority checked | Q7-003, ROT-001 |
| M5 | Long-term trust anchors / protection of freshly starting nodes | ROT-001d |

Currently **none** of these stages except the local lab is released.

## 5. Comparison with the historical checklist (v0.19)

| Old step | today | Assessment |
|---|---|---|
| 1 clean state, no secrets | L2 | still applies |
| 2 `make v19-test` | L1 covers all suites | extended |
| 3 `make v19-e2e` 30/30 | still mandatory for node changes | still applies |
| 4 TLA+: exactly three expected violations | CI job `tla` | still applies |
| 5 image and PQ interop in both directions | CI job `image`, step in job `test` | still applies; arm64 never started (BASE-001e) |
| 6 Docker Compose run | P5 | still applies |
| 7 version number, CHANGELOG | still applies | – |
| 8 `make v19-release`, SBOM | Ö7 | extended by reproducible builds |
| 9 TEST_REPORT and KNOWN_LIMITATIONS | status now kept in TODO.md | changed |
| 10 PR dev → main, merge commit | still applies; additionally the required check `todo-check` (TODO-001e) | extended |
| 11 no publication before a licence | Ö6 | still applies (licence since decided: Apache-2.0) |

## 6. Question catalogue for the external security review (RELEASE-001d)

Documents: ARCHITECTURE.md, THREAT_MODEL.md, docs/v19/PROTOCOL.md, docs/v028/Q7.md, docs/v32/*, TODO.md, test reports.

1. Does the safety statement (no two finalized values) hold under the documented fault limit for the dual and Q7 rules, also across configuration changes?
2. Is the binding of rule, geometry and profile to the genesis, configuration digest and signed messages complete (no reinterpretation of signature sets)?
3. Is the integration of ML-DSA-65/ML-KEM-768 via OpenSSL or pyca correct (domain separation, canonical encoding, no classical fallback)?
4. Are money-supply conservation, reserve binding, confiscation and recycling atom-exact and without a burn or mint path?
5. Which attacks on availability (withheld receipts, buffer limits, message sizes) are practical?
6. Is Heal recovery sufficiently protected against rollback, old backups and duplicate key instances?

Expected evidence: a written report with findings, severity and status per question.

## 7. Question catalogue for the legal assessment (RELEASE-001e)

Technical fact sheet: Omunta is a research network with worthless test coins (OMT), without pre-allocation, without
founder rights, without capital contribution; guardians sign consensus with disposable or operator keys; the vault
stores encrypted fragments of other users whose content operators do not know.

1. Under what conditions would OMT on the public test network or mainnet be a crypto-asset within the meaning of MiCA or the German Banking Act (KWG), and what obligations follow for developers, operators and the website?
2. What responsibility do node operators bear for encrypted third-party content in the vault (DSA, successor rules to the German Telemedia Act)?
3. What personal data arise (IP addresses, keys, vault metadata: owner identifier, size, time), who is the controller within the meaning of the GDPR, and is a privacy policy needed for Omunta.org?
4. Legal-notice (Impressum) obligation and content for Omunta.org.
5. Effect of the missing licence on third-party contributions and on the distribution of binaries (since resolved: Apache-2.0).

None of these questions is decided by development.

## Python package build (RELEASE-001b)

Two clean source trees and separate Python environments produced
identical wheels from commit `251da70`. The two original setuptools
source archives had identical members and payloads, with different
timestamps.

The package tool uses the commit timestamp and canonicalizes source
archive ordering and metadata. Two builds with different Python hash
seeds then produced byte-identical wheels and source archives.
Rebuilding from the canonical source archive extracted with umask 022
produced the same wheel again.

```bash
python -m pip install --require-hashes -r requirements-build.txt
python tools/release/build_package.py --revision 251da70 --out ./release-artifacts
```

The comparison ran on one x86-64 host. The lock file pins the build
dependencies. Platform-dependent runtime dependencies and container
artifacts need their own hashes and builds on independent hosts.

[Build measurements](../../research/v32/release_package_reproducibility.json)

### Hash-pinned CPython 3.12 runtime packages

The runtime lock pins `cryptography`, `cffi` and `pycparser`. Downloads
with hash verification passed for Linux x86-64 and AArch64 with glibc
2.34 or later and for macOS arm64 11 or later. These target packages
cover Dell/Proxmox on Linux, 64-bit Raspberry Pi systems, and Apple Silicon.

```bash
python3.12 -m pip install --only-binary=:all: --require-hashes -r requirements-runtime-python312.txt
python3.12 -m pip install --no-deps ./release-artifacts/omunta-*.whl
```

A local x86-64 installation passed `pip check`, `omuntad --version`
and an ML-DSA-65 signing check. AArch64 and macOS package tags and
hashes were verified. Execution on those devices and container build
verification remain open.

[Runtime lock file](../../requirements-runtime-python312.txt)
