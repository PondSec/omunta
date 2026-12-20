"""Wallet application logic shared by the CLI and the local web UI.

Trust boundary: this process (on the user's machine) holds the decrypted
master secret only while unlocked; the node it talks to receives signed
transactions, never keys.
"""
from __future__ import annotations

import os
import threading
import time

from ..core import coins as C, memo as MEMO, params as P, pq
from ..core.codec import Reject, require
from . import address
from .store import Wallet, parse_recovery
from .verify import Verifier

DEFAULT_FEE = 10_000      # 0.0001 OMT


class WalletService:
    def __init__(self, path: str, node_url: str, fingerprint: str, data_dir: str | None = None):
        self.path = path
        self.fingerprint = fingerprint
        self.verifier = Verifier(data_dir or (path + ".verified"), node_url, fingerprint)
        self.wallet: Wallet | None = None
        self.mu = threading.RLock()
        self.unlocked_at = 0.0

    # ------------------------------------------------------------ lifecycle
    def exists(self) -> bool:
        return os.path.exists(self.path)

    def create(self, passphrase: str) -> str:
        with self.mu:
            self.wallet = Wallet.create(self.path, passphrase, self.fingerprint)
            self.unlocked_at = time.time()
            return self.wallet.recovery()

    def restore(self, code: str, passphrase: str) -> None:
        with self.mu:
            master = parse_recovery(code)
            self.wallet = Wallet.create(self.path, passphrase, self.fingerprint, master=master)
            self.wallet.data["next_index"] = 0
            for i in range(5):           # restore the first five addresses
                self.wallet.new_address("Restored" if i else "Main")
            self.wallet.save()

    def unlock(self, passphrase: str) -> None:
        with self.mu:
            w = Wallet.open(self.path, passphrase)
            require(w.data["network"] == self.fingerprint, "wallet belongs to another network")
            self.wallet = w
            self.unlocked_at = time.time()

    def lock(self) -> None:
        with self.mu:
            self.wallet = None

    def need(self) -> Wallet:
        require(self.wallet is not None, "wallet is locked")
        return self.wallet

    # ------------------------------------------------------------- reading
    def balance_preview(self):
        """Display only. Never use a previous observation for coin selection."""
        with self.mu:
            return self.need().read_preview()

    def _remember_balance(self, w, st, rows):
        if st["sync"] not in ("synchronized", "verified-but-possibly-stale"):
            return None
        if any(r["state"] not in ("unspent-per-node", "stale-node-data", "spent-final",
                                  "refunded", "spending-in-flight") or r["origin"] != "verified"
               for r in rows):
            return w.read_preview()
        amount = sum(r["coin"]["amount"] for r in rows
                     if r["state"] in ("unspent-per-node", "stale-node-data"))
        old = w.read_preview()
        if old and old["step"] > st["verified_step"]:
            return None
        if old and old["step"] == st["verified_step"] and old["amount"] == amount:
            return old
        preview = {"amount": amount, "step": st["verified_step"], "observed": int(time.time())}
        try:
            w.write_preview(preview)
        except OSError:
            pass  # An optional cache must never prevent access to the wallet.
        return preview

    def overview(self) -> dict:
        with self.mu:
            w = self.need()
            st = self.verifier.sync()
            led = self.verifier.ledger
            addrs = w.addresses()
            rows = self.verifier.coins_of([a["key_id"] for a in addrs]) if led else []
            st = self.verifier.state()
            preview = self._remember_balance(w, st, rows)
            spendable = [r for r in rows if r["origin"] == "verified" and r["state"] == "unspent-per-node"]
            unverified = [r for r in rows if r["origin"] != "verified" and r["state"] == "unspent-per-node"]
            pending = []
            for tid, item in w.data["sent"].items():
                try:
                    t = self.verifier._verified_tx(tid)
                    status = "finalized" if t["final"] else "failed-refunded" if t["failed"] else "pending"
                except Exception:
                    status = "pending"
                if status == "pending":
                    pending.append({"txid": tid, "amount": sum(o["amount"] for o in item["tx"]["outputs"]
                                                               if o["owner"] not in w.seeds_by_owner()),
                                    "time": item["time"]})
            return {
                "sync": st, "addresses": addrs, "preview": preview,
                "balance": {"spendable": sum(r["coin"]["amount"] for r in spendable),
                            "unverified_incoming": sum(r["coin"]["amount"] for r in unverified),
                            "pending_outgoing": sum(p["amount"] for p in pending),
                            "largest_coin": max([r["coin"]["amount"] for r in spendable], default=0),
                            "coins": len(spendable)},
                "coins": rows, "pending": pending, "guardian": self.guardian_view(),
                "network": None if not led else {"issued": led.reg.s["issued"], "rounds": led.reg.s["rounds"],
                                                 "current_reward": P.reward(max(0, led.reg.s["last_slot"] + 1)),
                                                 "version": led.reg.s["version"], "pool": led.reg.s["pool"],
                                                 "accelerated": led.params.accelerated},
                "max_inputs": C.MAX_INPUTS,
            }

    def guardian_view(self):
        w = self.need()
        op = w.data.get("guardian_op")
        led = self.verifier.ledger
        if not op or led is None or op not in led.reg.s["ops"]:
            return None
        o = led.reg.s["ops"][op]
        from ..core.custody import qualification
        return {"qualification": qualification(o, led.reg.s["rounds"]) if "assigned" in o else None,
                "op": op, "seat": o["seat"], "status": o["status"], "available": o["available"],
                "role": "guardian" if o["status"] == "active" else "full-node",
                "reward_policy": led.reg.summary().get("reward_policy"),
                "audit_payable_atoms": 0,
                "locked": o["locked"], "minted": o["minted"], "fees": o["fees"], "recycled": o["recycled"],
                "penalty": o["penalty"], "claimed": o["claimed"],
                "releases": sorted([int(k), v] for k, v in o["maturities"].items())[:12],
                "current_round": led.reg.s["rounds"], "verified": True}

    def link_guardian(self, op: str) -> None:
        w = self.need()
        w.data["guardian_op"] = op
        w.save()

    def history(self) -> list:
        w = self.need()
        self.verifier.sync()
        rows = []
        mine = w.seeds_by_owner()
        for tid, item in w.data["sent"].items():
            tx = item["tx"]
            try:
                t = self.verifier._verified_tx(tid)
                status = "finalized" if t["final"] else "failed-refunded" if t["failed"] else "pending"
            except Exception:
                status = "pending"
            rows.append({"direction": "out", "txid": tid, "time": item["time"], "status": status, "fee": tx["fee"],
                         "amount": sum(o["amount"] for o in tx["outputs"] if o["owner"] not in mine),
                         "change": sum(o["amount"] for o in tx["outputs"] if o["owner"] in mine)})
        led = self.verifier.ledger
        if led is not None:
            for r in self.verifier.coins_of(list(mine)):
                o = r["coin"]["origin"]
                kind = next(iter(o))
                if kind == "tx" and o["tx"]["txid"] in w.data["sent"]:
                    continue     # change of our own payment
                rows.append({"direction": "in", "coin": r["coin"]["id"], "amount": r["coin"]["amount"],
                             "origin": kind, "status": "finalized" if r["origin"] == "verified" else "unverified",
                             "txid": o.get("tx", {}).get("txid") or o.get("refund", {}).get("txid"),
                             "spend_state": r["state"]})
        return rows

    def tx_detail(self, tid: str) -> dict:
        self.verifier.sync()
        info = self.verifier.client.get(f"/v1/tx/{tid}")
        try:
            t = self.verifier._verified_tx(tid)
            verified = "finalized (certificates verified locally)" if t["final"] else \
                "failed, inputs refunded (verified)" if t["failed"] else "pending (no complete certificate set yet)"
        except Exception as e:
            verified = f"not verifiable: {e}"
        return {"txid": tid, "tx": info.get("tx"), "server_status": info.get("status"), "wallet_status": verified,
                "outputs": info.get("outputs"), "fee_absorbed": info.get("fee_absorbed")}

    # ---------------------------------------------------------------- send
    def plan(self, amount: int, fee: int) -> dict:
        ov = self.overview()
        spendable = sorted((r["coin"] for r in ov["coins"]
                            if r["origin"] == "verified" and r["state"] == "unspent-per-node"),
                           key=lambda c: -c["amount"])
        chosen, total = [], 0
        for c in spendable:
            if total >= amount + fee or len(chosen) == C.MAX_INPUTS:
                break
            chosen.append(c)
            total += c["amount"]
        require(total >= amount + fee, f"insufficient verified funds in at most {C.MAX_INPUTS} coins "
                                       f"(atomic multi-input limit)")
        return {"inputs": chosen, "total": total, "change": total - amount - fee}

    def send(self, to: str, amount: int, fee: int = DEFAULT_FEE, memo_text: str | None = None,
             memo_key: str | None = None) -> dict:
        with self.mu:
            w = self.need()
            require(type(amount) is int and amount > 0 and type(fee) is int and fee >= 0, "amount/fee")
            dest = address.parse(to)
            p = self.plan(amount, fee)
            memo = None
            if memo_text:
                require(memo_key, "a memo needs the recipient's ML-KEM public key")
                memo = MEMO.seal(memo_key, memo_text)
            outs = [{"owner": dest, "amount": amount, "memo": memo}]
            if p["change"]:
                outs.append({"owner": w.key_id(0), "amount": p["change"], "memo": None})
            tx = C.make_tx(self.fingerprint, p["inputs"], outs, fee, os.urandom(16).hex())
            tx = C.sign_tx(tx, w.seeds_by_owner())
            C.check_tx(tx, self.fingerprint)
            res = self.verifier.client.post("/v1/submit", {"t": "tx", "tx": tx})
            require("error" not in res, f"node rejected the transaction: {res.get('error')}")
            w.remember_sent(res["txid"], tx)
            return {"txid": res["txid"], "inputs": len(p["inputs"]), "change": p["change"], "fee": fee,
                    "status": "pending", "atomic": True}

    def export_backup(self, path: str, passphrase: str) -> str:
        return self.need().export_backup(path, passphrase)
