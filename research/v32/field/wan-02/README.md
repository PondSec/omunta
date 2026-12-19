# Private testnet run 02 — 100 wallet payments

19 December 2026 UTC · PERF-001a/b/c · PAY-001f · BASE-001d

A participant wallet sent 100 separate payments of 0.01 test OMT to a second
participant's previously confirmed claim address. **1.00000000 test OMT**
went to that address. The sender paid another 0.01000000 in fees. These
are test units with no monetary value.

## Timing

```text
ack ms  min 14.965  median 48.276  mean 48.549  p95 69.274  max 78.622
final ms  min 2096.123  median 6881.643  mean 6859.846  p95 9300.700  max 12412.506
elapsed 686.209 s  serial rate 0.14573/s
amount_atoms 100000000
fee_atoms 1000000
```

[Per-payment data](payments.csv) record elapsed milliseconds from just before
the wallet send request to its response (ack) and to the first local node
response reporting finality (final). Both start at the same instant.
The sender used a monotonic clock and slept 40 ms between status requests.
The finality measurement includes request cost, journal writes and polling
delay. It excludes the later independent checks. Cumulative time also includes
the wallet state checks between transfers.

There was one outstanding payment at a time. The next started as soon as the
previous result and destination were checked. This lets the wallet reuse
confirmed change. The measured rate applies to this serial workflow only.
Concurrent payments from separate wallets could behave differently.

## Verification and visibility

The sender checked the testnet fingerprint and the recipient against previous
claim history. For each distinct transaction ID the local node had to report
finality, exactly one output of 1,000,000 atoms to the intended owner and a
10,000-atom fee. The sender wallet independently checked the certificates
locally. A separate full node on a VPS reached the network over the Internet.
A subsequent read compared final status and SHA-256 of the entire signed
transaction, serialized as compact JSON with sorted keys, on both nodes.

All 100 IDs were distinct. All 100 wallet checks and all 100 remote status
and signed payload comparisons passed. Initial remote lookups sometimes
returned HTTP 404 before the corresponding payments appeared.

[Remote observations](visibility.csv) cover payments 45–100, after monitoring
was established. From the local finality record to the first response
showing remote finality the median was **48.99 s**
(range 13.24–57.88 s). Both timestamps used the sender's wall clock.
One persistent management connection queried the remote node's local API
sequentially for outstanding IDs, sleeping two seconds between sweeps.
This measures observed visibility including polling and return traffic.
It is neither one-way latency nor the time a recipient must wait.

The remote participant's screen was not inspected. We did not time wallet
refresh or measure spendability there. A confirmed output can already have
been spent by the time of a balance check. The comparison used transaction
history, independent of other transfers and background operator claims.

## Deployment and load

The existing private network ran profile `v32-adaptive-q7` with 300-second
slots. Seven VMs shared one physical host, each running four guardians.
One VM also hosted the seed. Local regression jobs overlapped the run at
reduced priority. Periodic test claims and service rounds remained enabled.
The sender used its normal wallet and full node. There was no reset or
artificial acceleration of this network.

[15 samples](load.csv) at 15-second intervals cover the middle of the run.
For each sample we summed the Proxmox CPU fraction times allocated vCPUs
over the seven VMs (14 vCPUs allocated). The median was 2.77
CPU equivalents, range 1.98–4.28. Total reported VM memory
ranged from 8,930 to 9,135 MiB. These are whole-VM figures.
The sender reported balanced supply and no halt in every sample.

### Service delivery during payments (PAY-001h)

Slots 37–39 recorded zero certified deliveries out of nine assignments.
See the [register analysis and four regression cases](fairness.md). The sender and the remote replica each reported
`receipt-not-included` for slot 37 and `no-acknowledgment` for slot 38.
The former means a complete local receipt did not enter the certified
round. The latter means no acknowledgment was observed locally. Neither
operator earned a service reward for those two slots. Both had been paid for
slot 36. We do not have the third operator's local diagnostics. The timing
overlap with payments does not establish a cause.

