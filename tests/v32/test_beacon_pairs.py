"""POCC-002g: verify the combinatorial proof against the constructed groups."""
from itertools import combinations
from math import comb

from omunta.v32.beacon_pairs import FAMILIES, PAIRINGS


def test_all_half_edges_once_and_all_four_pair_groups():
    expected = {p for start in (0, 14) for p in combinations(range(start, start + 14), 2)}
    edges = [tuple(sorted(p)) for pairs in PAIRINGS for p in pairs]
    assert len(edges) == len(set(edges)) == 182 and set(edges) == expected
    for pairs, groups in zip(PAIRINGS, FAMILIES, strict=True):
        assert pairs[7:] == tuple((i + 14, j + 14) for i, j in pairs[:7])
        assert sorted(s for pair in pairs for s in pair) == list(range(28))
        assert {frozenset(g) for g in groups} == {
            frozenset(s for pair in four for s in pair) for four in combinations(pairs, 4)
        }
    # Removing seven unavailable seats and an arbitrary seven-seat
    # coalition leaves at least fourteen. Any fourteen induce >=42 edges.
    assert min(comb(a, 2) + comb(14 - a, 2) for a in range(15)) == 42 > 13 * 3


def test_all_fourteen_seat_survivor_sets():
    # Independently enumerate all C(28,14) possibilities. In each half
    # encode each pattern by its counts of intact pairs across 13 rounds.
    # Swapping the two halves preserves all counts.
    for n in range(8):
        def vectors(size):
            for seats in combinations(range(14), size):
                alive = set(seats)
                yield tuple(sum(i in alive and j in alive for i, j in p[:7]) for p in PAIRINGS)

        # Bitsets collect all right halves with at most k intact pairs per round.
        limits = [[0] * 4 for _ in PAIRINGS]
        for j, counts in enumerate(vectors(14 - n)):
            for r, count in enumerate(counts):
                for k in range(count, 4):
                    limits[r][k] |= 1 << j
        for counts in vectors(n):
            missed = (1 << comb(14, n)) - 1
            for r, count in enumerate(counts):
                if count >= 4:
                    missed = 0
                    break
                missed &= limits[r][3 - count]
            assert not missed


def test_seven_early_dropouts_and_signed_cutoff():
    import secrets
    import pytest
    from omunta.core import pq
    from omunta.core.codec import MAX_WIRE, Reject, encode
    from omunta.v32 import beacon_lab as lab, beacon_pairs as model

    keys = [pq.keypair() for _ in range(28)]
    roster = [k for k, _ in keys]
    args = ("12" * 32, 1, "00" * 32, roster)
    early = set(range(0, 14, 2))
    batches, stores, original = [], [], []
    for r, order in enumerate(model.ORDERS):
        ctx = lab.context(*model.instance(*args, r))
        values = {i: secrets.token_hex(32) for i in range(len(lab.GROUPS))}
        original.append(values.items())
        rows, retained = [], {}
        for local, seat in enumerate(order):
            if seat in early:
                continue
            held = {i: values[i] for i, group in enumerate(model.FAMILIES[r])
                    if seat in group and group[0] not in early}
            rows.append(lab.receipt(ctx, local, held, keys[seat][1]))
            retained[seat] = held
        stores.append(retained)
        batches.append(rows)
    sizes = [len(encode(rows)) for rows in batches]
    print("receipt bytes", sum(sizes), "largest batch", max(sizes))
    assert max(sizes) < MAX_WIRE < sum(sizes)
    msg = model.cutoff_message(model.propose(*args, batches))
    votes = [(seat, pq.sign(key, msg)) for seat, (_, key) in enumerate(keys) if seat not in early]
    fixed = model.certified_freeze(*args, batches, votes)
    expected = model.recover(fixed, original)
    assert expected is not None
    assert model.recover(fixed, [[item for held in store.values() for item in held.items()]
                                 for store in stores]) == expected
    assert model.recover(fixed, [[], *original[1:]]) is None
    with pytest.raises(Reject, match="schedule"):
        model.propose(*args, batches[:-1])
    with pytest.raises(Reject, match="signature"):
        model.propose(*args, list(reversed(batches)))
    with pytest.raises(Reject, match="quorum"):
        model.certified_freeze(*args, batches, votes[:18])
    with pytest.raises(Reject, match="signer"):
        model.certified_freeze(*args, batches, votes + votes[:1])


