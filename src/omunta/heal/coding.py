"""Research model: seven regional fragments, five systematic. No private keys."""

from functools import reduce
from hashlib import sha3_384


def mul(x, y):
    a = 0
    while y:
        if y & 1:
            a ^= x
        x = (x << 1) ^ (285 if x & 128 else 0)
        y >>= 1
    return a


tab = [bytes(mul(i, j) for j in range(256)) for i in range(256)]
inv = [0] + [tab[i].index(1) for i in range(1, 256)]


def plus(a, b):
    return tuple(x ^ y for x, y in zip(a, b, strict=True))


def scale(a, c):
    return tuple(
        int.from_bytes(
            x.to_bytes((x.bit_length() + 7) // 8, "little").translate(tab[c]), "little"
        )
        for x in a
    )


def A(i, a, mode):
    # GF(256), lambda=i+1. Permutation P_i is its own inverse.
    t = scale(a, i + 1)
    return tuple(t[r ^ (1 << i)] for r in range(128)) if mode == "MSR" else t


def solve(known, mode):
    # x+y=s, A_i x + A_j y=t, (A_i+A_j)^2=(lambda_i^2+lambda_j^2)I
    i, j = sorted(set(range(7)) - known.keys())
    s = reduce(plus, known.values())
    t = reduce(plus, (A(k, z, mode) for k, z in known.items()))
    b = plus(t, A(j, s, mode))
    z = (i + 1) ^ (j + 1)
    x = scale(plus(A(i, b, mode), A(j, b, mode)), inv[mul(z, z)])
    return {i: x, j: plus(s, x)}


def pack(a, w):
    return b"".join(x.to_bytes(w, "little") for x in a)


def unpack(b, w):
    if len(b) % w:
        raise ValueError("length")
    return tuple(int.from_bytes(b[i : i + w], "little") for i in range(0, len(b), w))


def encode(b, mode):
    w = (len(b) + 639) // 640
    parts = unpack(b.ljust(w * 640, b"\0"), w)
    a = {i: parts[i * 128 : i * 128 + 128] for i in range(5)}
    a.update(solve(a, mode))
    return {i: pack(v, w) for i, v in a.items()}


def half(blob, i, w):
    return b"".join(blob[j * w : (j + 1) * w] for j in range(128) if not j & (1 << i))


def digest(b):
    return sha3_384(b).hexdigest()


def manifest(parts, b, mode):
    w = len(parts[0]) // 128
    return dict(
        codec=mode,
        bytes=len(b),
        root=digest(b),
        w=w,
        full=[digest(parts[j]) for j in range(7)],
        halves=(
            {
                str(i): {
                    str(j): digest(half(parts[j], i, w)) for j in range(7) if i != j
                }
                for i in range(7)
            }
            if mode == "MSR"
            else {}
        ),
    )


def verify(m, j, b):
    if digest(b) != m["full"][j] or len(b) != 128 * m["w"]:
        raise ValueError("bad fragment")


def fast(m, i, received):
    if m["codec"] != "MSR" or set(received) != set(range(7)) - {i}:
        raise ValueError("missing helper")
    w = m["w"]
    for j, b in received.items():
        if len(b) != 64 * w or digest(b) != m["halves"][str(i)][str(j)]:
            raise ValueError("bad helper")
    known = {j: unpack(b, w) for j, b in received.items()}
    b = pack(repair_half_rows(i, known), w)
    verify(m, i, b)
    return b


def repair_half_rows(i, known):
    idx = [r for r in range(128) if not r & (1 << i)]
    a = dict.fromkeys(range(128), 0)
    for j, col in known.items():
        for r, v, y in zip(idx, col, scale(col, mul(j + 1, inv[i + 1]))):
            a[r] ^= v
            a[r ^ (1 << j) ^ (1 << i)] ^= y
    return tuple(a.values())


def rebuild(m, available):
    for j, b in available.items():
        verify(m, j, b)
    if len(available) != 5:
        raise ValueError("need five")
    a = {j: unpack(b, m["w"]) for j, b in available.items()}
    made = {j: pack(v, m["w"]) for j, v in solve(a, m["codec"]).items()}
    for j, b in made.items():
        verify(m, j, b)
    return made


def restore(m, available):
    parts = {**available, **rebuild(m, available)}
    b = b"".join(parts[j] for j in range(5))[: m["bytes"]]
    if digest(b) != m["root"]:
        raise ValueError("wrong state")
    return b