## Additional isolated checks

On macOS arm64, 1,052 selected tests passed in three groups (316, 664
and 72). One test requires a bounded Linux tmpfs and was skipped. Initial
collection failed because Hypothesis and repository imports were missing.
An isolated Python environment with Hypothesis and the repository on the
import path resolved collection. Coverage includes payment simulation,
operator rotation, reserve accounting, recovery, vaults, wallet UX and
service assignment. The separate five-process loopback acceptance run passed
30/30 steps, including crash recovery and loss of quorum. Fault injection
used disposable local nodes only. This was a subset of the regression suite.

For PAY-001f, we ran the native assignment code against synthetic ordered
IDs with 128 samples per size, then repeated with the same disposable genesis.
The separate rotation prototype simulated 2,000 rounds per size. The prototype
measures scheduler cost with successful callbacks. Neither benchmark establishes
network capacity, registration throughput on chain or timely service for a
million operators.

Assignment digests matched at every size.

| Synthetic IDs | Native median µs, run 1 | Run 2 |
|---:|---:|---:|
| 100 | 22.792 | 23.083 |
| 1,000 | 23.166 | 22.541 |
| 10,000 | 22.833 | 21.27 |
| 65,536 | 23.458 | 22.583 |

| Prototype participants | Registration seconds | ms per round |
|---:|---:|---:|
| 100 | 0.0 | 0.0021 |
| 1,000 | 0.0 | 0.0021 |
| 10,000 | 0.003 | 0.0023 |
| 100,000 | 0.027 | 0.0023 |
| 1,000,000 | 0.261 | 0.0023 |

Registration times are rounded to milliseconds. The two native runs had different background workloads.

## Reproduction and limits

Run `python3 research/v32/field/wan-02/check.py` from the repository root.
It checks row order, timing consistency, amounts and fees and recomputes
the summaries. Percentiles use nearest rank. The published observations omit
addresses, endpoints, keys, transaction IDs and raw logs. The offline check
cannot independently authenticate the private ledger.

To repeat the isolated checks from the repository root, use Bash with the
project dependencies, pytest and Hypothesis installed. The regression runs
used Python 3.14 and the acceptance and scheduling runs used Python 3.12.

```bash
export PYTHONPATH=src:.
work=$(mktemp -d)
python -m pytest \
  tests/v19/test_payments_sim.py -q \
  tests/field \
  tests/ux \
  tests/v20 \
  tests/v21 \
  tests/v22 \
  tests/v24 \
  tests/v32/test_{aq7_profile,aq7_wallet_genesis,consensus_view,decision_batch,delivery_batch,econ_conservation,econ_defaults,econ_halving_reserve,heal_manifest,heal_planner_scale,pay_qualification,pool_rotation,reconfig,rot_genesis_cohort,scale_limits,service_rotation,vault_service,vault_variants}.py
python -m pytest -q \
  tests/heal \
  tests/v19/test_{consensus_sim,economics,membership,registry,restart_sim}.py \
  tests/v23/test_ocgp_{rotation,rotation_registry,handover_sim}.py \
  tests/v25 \
  tests/v26 \
  tests/todo
python -m pytest -q \
  tests/v32/test_{heal_vault,control_rotation,rotation_comparison,unit_rotation}.py \
  tests/v19/test_{properties,discipline}.py \
  tests/v23/test_ocgp_{operator,admission,signer}.py
python tools/v19/e2e_acceptance.py --report "$work/e2e.md"
python tools/v32/pay_assignment_scale.py --genesis "$work/g.json" --create-genesis
python tools/v32/pay_assignment_scale.py --genesis "$work/g.json"
python tools/v32/pay_rotation_scale.py --rounds 2000
```

The isolated tests used the source tree at `ceaee13`. The deployed builds were
not independently attested. The [first run](../wan-01/README.md) describes
the shared failure domain. Four independent participants, live rotation,
restart and founder departure, controlled before/after runs and physical
power measurements remain outside this evidence. See [TODO.md](../../../../TODO.md).
