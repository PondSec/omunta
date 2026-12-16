"""Convert the rows of a *stopped* node's ledger between canonical and compact form.

Only ever run on a closed database or an isolated copy. The tool refuses a
database that has a WAL with frames or that another process holds open in
write mode, and it never touches signer.sqlite3 (signer state is never
migrated, copied or rolled back).

Every row is converted in its own short transaction, so an interruption
leaves a database with a mix of both forms, which the node reads normally.
Before/after manifests (SHA3-256 over the exact canonical bytes of every row)
prove that no signed byte changed.

    python tools/v22/migrate_storage.py manifest ledger.sqlite3
    python tools/v22/migrate_storage.py compact  ledger.sqlite3 [--limit N]
    python tools/v22/migrate_storage.py legacy   ledger.sqlite3      # rollback
"""
import argparse
import hashlib
import json
import os
import sqlite3
import sys

from omunta import storage as S

TABLES = {"registry": ("step", "record"), "coin_decisions": ("coin", "record"), "evidence": ("id", "proof"),
          "conflicts": ("id", "detail"), "deliveries": ("rowid", "receipt"), "observed_votes": ("id", "vote"),
          "registry_service": ("rowid", "vote"), "pending_inputs": ("rowid", "data")}


def connect(path):
    if os.path.basename(path).startswith("signer"):
        raise SystemExit("refusing to touch a signer journal")
    wal = path + "-wal"
    if os.path.exists(wal) and os.path.getsize(wal) > 0:
        raise SystemExit("database has an active WAL; stop the node (or checkpoint a copy) first")
    db = sqlite3.connect(path, isolation_level=None, timeout=0.1)
    db.execute("PRAGMA journal_mode=DELETE")   # exclusive single-writer mode for the migration
    db.execute("BEGIN EXCLUSIVE")
    db.execute("COMMIT")
    return db


def tables(db):
    have = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return [(t, *TABLES[t]) for t in TABLES if t in have]


def manifest(db):
    out = {}
    for table, key, col in tables(db):
        h, n, stored = hashlib.sha3_256(), 0, 0
        for k, blob in db.execute(f"SELECT {key}, {col} FROM {table} ORDER BY {key}"):
            raw = S.unpack(blob)
            h.update(repr(k).encode() + b"\0" + hashlib.sha3_256(raw).digest())
            n += 1
            stored += len(blob)
        out[table] = {"rows": n, "stored_bytes": stored, "canonical_sha3": h.hexdigest()}
    return out


def convert(db, mode, limit=None):
    done = 0
    for table, key, col in tables(db):
        for k, blob in list(db.execute(f"SELECT {key}, {col} FROM {table}")):
            if limit is not None and done >= limit:
                return done
            raw = S.unpack(blob)
            new = S.pack(raw) if mode == "compact" else raw
            if new != bytes(blob):
                assert S.unpack(new) == raw
                db.execute("BEGIN IMMEDIATE")
                db.execute(f"UPDATE {table} SET {col}=? WHERE {key}=?", (new, k))
                db.execute("COMMIT")
                done += 1
    return done


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("manifest", "compact", "legacy"))
    ap.add_argument("db")
    ap.add_argument("--limit", type=int, help="stop after N rows (interruption test)")
    ap.add_argument("--vacuum", action="store_true", help="return free pages to the file system afterwards")
    a = ap.parse_args(argv)
    if a.mode == "legacy":
        os.environ["OMUNTA_STORAGE"] = "legacy"
    db = connect(a.db)
    before = manifest(db)
    if a.mode == "manifest":
        print(json.dumps(before, indent=1))
        return 0
    changed = convert(db, a.mode, a.limit)
    after = manifest(db)
    same = all(before[t]["canonical_sha3"] == after[t]["canonical_sha3"] and before[t]["rows"] == after[t]["rows"]
               for t in before)
    if a.vacuum:
        db.execute("VACUUM")
    db.execute("PRAGMA journal_mode=WAL")
    db.close()
    print(json.dumps({"changed_rows": changed, "canonical_bytes_unchanged": same, "before": before,
                      "after": after, "file_bytes": os.path.getsize(a.db)}, indent=1))
    return 0 if same else 2


if __name__ == "__main__":
    sys.exit(main())
