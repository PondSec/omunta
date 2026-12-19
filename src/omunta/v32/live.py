"""Genesis-bound AQ7 resizing for the cooperative registry (Q7-003a)."""
from ..core.codec import require
from ..core.quorum import AQ7, Geometry
from .controller import Policy

POLICY = Policy()


def layout(n):
    """Match the canonical ordering of the signed devnet declarations."""
    require(type(n) is int and n in POLICY.ladder, "AQ7 size outside the certified ladder")
    return Geometry(tuple((f"r{i}", tuple(sorted(f"r{i}-g{j}" for j in range(n))))
                          for i in range(7)), AQ7)


def check_step(old, new):
    require(old.rule == new.rule == AQ7 and old == layout(old.per_region)
            and new == layout(new.per_region), "noncanonical live AQ7 geometry")
    require(abs(POLICY.ladder.index(old.per_region) - POLICY.ladder.index(new.per_region)) == 1,
            "AQ7 transition must use adjacent sizes")
