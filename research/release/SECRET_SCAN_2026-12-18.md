# Secret scan of the full Git history (RELEASE-001g)

Date: 2026-12-18. Tool: gitleaks 8.28.0 (default rules), run on all refs of a fresh clone
(`main`, `dev`, working branch; 302 commits, about 177 MB scanned).

```sh
gitleaks git . --log-opts="--all" --redact --report-format json --report-path report.json
```

## Result

63 findings, all of rule `generic-api-key`, all false positives:

| File | Findings | What the value is |
|---|---:|---|
| `tests/v25/fixtures/v24-open-history.json` | 34 | `guardian_key`, `payout_key`, `service_key`: ML-DSA-65 **public** keys (1,952 bytes, hex) of disposable lab identities |
| `tests/v26/fixtures/v25-secure-history.json` | 26 | same kind of public keys |
| `research/v24/join-v24-handover.json` | 3 | `credential`: a SHA-256 identifier of a handover application, not a secret |

No private keys, tokens, passwords or wallet files were found. `.gitignore` excludes key,
wallet, database and devnet state files (`*.key`, `*.pem`, `*.wallet*`, `secrets/`,
`/devnet*/`, `*.sqlite*`).

## Limits

The scan covers only what gitleaks rules recognise. It does not prove that no secret was
ever committed in an unusual format. Commits that exist only in other clones or forks were
not scanned.
