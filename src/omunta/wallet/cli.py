"""``omunta wallet …`` – command line wallet (same logic as the local web UI).

The passphrase is read with getpass or from the file named by
``OMUNTA_WALLET_PASSPHRASE_FILE`` (for scripted tests). It is never accepted as a
command line argument, because arguments are visible in process listings.
"""
from __future__ import annotations

import getpass
import json
import os
import sys

from ..core import params as P
from ..core.codec import Reject


def _passphrase(confirm: bool = False) -> str:
    f = os.environ.get("OMUNTA_WALLET_PASSPHRASE_FILE")
    if f:
        with open(f, encoding="utf-8") as fh:
            return fh.read().rstrip("\n")
    p = getpass.getpass("Wallet passphrase: ")
    if confirm and getpass.getpass("Repeat passphrase: ") != p:
        raise SystemExit("passphrases differ")
    return p


def _service(a):
    from .service import WalletService
    fp = a.network or os.environ.get("OMUNTA_GENESIS_FINGERPRINT")
    if not fp:
        raise SystemExit("--network <genesis fingerprint> (or OMUNTA_GENESIS_FINGERPRINT) is required")
    return WalletService(a.wallet, a.api, fp)


def _open(a):
    s = _service(a)
    if not s.exists():
        raise SystemExit(f"no wallet at {a.wallet}; run 'omunta wallet create' first")
    s.unlock(_passphrase())
    return s


def _out(obj):
    print(json.dumps(obj, indent=2, sort_keys=True))


def cmd_create(a):
    s = _service(a)
    if s.exists():
        raise SystemExit(f"{a.wallet} already exists; refusing to overwrite")
    code = s.create(_passphrase(confirm=True))
    w = s.need()
    print("Wallet created. Address:", w.address(0))
    print("\nRECOVERY CODE (write it down offline; whoever has it controls the funds):\n")
    print("  " + code + "\n")


def cmd_restore(a):
    s = _service(a)
    if s.exists():
        raise SystemExit(f"{a.wallet} already exists; refusing to overwrite")
    code = getpass.getpass("Recovery code: ") if not os.environ.get("OMUNTA_RECOVERY_FILE") else \
        open(os.environ["OMUNTA_RECOVERY_FILE"], encoding="utf-8").read().strip()
    s.restore(code, _passphrase(confirm=True))
    print("Wallet restored. Address:", s.need().address(0))


def cmd_address(a):
    s = _open(a)
    w = s.need()
    if a.new:
        w.new_address(a.label or "")
        w.save()
    _out([{k: v for k, v in x.items() if k != "seed"} for x in w.addresses()])


def cmd_balance(a):
    ov = _open(a).overview()
    b = ov["balance"]
    print(f"sync state:          {ov['sync']['sync']}")
    print(f"spendable (verified): {P.fmt(b['spendable'])} OMT in {b['coins']} coins")
    print(f"incoming unverified:  {P.fmt(b['unverified_incoming'])} OMT")
    print(f"pending outgoing:     {P.fmt(b['pending_outgoing'])} OMT")
    if ov["guardian"]:
        g = ov["guardian"]
        print(f"guardian {g['op'][:16]}…: available {P.fmt(g['available'])}, locked {P.fmt(g['locked'])} ({g['status']})")


def cmd_send(a):
    s = _open(a)
    amount = P.parse_amount(a.amount)
    fee = P.parse_amount(a.fee) if a.fee else None
    p = s.plan(amount, fee if fee is not None else 10_000)
    print(f"Sending {P.fmt(amount)} OMT to {a.to} using {len(p['inputs'])} coin(s), change {P.fmt(p['change'])}.")
    if not a.yes and input("Type 'yes' to sign and submit: ").strip() != "yes":
        raise SystemExit("aborted")
    kw = {} if fee is None else {"fee": fee}
    _out(s.send(a.to, amount, memo_text=a.memo, memo_key=a.memo_key, **kw))


def cmd_history(a):
    _out(_open(a).history())


def cmd_tx(a):
    _out(_open(a).tx_detail(a.txid))


def cmd_backup(a):
    s = _open(a)
    print("Encrypted backup written:", s.export_backup(a.output, _passphrase(confirm=True)))


def cmd_link(a):
    s = _open(a)
    s.link_guardian(a.operator)
    print("linked guardian operator", a.operator)


def register(sub):
    w = sub.add_parser("wallet", help="command line wallet").add_subparsers(dest="w", required=True)

    def add(name, fn, help_):
        x = w.add_parser(name, help=help_)
        x.add_argument("--wallet", default=os.path.expanduser("~/.omunta/wallet.json"))
        x.add_argument("--api", default="http://127.0.0.1:8645")
        x.add_argument("--network", help="pinned genesis fingerprint")
        x.set_defaults(fn=lambda a: _run(fn, a))
        return x

    add("create", cmd_create, "create a new encrypted wallet")
    add("restore", cmd_restore, "restore from a recovery code")
    x = add("address", cmd_address, "list (or create) receive addresses")
    x.add_argument("--new", action="store_true")
    x.add_argument("--label")
    add("balance", cmd_balance, "verified balance")
    x = add("send", cmd_send, "send a payment")
    x.add_argument("--to", required=True)
    x.add_argument("--amount", required=True, help="in OMT, up to 8 decimals")
    x.add_argument("--fee")
    x.add_argument("--memo")
    x.add_argument("--memo-key", help="recipient's ML-KEM-768 public key (hex)")
    x.add_argument("--yes", action="store_true")
    add("history", cmd_history, "payment history")
    x = add("tx", cmd_tx, "transaction detail")
    x.add_argument("txid")
    x = add("backup", cmd_backup, "export an encrypted backup")
    x.add_argument("--output", required=True)
    x = add("link-guardian", cmd_link, "show a guardian's reserve in this wallet")
    x.add_argument("--operator", required=True)


def _run(fn, a):
    try:
        fn(a)
    except Reject as e:
        print("error:", e, file=sys.stderr)
        raise SystemExit(2)
