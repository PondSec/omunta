from copy import deepcopy

import pytest

from epoch_lab import CHAIN, Lab, payout_of, seed_of
from omunta.core import coins, pq
from omunta.core.codec import H, Reject, encode
from omunta.v32 import decision_batch as batch
from omunta.v32.epochs import Node


def sign(cfg, message):
    return sorted([s, pq.sign(seed_of(h), message)]
                  for s, h in zip(cfg.view.geometry.seats, cfg.holders, strict=True))


@pytest.mark.parametrize("n", [4, 44])
def test_certified_projection(n):
    cfg = Lab(n0=n, max_candidates_per_region=n).genesis
    ctx = CHAIN, cfg, 7, H(["head"])
    rows = sorted([H(["coin", i]), H(["tx", i])] for i in range(8))
    cert = sign(cfg, batch.statement(*ctx, rows))
    assert batch.verify(*ctx, rows, cert) == tuple(map(tuple, rows))
    before = 0
    for row in rows:
        single = sign(cfg, batch.statement(*ctx, [row]))
        assert batch.verify(*ctx, [row], single) == (tuple(row),)
        before += len(encode([[row], single]))
    after = len(encode([rows, cert]))
    print(cfg.view.geometry.n, before, after)
    assert after * 7 < before
    for bad in (rows[:-1], rows[::-1], rows + rows[-1:], [], rows * 513,
                [[rows[0][0], H(["changed"])]] + rows[1:]):
        with pytest.raises(Reject):
            batch.verify(*ctx, bad, cert)
    for wrong in ((H(["other"]), cfg, 7, ctx[3]), (CHAIN, cfg, 8, ctx[3]),
                  (CHAIN, cfg, 7, H(["fork"]))):
        with pytest.raises(Reject):
            batch.verify(*wrong, rows, cert)
    for bad in (cert[:1], cert + cert[:1], cert[:-1] + [[cert[-1][0], cert[0][1]]]):
        with pytest.raises(Reject):
            batch.verify(*ctx, rows, bad)


def test_manifest_matches_finalized_multi_input_payment(tmp_path, monkeypatch):
    monkeypatch.setattr(batch, "MAX_DECISIONS", 1)
    lab = Lab(max_candidates_per_region=4, workdir=str(tmp_path))
    lab.step()
    lab.step()
    node = lab.node
    holder, recipient = node.cfg.holders[:2]
    owner = payout_of(holder)
    inputs = sorted((coin for coin in node.state["utxo"].values() if coin["owner"] == owner),
                    key=lambda coin: coin["id"])
    assert len(inputs) == 2
    amount = sum(coin["amount"] for coin in inputs) - 1000
    tx = coins.make_tx(CHAIN, inputs, [{"owner": payout_of(recipient), "amount": amount, "memo": None}],
                       1000, "ab" * 16)
    tx = coins.sign_tx(tx, {owner: seed_of("payout:" + holder)})
    before, empty = batch.finalized_manifest(node)
    assert empty == []
    assert batch.verify_manifest(CHAIN, node.cfg, node.height, node.head, empty, sign(node.cfg, before)) == ()

    lab.step([tx])
    message, batches = batch.finalized_manifest(node)
    ctx = (CHAIN, node.cfg, node.height, node.head)
    signatures = sign(node.cfg, message)
    expected = tuple((coin["id"], coins.tx_id(tx)) for coin in inputs)
    assert batch.verify_manifest(*ctx, batches, signatures) == expected

    for bad in ([], batches[:-1], batches[1:], batches[::-1], batches + batches[-1:],
                batches[:1] + [[[batches[1][0][0], H(["foreign transaction"])]]]):
        with pytest.raises(Reject):
            batch.verify_manifest(*ctx, bad, signatures)
    with pytest.raises(Reject):
        batch.verify_manifest(*ctx, batches, signatures[:1])

    lab.step()
    with pytest.raises(Reject):
        batch.verify_manifest(CHAIN, node.cfg, node.height, node.head, batches, signatures)


