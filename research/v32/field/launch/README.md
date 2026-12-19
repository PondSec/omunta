# Omunta private testnet launch archive

The genesis file sets the start to **19 December 2026 at 19:09:42 UTC**.
The network used seven logical regions with four guardians each, on one
physical host. Genesis allocated zero units to founders and had no premine.
These records document a private test, with no monetary value.

## Archived evidence

- [Genesis summary](genesis-summary.json) includes the original file's
  SHA-256, network fingerprint, geometry and configured parameters. The
  protocol field and research profile are separate version labels. The
  summary excludes endpoint declarations and cannot bootstrap a node.
- [Register sequence](registry.csv) covers consecutive steps 0–61 through
  slot 36, immediately before the [100-payment run](../wan-02/README.md).
  Step 0 registered a service operator. Step 1 certified slot 0. Step 3
  recorded the first claim for 0.1 test OMT. The window contains 18 claims.
- [First fee-backed transactions](transactions.csv) gives the four payments
  whose fees were recorded at steps 36, 37, 39 and 53. Each spent one
  certified input and paid 10,000 atoms in fees. Output columns preserve
  transaction order and can include change. They do not identify recipients.
  One test OMT equals 100,000,000 atoms.

Order here means fee absorption in the certified register. It does not
establish the first broadcast, the exact payment time or coverage of
transactions without fees. See also the [first WAN measurements](../wan-01/README.md).

## Verification

We matched the original genesis fingerprint, checked the 62 registry records
in order and replayed the four coin decisions using their input certificates.
A registry-only replay omitted the spent coins and did not balance. After
applying the coin decisions before the corresponding fee records, the ledger
reported balanced supply at every step. The private source records contain
participant data and are excluded from Git.

Run `python3 research/v32/field/launch/check.py` from the repository root to
check the public tables. To reproduce the certificate checks, pass the
original genesis file and a JSON array of the 62 complete records to the
same script in the project environment with `PYTHONPATH=src`. The public
tables alone cannot authenticate the original signatures.
