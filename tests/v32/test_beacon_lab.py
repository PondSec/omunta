"""POCC-002e: independently check the actual group family."""
from itertools import combinations

from omunta.v32.beacon_lab import F, GROUPS, N


def test_every_fault_set_leaves_a_private_group_and_a_recovery_holder():
    assert len(set(GROUPS)) == len(GROUPS) == 136
    assert all(len(set(g)) == F + 1 and set(g) <= set(range(N)) for g in GROUPS)
    # A bit is set iff the group avoids this seat. Smaller sets extend to seven.
    avoid = [sum(1 << i for i, g in enumerate(GROUPS) if seat not in g) for seat in range(N)]
    checked = 0
    for a, b, c, d, e, f, g in combinations(avoid, F):
        assert a & b & c & d & e & f & g
        checked += 1
    assert checked == 1_184_040


def test_no_seven_seat_hitting_set_smt():
    import pytest
    z3 = pytest.importorskip("z3")

    bad = [z3.Bool(f"fault_{i}") for i in range(N)]
    solver = z3.Solver()
    solver.add(z3.PbLe([(v, 1) for v in bad], F))
    solver.add(*(z3.Or(*(bad[i] for i in group)) for group in GROUPS))
    assert solver.check() == z3.unsat


def test_recovery_from_signed_storage_after_seven_dropouts():
    import secrets
    import pytest
    from omunta.core import pq
    from omunta.core.codec import Reject
    from omunta.v32.beacon_lab import context, freeze, receipt, recover

    keys = [pq.keypair() for _ in range(N)]
    roster = [pub for pub, _ in keys]
    args = ("12" * 32, 7, "34" * 32, roster)
    ctx = context(*args)
    values = {i: secrets.token_hex(32) for i in range(len(GROUPS))}
    stores = [{i: values[i] for i, g in enumerate(GROUPS) if seat in g} for seat in range(N)]
    rows = [receipt(ctx, seat, store, keys[seat][1]) for seat, store in enumerate(stores)]
    frozen = freeze(*args, rows)
    assert len(frozen.commitments) == len(GROUPS)
    assert freeze(*args, reversed(rows)) == frozen
    expected = recover(frozen, values.items())
    assert expected is not None
    for group in GROUPS:
        # Drop the dealer and six more custodians, leaving one for this group.
        remaining = [item for s, store in enumerate(stores) if s not in group[:F]
                     for item in store.items()]
        assert recover(frozen, reversed(remaining)) == expected
    assert recover(frozen, [None, [True, "aa" * 32], [0, "bb" * 32], *values.items()]) == expected
    assert recover(frozen, list(values.items())[1:]) is None
    assert recover(frozen, [item for s in range(N) if s not in GROUPS[0]
                            for item in stores[s].items()]) is None
    with pytest.raises(Reject, match="signature"):
        freeze(args[0], 8, args[2], roster, rows)
    with pytest.raises(Reject, match="duplicate"):
        freeze(*args, rows + rows[:1])
    with pytest.raises(Reject, match="distinct"):
        context(*args[:3], [roster[0]] * N)
    # A split view before the cutoff excludes only the disputed contribution.
    changed = dict(stores[0])
    changed[0] = secrets.token_hex(32)
    disputed = freeze(*args, [receipt(ctx, 0, changed, keys[0][1]), *rows[1:]])
    assert dict(disputed.commitments).keys() == set(values) - {0}
    assert recover(disputed, values.items()) != expected


def test_cutoff_censorship_and_precommit_abort_are_different_from_withholding():
    import secrets
    from omunta.core import pq
    from omunta.v32.beacon_lab import context, exposure_witness, freeze, receipt, recover

    keys = [pq.keypair() for _ in range(N)]
    args = ("56" * 32, 1, "00" * 32, [k[0] for k in keys])
    ctx = context(*args)
    values = {i: secrets.token_hex(32) for i in range(len(GROUPS))}
    rows = [receipt(ctx, s, {i: values[i] for i, g in enumerate(GROUPS) if s in g}, key)
            for s, (_, key) in enumerate(keys)]
    assert exposure_witness(freeze(*args, rows)) is None
    # All 128 pre-cutoff participation patterns of this coalition. With
    # timely honest delivery every frozen set has a group outside the coalition.
    for mask in range(1 << F):
        frozen = freeze(*args, [row for row in rows if row[0] >= F or mask & (1 << row[0])])
        assert any(min(GROUPS[i]) >= F for i, _ in frozen.commitments)
        assert recover(frozen, values.items()) is not None
    # An arbitrary subset of apparently valid rows is not a finality certificate.
    restricted = freeze(*args, rows[:8])
    witness = exposure_witness(restricted)
    assert witness and all(set(witness).intersection(GROUPS[i]) for i, _ in restricted.commitments)


def test_release_requires_a_bound_quorum_and_private_cover():
    import secrets
    import pytest
    from omunta.core import pq
    from omunta.core.codec import Reject
    from omunta.v32.beacon_lab import certified_freeze, context, cutoff_message, freeze, receipt

    keys = [pq.keypair() for _ in range(N)]
    args = ("78" * 32, 3, "12" * 32, [k[0] for k in keys])
    ctx = context(*args)
    values = {i: secrets.token_hex(32) for i in range(len(GROUPS))}
    rows = [receipt(ctx, s, {i: values[i] for i, g in enumerate(GROUPS) if s in g}, key)
            for s, (_, key) in enumerate(keys)]

    def certify(candidate):
        message = cutoff_message(freeze(*args, candidate))
        return [(s, pq.sign(key, message)) for s, (_, key) in enumerate(keys)]

    signatures = certify(rows)
    expected = freeze(*args, rows)
    assert certified_freeze(*args, rows, signatures[F:]) == expected
    assert certified_freeze(*args, rows, signatures[:-F]) == expected
    with pytest.raises(Reject, match="quorum"):
        certified_freeze(*args, rows, signatures[:18])
    with pytest.raises(Reject, match="signer"):
        certified_freeze(*args, rows, signatures + signatures[:1])
    with pytest.raises(Reject, match="signature"):
        certified_freeze(*args, rows[:8], signatures)
    # Even unanimous signatures cannot bypass missing privacy coverage.
    with pytest.raises(Reject, match="private cover"):
        certified_freeze(*args, rows[:8], certify(rows[:8]))


def test_two_conflicting_certificates_need_more_than_seven_double_signers():
    import pytest
    z3 = pytest.importorskip("z3")
    from omunta.core import aq7

    left, right, both, neither = z3.Ints("left_only right_only both neither")
    solver = z3.Solver()
    solver.add(left >= 0, right >= 0, both >= 0, neither >= 0)
    solver.add(left + right + both + neither == N)
    solver.add(left + both >= aq7.params(4).T, right + both >= aq7.params(4).T)
    solver.add(both <= F)
    assert solver.check() == z3.unsat
