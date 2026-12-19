# BASE-001d · Integration check on dev

*English version of [DEV_REGRESSION.md](DEV_REGRESSION.md). If the two differ, the German file is the reference.*

Linux x86_64, four CPUs, Python 3.12.14, OpenSSL 3.5.7, cryptography 50.0.0, pytest 9.0.2, pytest-xdist 3.9.0,
chiapos 2.0.12. Private test networks and synthetic data. No statement about WAN or production security.

| State | passed | failed | errors | skipped | seconds |
|---|---:|---:|---:|---:|---:|
| f0db8da | 1864 | 1 | 0 | 1 | 959.69 |
| follow-up run from cdc0cd0 | 1865 | 2 | 2 | 1 | 1094.86 |
| 12a4527 | 1873 | 0 | 0 | 1 | 1077.47 |

The follow-up run serves diagnosis only. Changes were added meanwhile. The first run showed the wrong position
assumption in the v28 profile test. Independently, seven Heal checksums were outdated. In the follow-up run the
native plotter lowered the hard and soft file limit from 16384 to 600. Two workers exhausted their descriptors;
SQLite and temporary directories were affected. Since 7361736 a child process creates the plots and the tests check
the unchanged limit. On 12a4527 all four workers stayed at 16384. The final run covers all 1874 collected cases.

The only skip was test_real_enospc_on_bounded_tmpfs in tests/v22/test_diskguard.py. Even in a separate user and mount
namespace the 1 MiB tmpfs could not be mounted. Repeat this test on its own on an isolated Linux test machine with
mount rights. Never fill the host file system.

E2E on f0db8da and 12a4527 30/30 each (84 and 88 s). In the starting run PQ interop libcrypto to pyca and back also
succeeded. Source manifest 12a4527 checked with 1805 files. No mainnet, no merge.

## Reproduction in the cloud

In the existing checkout record the commit under test with git rev-parse HEAD.

~~~bash
set -eo pipefail
cd /workspace/omunta
source /workspace/venv/bin/activate
pip check
make todo-check
python tools/todo/todo_check.py diff --base f0db8da
git diff --check f0db8da HEAD
sha256sum --quiet -c HEAL-SHA256SUMS
d=$(mktemp -d)
git archive HEAD | tar -xf - -C "$d"
python tools/v20/manifest.py verify "$d"
OPENBLAS_NUM_THREADS=1 python -m pytest -n 4 -q tests --junitxml=/tmp/final.xml --durations=10
python tools/v19/e2e_acceptance.py --report /tmp/final-e2e.md
~~~

The binding resumption procedure is in [TODO.md](../../TODO.md).

## GitHub acceptance · BASE-001b and TODO-001b

On `07b4a61` GitHub ran the jobs `test`, `full`, `image` and `tla` successfully. The fast job covers v19–v26, v28,
v31, Heal and Field as well as PQ interop and the v19 end-to-end acceptance. The extended job collects the legacy and
current suites under `tests`, including v32 and TODO. Its filter only leaves out v19, v20 and v21, which run in the
fast job. Both jobs install `v31-lab`.

The separate TODO workflow succeeded in PR #8 from `dev` to `main` and on the push of `b47f7d4` to `dev`. The
self-tests additionally check the merge-base and push-base selection and the visible warning for an unknown base.
Branch protection remains an external administration task.