def test_manifest_verifies_payment_bodies_and_dependencies(tmp_path):
    lab = Lab(max_candidates_per_region=4, workdir=str(tmp_path))
    lab.step()
    node = lab.node
    payer, recipient = node.cfg.holders[:2]
    owner = payout_of(payer)
    claim = next(coin for coin in node.state["utxo"].values() if coin["owner"] == owner)
    first = coins.make_tx(CHAIN, [claim],
                          [{"owner": payout_of(recipient), "amount": claim["amount"] - 1000, "memo": None}],
                          1000, "ab" * 16)
    first = coins.sign_tx(first, {owner: seed_of("payout:" + payer)})
    output, = coins.output_coins(first)
    second = coins.make_tx(CHAIN, [output], [{"owner": owner, "amount": output["amount"] - 1000, "memo": None}],
                           1000, "cd" * 16)
    second = coins.sign_tx(second, {output["owner"]: seed_of("payout:" + recipient)})
    lab.step([first, second])
    message, batches = batch.finalized_manifest(node)
    evidence = (CHAIN, node.cfg, node.height, node.head, batches, sign(node.cfg, message))
    claims = {claim["id"]: claim}
    expected = tuple(sorted(((claim["id"], coins.tx_id(first)), (output["id"], coins.tx_id(second)))))
    assert batch.verify_payments(*evidence, [first, second], claims) == expected

    with pytest.raises(Reject, match="payment count"):
        batch.verify_payments(*evidence, [first], claims)
    with pytest.raises(Reject, match="payment inputs differ"):
        batch.verify_payments(*evidence, [first, first], claims)
    with pytest.raises(Reject, match="no matching certified origin"):
        batch.verify_payments(*evidence, [second, first], claims)
    with pytest.raises(Reject, match="no matching certified origin"):
        batch.verify_payments(*evidence, [first, second], {claim["id"]: dict(claim, amount=claim["amount"] + 1)})

    invalid = dict(first, sigs=second["sigs"])
    with pytest.raises(Reject, match="public key"):
        batch.verify_payments(*evidence, [invalid, second], claims)

    refund_coin = coins.refund_coin(coins.tx_id(first), claim)
    refund_spend = coins.sign_tx(dict(first, inputs=[refund_coin]), {owner: seed_of("payout:" + payer)})
    refund_batches = [[[refund_coin["id"], coins.tx_id(refund_spend)]]]
    ctx = (CHAIN, node.cfg, node.height, node.head)
    refund_sig = sign(node.cfg, batch.manifest_statement(*ctx, refund_batches))
    with pytest.raises(Reject, match="refund input"):
        batch.verify_payments(*ctx, refund_batches, refund_sig, [refund_spend], claims)


def test_restore_certified_checkpoint_with_spent_payout(tmp_path):
    lab = Lab(max_candidates_per_region=4, workdir=str(tmp_path))
    lab.step()
    node = lab.node
    payer, recipient = node.cfg.holders[:2]
    owner = payout_of(payer)
    claim = next(coin for coin in node.state["utxo"].values() if coin["owner"] == owner)
    tx = coins.make_tx(CHAIN, [claim],
                       [{"owner": payout_of(recipient), "amount": claim["amount"] - 200, "memo": None}],
                       200, "42" * 16)
    tx = coins.sign_tx(tx, {owner: seed_of("payout:" + payer)})
    lab.step([tx])
    checkpoint = batch.finalized_checkpoint(node)
    assert checkpoint["claims"] == [claim]
    assert claim["id"] not in checkpoint["snapshot"]["state"]["utxo"]
    statement = batch.checkpoint_statement(checkpoint["snapshot"], node.cfg, checkpoint["batches"], checkpoint["claims"])
    certificate = sign(node.cfg, statement)
    ctx = (CHAIN, lab.genesis, lab.policy, payout_of)
    path = tmp_path / "restored.sqlite"
    restored = batch.restore_checkpoint(*ctx, checkpoint, certificate, db_path=path)
    assert restored.snapshot() == node.snapshot()
    original = path.read_bytes()
    with pytest.raises(FileExistsError):
        batch.restore_checkpoint(*ctx, checkpoint, certificate, db_path=path)
    assert path.read_bytes() == original

    with pytest.raises(Reject, match="another chain"):
        batch.restore_checkpoint(H(["foreign"]), *ctx[1:], checkpoint, certificate)
    bad = deepcopy(checkpoint)
    unspent = next(iter(bad["snapshot"]["state"]["utxo"].values()))
    unspent["owner"] = H(["foreign owner"])
    rejected = tmp_path / "rejected.sqlite"
    with pytest.raises(Reject, match="invalid signature"):
        batch.restore_checkpoint(*ctx, bad, certificate, db_path=rejected)
    assert not rejected.exists()
    bad = deepcopy(checkpoint)
    bad["claims"][0] = dict(claim, amount=claim["amount"] + 1)
    with pytest.raises(Reject, match="invalid signature"):
        batch.restore_checkpoint(*ctx, bad, certificate)
    bad_statement = batch.checkpoint_statement(bad["snapshot"], node.cfg, bad["batches"], bad["claims"])
    with pytest.raises(Reject, match="certified origin"):
        batch.restore_checkpoint(*ctx, bad, sign(node.cfg, bad_statement))

    output, = coins.output_coins(tx)
    successor = coins.make_tx(CHAIN, [output], [{"owner": owner, "amount": output["amount"], "memo": None}],
                              0, "43" * 16)
    successor = coins.sign_tx(successor, {output["owner"]: seed_of("payout:" + recipient)})
    next_block, cert = lab.step([successor])
    restored.accept_block(next_block, cert)
    assert restored.snapshot() == node.snapshot()
    restored.db.close()
    reopened = Node(*ctx, db_path=path)
    try:
        assert reopened.snapshot() == node.snapshot()
        assert batch.finalized_checkpoint(reopened) == batch.finalized_checkpoint(node)
    finally:
        reopened.db.close()
