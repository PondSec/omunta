"""Read-only certified work for local PoCC operators."""
from ..ocgp.pocc import prober_seats
from ..research.space_tickets import plot_id


def work(reg, cid):
    s, p, cfg = reg.s, reg.params, reg.config()
    book = s["ocgp"]["pocc"]
    ticket = book["tickets"].get(cid)
    row = {
        "chain": reg.chain, "config": cfg.digest, "head": s["head"], "round": s["rounds"],
        "profile": p.profile, "cred": cid, "epoch": book["epoch"], "beacon": book["beacon"],
        "randomness": book["rand"]["status"], "challenges": p.pocc_challenges,
        "min_proofs": p.pocc_min_proofs, "min_k": p.pocc_min_k,
        "window_seconds": p.pocc_probe_seconds, "lead_seconds": p.pocc_probe_lead_seconds,
        "ticket": ticket, "units": reg.ocgp.pocc.units_now(s, cid),
        "pending": [], "members": [], "probers": {}, "deadline_round": None,
        "group_reported": False,
    }
    seat = s["ops"][cid]["seat"]
    rd, e = book["rand"], book["epoch"]
    row["guardian_seat"] = seat
    row["guardian_key"] = cfg.key_of.get(seat)
    row["can_commit"] = (seat in cfg.eligible and rd["barred"].get(seat, -1) < e
                         and seat not in rd["commits"].get(str(e + 2), {}))
    row["reveal_open"] = (book["opened"] is not None and
                          s["rounds"] - book["opened"] < max(1, p.pocc_epoch_rounds // 2))
    row["reveal_commitments"] = {key: value for key, value in rd["commits"].get(str(e + 1), {}).items()
                                 if key not in rd["reveals"].get(str(e + 1), {})}
    if not ticket or not book["beacon"] or ticket["since"] > book["epoch"]:
        return row
    group = ticket["group"]
    row["deadline_round"] = book["opened"] + p.pocc_response_rounds
    row["pending"] = [i for i, _ in ticket["plots"]
                      if plot_id(ticket["pub"], i).hex() not in book["cur"]["plots"]]
    row["members"] = reg.ocgp.pocc.group_members(book, group)
    row["group_reported"] = group in book["cur"]["groups"]
    if cfg.eligible:
        seats = prober_seats(reg.chain, book["rand"]["value"], group, cfg.eligible, p.pocc_probers)
        row["probers"] = {seat: cfg.key_of[seat] for seat in seats}
    return row
