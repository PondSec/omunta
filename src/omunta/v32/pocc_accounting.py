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