- [GitHub test run on 07b4a61](https://github.com/PondSec/omunta/actions/runs/50266627477)
- [TODO workflow in PR #8](https://github.com/PondSec/omunta/actions/runs/50160090130)
- [TODO workflow on the push to dev](https://github.com/PondSec/omunta/actions/runs/50271693526)

## Interim regression after genesis and scaling work

The clean tree at `1e00f7c84b040bb820122ff8f92cb4c446450a32` ran on Python
3.12 with four pytest workers. Of 2,028 cases, 2,027 passed. The ENOSPC test
skipped because the host barred a bounded tmpfs mount. The suite took
1,180.20 s. All 30 v19 end-to-end checks passed in 113 s. Both manifests,
the TODO check and the Git whitespace check passed on the same revision.

An earlier run at `4b30c8a` had 2,001 passes, one skip and one failing profile
test. The test treated the new AQ7 batch profile as dual. Commit `3d07168`
checks the geometry for every registered AQ7 profile.

## Two later CI failures

The full job on `402fd20` failed in the AQ7 profile test. Its expected
list still contained two profiles after `v32-pocc` was added. The fix
uses the shared profile list. All four GitHub jobs passed on `7bb05dc`.

In legacy PoEA polling on `1fcf81f`, the last node received evidence from
step zero before the first certified record. Local quarantine was already
active while the ledger still showed step zero. The test stopped waiting
on the first event. It now waits within the existing deadline for both
events and still checks quarantine and ledger height after restarting.

- [Profile test on 402fd20](https://github.com/PondSec/omunta/actions/runs/50341333873)
- [Passing run on 7bb05dc](https://github.com/PondSec/omunta/actions/runs/50343788996)
- [Legacy polling on 1fcf81f](https://github.com/PondSec/omunta/actions/runs/50340377970)

## Interim regression after the recovery follow-up

The archived commit `c3c2c1117da90d0dbd4f2cb6d4be26e861966615`
collected 2,063 cases in the complete pytest suite with three workers.
It passed 2,061 tests in 820.72 s. The tmpfs ENOSPC case skipped because
mount permission was unavailable. In
`tests/v32/test_pocc_multiprocess.py::test_global_window_through_the_registry`,
one of four identities sharing an uplink earned one unit during the
common bandwidth window. The test expected zero. It stopped before
checking the aggregate rate. BASE-001i tracks this result.

On the newer `3a730f5`, which includes POCC-002a, all five cases in the
same test file passed in a focused run in 63.55 s. That revision still
needs a full regression under comparable load.

The separate v19 acceptance test on the archived `c3c2c11` passed all
30 steps in 84 s. The source manifest covered 1,982 files. Heal and
research checksums, the TODO check and Git whitespace checks passed.

## Full regression with POCC-002a

On `50ed506`, three workers ran 2,081 cases in 1,126.34 s. Of those,
2,079 passed. The bounded tmpfs could still not be mounted. One PoCC
case failed again. In
`test_global_window_through_the_registry[inflate-sybil]`, one of four
identities earned one unit. The other two variants of the test passed.
The failing case stopped before the aggregate throughput assertion.

With at most one faulty prober, the median of three reports lies between
the two honest readings. This property places no requirement on how
individual connections divide their shared uplink. The next measurement
needs to record the individual rates, their margins to the eligibility
threshold, and aggregate throughput. The failure remains open.

The v19 end-to-end acceptance run on the same archived revision passed
all 30 steps in 73 s. The TODO check, source manifest, Heal and research
checksums, and Git whitespace check passed.

## BASE-001i / POCC-002a – targeted rerun after f6fa30f

Four competing CPU load processes with a four-core quota. Before the change only
three of four identities passed in separate windows. With FIFO but no catch-up,
honest participants also failed under concurrent load (A reported 3.355 / 3.355 /
3.318 Mbit/s). Neither result establishes the historical cause on 50ed506.

Each chunk now reserves one transmission slot on the shared uplink. The relay
allows at most 50 ms of catch-up credit after scheduling delays. Probers share a
monotonic time origin. Senders have enough data for the full interval at 1.02 B0.
Tests use the lab tool's 1 s lead and 5 s window. Tolerance remains 30 permille.
Rerun under CPU load with
`python -m pytest -q -s 'tests/v32/test_pocc_multiprocess.py::test_global_window_through_the_registry[inflate-sybil]'`.

[Measurement in bit/s](sybil/inflate-sybil.json). The first report in each Sybil
group was multiplied by 20. The highest C median was 2.536 Mbit/s against a
3.880 Mbit/s threshold. A, B1 and B2 each earned one unit, all C and D earned zero.
The raw median sum was 7.805 Mbit/s and combined receiver throughput about
8.002 Mbit/s. These quantities need not agree. Both are checked before unit
assertions. This is a loopback run. WAN and full regression remain separate.

## BASE-001i / POCC-002a — replay of the short window

[24 loopback measurements](sybil/relay-skew.json), six pairs per comparison
with alternating order, concurrent test load and a two-CPU quota. Run
`run(default_scenario(), b0=4000000, lead=0.5, window=2)` in
`tools/v32/pocc_multiprocess.py` on 50ed506 (old) and 23c2f55 (pocc_multiprocess).
For the second comparison use 23c2f55 twice, substituting only the 50ed506
Bucket class inside each spawned relay (old-bucket versus fifo).

Each column contains three scaled reports for one credential. Multiply
the first by 20 and take the median. On the old code two of six windows
crossed 3,880,000 bit/s. In pair 3 the C3 median rose from 1,941,504 to
3,919,872 bit/s while the shared physical rate (sum of all entries divided
by three) was 8,011,776 bit/s. Run
`python -m pytest -q tests/v32/test_pocc_multiprocess.py -k replay`
to verify both allocations. In both series with current FIFO the highest
inflated median was 2,211,840 bit/s. Swapping only the bucket increased
the maximum to 3,870,720, still below threshold. Racing for tokens increases
skew. These samples cannot isolate the sole cause of the original failure.
FIFO controls lab scheduling. A real sender can prioritize one link.

## 2026-12-19 · Registry results under concurrent load

[Per-receiver rates and allocations](sybil/registry-runs.json) from three
`python -m pytest -qs tests/v32` runs and one isolated run of
`tests/v32/test_pocc_multiprocess.py`. Each run shared one measured
window across three reporting modes. All twelve allocations agreed.
A, B1 and B2 received one unit each. C1–C4 and D1–D3 received zero.
The physical C rate was 8,000,305.67 bit/s in all four windows.
The sums of C medians ranged from 7,992,114 to 8,001,944 bit/s.

The middle suite failed on stale Heal digests and a k18 read across EOF.
The affected tests passed after the fixes. The final suite passed 395 tests.
The checkout changed during testing. The revision marks the start of
each run. Repository-wide regression and WAN checks remain open.