def test_full_capacity_and_eight_early_omissions_with_live_quorum(tmp_path):
    import secrets
    import pytest
    from omunta.core import aq7, pq
    from omunta.core.codec import MAX_WIRE, Reject, encode
    from omunta.v32 import beacon_lab as lab, beacon_pairs as model

    keys = [pq.keypair() for _ in range(28)]
    args = ("34" * 32, 2, "12" * 32, [k[0] for k in keys])
    batches, opened = [], []
    for r, order in enumerate(model.ORDERS):
        ctx = lab.context(*model.instance(*args, r))
        values = {i: secrets.token_hex(32) for i in range(len(lab.GROUPS))}
        opened.append(values)
        batches.append([lab.receipt(ctx, local, {i: values[i] for i, g in enumerate(lab.GROUPS)
                                                if local in g}, keys[seat][1])
                        for local, seat in enumerate(order)])
    sizes = [len(encode(rows)) for rows in batches]
    print("full receipt bytes", sum(sizes), "largest batch", max(sizes))
    assert max(sizes) < MAX_WIRE < sum(sizes)
    full = model.propose(*args, batches)
    msg = model.cutoff_message(full)
    votes = [(seat, pq.sign(key, msg)) for seat, (_, key) in enumerate(keys)]
    fixed = model.certified_freeze(*args, batches, votes)
    expected = model.recover(fixed, [v.items() for v in opened])
    assert expected is not None
    silent = set(model.FAMILIES[0][0][:7])
    remaining = [[(i, value) for i, value in values.items() if set(groups[i]) - silent]
                 for values, groups in zip(opened, model.FAMILIES)]
    assert model.recover(fixed, remaining) == expected

    # Eight withdrawals still leave AQ7 capacity, but the survivors contain
    # a seven-seat coalition intersecting every complete custody group.
    lost = set(range(6, 14))
    assert aq7.accept([4 - sum(s // 4 == r for s in lost) for r in range(7)], 4)
    reduced = [[row for row in rows if order[row[0]] not in lost]
               for rows, order in zip(batches, model.ORDERS)]
    proposal = model.propose(*args, reduced)
    witness = set(model.exposure_witness(proposal))
    assert len(witness) == 7 and witness.isdisjoint(lost)
    assert all(witness.intersection(groups[i])
               for groups, part in zip(model.FAMILIES, proposal.parts) for i, _ in part.commitments)
    # Negative fixture deliberately signs a conflicting, unsafe proposal.
    bad_msg = model.cutoff_message(proposal)
    unsafe = [(s, pq.sign(k, bad_msg)) for s, (_, k) in enumerate(keys) if s not in lost]
    with pytest.raises(Reject, match="private cover"):
        model.certified_freeze(*args, reduced, unsafe)

    from omunta.v32.epochs import Journal

    path = str(tmp_path / "voter.sqlite")
    voter = Journal(path)
    try:
        with pytest.raises(Reject, match="private cover"):
            model.sign_cutoff(*args, reduced, 0, keys[0][1], voter)
        with pytest.raises(Reject, match="wrong voter"):
            model.sign_cutoff(*args, batches, 0, keys[1][1], voter)
        with pytest.raises(Reject, match="pairing context"):
            model.instance("bad", *args[1:], 0)
        _, signature = model.sign_cutoff(*args, batches, 0, keys[0][1], voter)
        assert pq.verify(keys[0][0], msg, signature)
    finally:
        voter.close()
    voter = Journal(path)
    try:
        _, retry = model.sign_cutoff(*args, batches, 0, keys[0][1], voter)
        assert pq.verify(keys[0][0], msg, retry)
        # One missing receipt changes the list but preserves private cover.
        different = [batches[0][:-1], *batches[1:]]
        with pytest.raises(Reject, match="conflicting cutoff"):
            model.sign_cutoff(*args, different, 0, keys[0][1], voter)
    finally:
        voter.close()
