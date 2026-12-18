# PAY-001g · v32-service-rotation

*English version of [PROTOCOL.md](PROTOCOL.md). If the two differ, the German file is the reference.*

An isolated research profile, explicitly selected via the genesis, based on v26-decentralized with a dual
quorum. The genesis must not overfill the active pool. No change to the money supply or the task budgets.

After settlement and removal of inactive members, exactly one member is admitted in every certified round
divisible by the admission interval I, provided the FIFO is not empty. If the pool is full, the member with
the smallest pair (last admission, operator ID) moves to the end of the FIFO. Its new expiry is the round of
the latest re-entry. The queue does not grow through this swap. Accounts and miss streaks are preserved.

For an accepted registration after round r with q entries ahead of it, the latest admission is
I · (⌊r/I⌋ + q + 1). An earlier expiry is rejected. At every admission date until then the number of
predecessors drops by at least one or the operator is admitted. Later registrations and returners queue
behind. This assumes continuous certified rounds and no voluntary exit. With a full queue or too short a
maximum validity the registration itself can fail. No guarantee of a payment, a first task or an admission
in real time follows. Rotation by rounds deliberately differs from the task-based simulation, so that the
admission deadline stays verifiable.

Reproduction with `python -m pytest -q tests/v32/test_pool_rotation.py`. The independent settlement checks
accounts, membership, FIFO and miss streaks. A run with 48 certified rounds with a full pool checks the
actual custody fragments and delivery receipts with operator and guardian signatures. With two active places
and two tasks per round the two newcomers are admitted after two and four rounds. Their first payment
follows three and five rounds after registration respectively. Over the measurement period the four
participants receive 24 paid tasks each. The measurement uses complete deliveries in an isolated lab.

With one task and two active places the first payment in the test follows one to two rounds after admission.
Of twelve tasks per operator one delivery is deliberately skipped. This task stays unpaid. The next
successful delivery resets the miss streak.

With an admission interval of three rounds, nine skipped slots and three failed deliveries the newcomers are
admitted after three and six certified rounds. In the second 48-round scenario the four operators receive 8,
12, 12 and 16 tasks. With an odd interval the change in the active set, sorted by identifier, repeatedly
falls on the same position in the allocation cycle. The admission deadline is preserved. The uneven task
count is being worked on under PAY-001d.

The comparison with `5b70f2c` covers three parameter sets each for the seven previous cooperative profiles.
The sets vary round duration, task count and guardian weight.
