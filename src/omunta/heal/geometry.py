"""Static check over local failure states. No key transfer, no authority on votes."""


def plan(geo, copies, k, max_withheld):
    if len(copies) != geo.m or len(max_withheld) != geo.m:
        raise ValueError("geometry")
    states = {(0, 0): (0, ())}
    for n, q, c, b in zip(geo.sizes, geo.local, copies, max_withheld):
        if not (type(c) is int and type(b) is int and 0 <= c <= n and 0 <= b <= n):
            raise ValueError("holder count")
        nxt = {}
        for (total, regions), (have, path) in states.items():
            for online in range(n + 1):
                # min intersection of online seats and distinct holders
                readable = int(max(0, online + c - n) > b)
                key = (
                    min(total + online, geo.flat),
                    min(regions + (online >= q), geo.regional),
                )
                nxt[key] = min(
                    nxt.get(key, (9999, ())), (have + readable, path + (online,))
                )
        states = nxt
    have, worst = states[(geo.flat, geo.regional)]
    return dict(pass_check=have >= k, min_available=have, witness_online=worst)
