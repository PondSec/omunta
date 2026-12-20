"""WAN-003: dormant launch-testnet transition. No wall clock or local override."""
LAUNCH = "626d4b8364b810add815398e659ab94516892a5ffa6103d5593d10a52538635b"
ACTIVATION_CUTOFF = None  # Schedule only in a coordinated release before a future cutoff.


def active(chain, params, rounds):
    start = ACTIVATION_CUTOFF
    return (start is not None and chain == LAUNCH and params.profile == "v32-adaptive-q7"
            and params.qualification_min_rounds == 51_840 and start > 0 and rounds >= start
            and (start + params.snapshot_lead) % params.election_interval == 0)


def member_rounds(chain, params, rounds):
    return 288 if active(chain, params, rounds) else params.qualification_min_rounds


def cohort(admitted):
    # Only for the coordinated launch transition. Cohort zero remains the founders.
    return 0 if admitted == 0 else 1 + admitted // 20
