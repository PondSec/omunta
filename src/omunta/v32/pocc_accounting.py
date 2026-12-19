"""Conservative accounting for the opt-in v32-pocc-strict research profile."""


def supported_bps(reports, k):
    """Lower bound on payload under at most floor((k-1)/2) faulty seats.

    Inputs are the existing k-times extrapolated rates after membership,
    uniqueness and signature checks. A missing report contributes zero.
    Honest seats must count disjoint unicast traffic in one common window.
    """
    if type(k) is not int or not 1 <= k <= 15:
        raise ValueError("invalid assigned seat count")
    quorum = k // 2 + 1
    if not quorum <= len(reports) <= k or any(type(r) is not int or r < 0 for r in reports):
        raise ValueError("invalid reports")
    # Strictly less than half faulty, including for a short even roster.
    ordered = sorted([*reports, *([0] * (k - len(reports)))])
    return sum(ordered[:quorum]) // k


def strict_window_plan(params, downloads, assignments, *, silent=0):
    """Minimum balanced payload per assigned receiver for strict PoCC.

    downloads maps eligible seats to usable bit/s. assignments maps each
    group to (claimed units, actual assigned seats). A necessary load check
    under equal streams and no overhead. Up to silent assigned seats per
    group may receive their share but fail to report it.
    """
    from ..core.params import STRICT_POCC_PROFILES

    if params.profile not in STRICT_POCC_PROFILES or not downloads:
        raise ValueError("strict profile and eligible downloads required")
    if any(type(rate) is not int or rate < 0 for rate in downloads.values()):
        raise ValueError("invalid payload budget")
    seconds = params.pocc_probe_seconds
    k = min(params.pocc_probers, len(downloads))
    majority = k // 2 + 1
    if type(silent) is not int or not 0 <= silent <= k - majority:
        raise ValueError("insufficient reports for a majority")
    contributing = majority - silent  # missing reports occupy the lowest slots
    load = dict.fromkeys(downloads, 0)
    for units, seats in assignments.values():
        if type(units) is not int or units < 1:
            raise ValueError("positive unit count required")
        if len(seats) != k or len(set(seats)) != k or not set(seats) <= downloads.keys():
            raise ValueError("invalid assigned roster")
        # Each seat reports k times its own floored bit/s. The smallest
        # majority must cover the claim without any tolerance.
        rate = (units * params.pocc_b0_bps + contributing - 1) // contributing
        for seat in seats:
            load[seat] += (rate * seconds + 7) // 8
    excess = {seat: size - downloads[seat] * seconds // 8 for seat, size in load.items()}
    return {"bytes": load, "overload_bytes": {s: n for s, n in excess.items() if n > 0}}
