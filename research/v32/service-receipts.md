# PAY-001h — When does a delivery count?

A certified payment alone left all three receipts payable. A separate registry
step for the fee or a claim invalidated all three. Only receipts renewed on
the selected parent before proposal construction earned a reward.

## Local measurements on 2214559

Each offset is the monotonic time immediately after a successful submission
minus the start of proposal construction, in milliseconds. Values are sorted.
Negative values precede construction. Each row uses a new private ledger,
28 guardians, three full nodes, disposable keys and SQLite.

| Scenario | Renewed before proposal | Acceptance offsets (ms) | Paid out of 3 |
|---|---:|---|---:|
| baseline | 0 | -82.181673, -40.305854, -0.074281 | 3 |
| payment | 0 | -122.284164, -83.528083, -41.811121 | 3 |
| claim | 0 | +43.772817, +83.999172, +121.575052 | 0 |
| claim | 1 | -0.023575, +37.187670, +81.971659 | 1 |
| claim | 2 | -38.396788, -0.031057, +40.536370 | 2 |
| claim | 3 | -84.854345, -45.192510, -0.029083 | 3 |
| fee | 0 | +45.644254, +83.951508, +126.757256 | 0 |
| fee | 1 | -0.024967, +43.894503, +79.460446 | 1 |
| fee | 2 | -46.324010, -0.030897, +59.179395 | 2 |
| fee | 3 | -78.367758, -40.578951, -0.035733 | 3 |

The payment row includes the fee in the round. The fee rows insert a separate
fee-only step. The claim rows insert a withdrawal instead. Both payment
scenarios fund the spend before the first deliveries.

The test schedules renewals at simulated slot offsets of 249 and 251 ms,
around the 250 ms proposal. It builds a second proposal at 252 ms when
deliveries were late. That proposal includes all three. Only the first is
certified. The measured offsets include local signing, verification and disk
work. They do not measure network latency or establish the cause of the
[WAN omissions](field/wan-02/fairness.md).

## Reproduce

With the project test dependencies installed, run from the repository root.

```sh
PYTHONPATH="src:$(find tests -mindepth 1 -maxdepth 1 -type d | paste -sd:)" python -m pytest -qs tests/v32/test_service_head_change.py
```

Compare signs and payout counts. Absolute times vary by machine.
