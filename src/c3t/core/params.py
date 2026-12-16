"""Monetary policy and protocol parameters (normative for v0.19).

All amounts are integer *atoms* (1 C3T = 10^8 atoms). Nothing here can be
changed after genesis; there is no administrative adjustment path.

All parameter profiles are bound into the genesis fingerprint. The original profiles are:

* ``testnet`` – the normative values below. A genesis claiming this profile
  with any other value is rejected.
* ``accelerated-test`` – only *time and horizon* parameters may be shortened
  (round length, reserve/probation/recycling horizons, cooldown, catch-up).
  Reward, halving interval, cap, 54/46 split and recycling cap are identical.
  Wallet and explorer show a permanent warning for such networks.

The v20 and v21 experiments preserve the full lock horizon and use a
105120-round recycle horizon. Their assignment rules are profile-specific.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

from .codec import fields, integer, require
from .rewards import MAX_TASKS, MODELS, WEIGHTS

TICKER = "C3T"
NAME = "C³T Cash"
DECIMALS = 8
ATOMS = 10**DECIMALS
INITIAL_REWARD = 20 * ATOMS
HALVING_INTERVAL = 420_420
ROUND_SECONDS = 300
RESERVE_PERCENT = 46
AVAILABLE_PERCENT = 100 - RESERVE_PERCENT
LOCK_ROUNDS = 51_840
RECYCLE_ROUNDS = 103_680
V20_RECYCLE_ROUNDS = 105_120
PROBATION_ROUNDS = 51_840
RECYCLE_CAP_PER_ROUND = 20 * ATOMS
ROTATION_COOLDOWN = 288
INACTIVITY_ROUNDS = 8_640       # 30 days of certified rounds without service
MAX_CLOCK_SKEW = 20
CATCHUP_WINDOW = 288
MAX_ROUNDS_PER_SLOT = 2
PREMINE = 0
FOUNDER_ALLOCATION = 0
MAX_SUPPLY_ATOMS = 1_681_679_994_534_540
MIN_RESERVE_ATOMS = ATOMS
MATURITY_PERCENT = 80          # candidate must hold 80 % of the nominal reserve
SERVICE_PERCENT = 90           # and have served 90 % of probation rounds
PROFILES = ("testnet", "accelerated-test", "v20-conservative", "v20-experiment", "v20-weighted-experiment", "v21-custody")
REWARD_FIELDS = ("reward_model", "guardian_weight", "guardian_floor_percent", "full_task_limit")


def reward(slot: int) -> int:
    """Emission reward for an emission round with the given slot index."""
    require(integer(slot), "slot")
    shift = slot // HALVING_INTERVAL
    return 0 if shift >= INITIAL_REWARD.bit_length() else INITIAL_REWARD >> shift


def cap() -> int:
    total = HALVING_INTERVAL * sum(INITIAL_REWARD >> k for k in range(INITIAL_REWARD.bit_length()))
    require(total == MAX_SUPPLY_ATOMS, "cap derivation")
    return total


def last_rewarded_slot() -> int:
    return HALVING_INTERVAL * INITIAL_REWARD.bit_length() - 1


def scheduled_between(start: int, end: int) -> int:
    """Exact sum of rewards for slots in [start, end) without per-slot loops."""
    require(integer(start) and integer(end, start), "interval")
    total = 0
    while start < end and reward(start):
        stop = min(end, (start // HALVING_INTERVAL + 1) * HALVING_INTERVAL)
        total += (stop - start) * reward(start)
        start = stop
    return total


def reserve_part(earned_before: int, amount: int) -> int:
    """Locked part of a new credit under cumulative rounding (from v0.18).

    The locked share of all credits ever received by an operator is
    ``floor(cumulative * 46 / 100)``; each credit locks the increment. This
    is exact in the long run and never creates or destroys atoms.
    """
    require(integer(earned_before) and integer(amount), "credit amounts")
    return (earned_before + amount) * RESERVE_PERCENT // 100 - earned_before * RESERVE_PERCENT // 100


def shares(amount: int, rotate: int, seats: int) -> list[int]:
    """Split ``amount`` into ``seats`` integer shares; the remainder atoms
    rotate deterministically with ``rotate`` so no seat is favoured."""
    require(integer(amount) and integer(rotate) and integer(seats, 1, 10_000), "share inputs")
    q, r = divmod(amount, seats)
    return [q + int((i - rotate) % seats < r) for i in range(seats)]


@dataclass(frozen=True)
class Params:
    profile: str = "testnet"
    round_seconds: int = ROUND_SECONDS
    lock_rounds: int = LOCK_ROUNDS
    probation_rounds: int = PROBATION_ROUNDS
    recycle_rounds: int = RECYCLE_ROUNDS
    rotation_cooldown: int = ROTATION_COOLDOWN
    catchup_window: int = CATCHUP_WINDOW
    max_clock_skew: int = MAX_CLOCK_SKEW
    min_reserve: int = MIN_RESERVE_ATOMS
    inactivity_rounds: int = INACTIVITY_ROUNDS
    # fixed in every profile:
    initial_reward: int = INITIAL_REWARD
    halving_interval: int = HALVING_INTERVAL
    reserve_percent: int = RESERVE_PERCENT
    recycle_cap: int = RECYCLE_CAP_PER_ROUND
    max_rounds_per_slot: int = MAX_ROUNDS_PER_SLOT
    max_supply: int = MAX_SUPPLY_ATOMS
    reward_model: str | None = None
    guardian_weight: int | None = None
    guardian_floor_percent: int | None = None
    full_task_limit: int | None = None

    def __post_init__(self):
        require(self.profile in PROFILES, "unknown parameter profile")
        if self.weighted_rewards:
            require(self.reward_model != "weighted-cursor" or self.profile == "v21-custody",
                    "certified cursor requires v21 custody")
            require(self.reward_model in MODELS and type(self.guardian_weight) is int and self.guardian_weight in WEIGHTS
                    and integer(self.guardian_floor_percent, 0, 100)
                    and integer(self.full_task_limit, 1, MAX_TASKS), "experimental reward policy")
        else:
            require(all(getattr(self, field) is None for field in REWARD_FIELDS), "reward policy requires experimental genesis")
        fixed = dict(initial_reward=INITIAL_REWARD, halving_interval=HALVING_INTERVAL,
                     reserve_percent=RESERVE_PERCENT, recycle_cap=RECYCLE_CAP_PER_ROUND,
                     max_rounds_per_slot=MAX_ROUNDS_PER_SLOT, max_supply=MAX_SUPPLY_ATOMS)
        for k, v in fixed.items():
            require(getattr(self, k) == v and type(getattr(self, k)) is int, f"{k} is fixed by the monetary policy")
        if not self.accelerated:
            normative = dict(round_seconds=ROUND_SECONDS, lock_rounds=LOCK_ROUNDS,
                             probation_rounds=PROBATION_ROUNDS, recycle_rounds=RECYCLE_ROUNDS,
                             rotation_cooldown=ROTATION_COOLDOWN, catchup_window=CATCHUP_WINDOW,
                             max_clock_skew=MAX_CLOCK_SKEW, min_reserve=MIN_RESERVE_ATOMS,
                             inactivity_rounds=INACTIVITY_ROUNDS)
            for k, v in normative.items():
                require(getattr(self, k) == v, f"testnet profile requires {k}={v}")
        else:
            require(integer(self.round_seconds, 1, ROUND_SECONDS), "round_seconds")
            experiment = self.profile in ("v20-experiment", "v20-weighted-experiment", "v21-custody")
            if experiment:
                require(self.lock_rounds == LOCK_ROUNDS and self.recycle_rounds == V20_RECYCLE_ROUNDS,
                        "v20 experiment reserve and recycling horizons")
            for k, hi in (("lock_rounds", LOCK_ROUNDS), ("probation_rounds", PROBATION_ROUNDS),
                          ("recycle_rounds", V20_RECYCLE_ROUNDS if experiment else RECYCLE_ROUNDS),
                          ("rotation_cooldown", ROTATION_COOLDOWN),
                          ("catchup_window", CATCHUP_WINDOW), ("inactivity_rounds", INACTIVITY_ROUNDS)):
                require(integer(getattr(self, k), 1, hi), k)
            require(integer(self.max_clock_skew, 0, MAX_CLOCK_SKEW), "max_clock_skew")
            require(integer(self.min_reserve, 1, MIN_RESERVE_ATOMS), "min_reserve")

    def wire(self) -> dict:
        obj = asdict(self)
        return obj if self.weighted_rewards else {k: v for k, v in obj.items() if k not in REWARD_FIELDS}

    @property
    def accelerated(self) -> bool:
        return self.profile in ("accelerated-test", "v20-experiment", "v20-weighted-experiment", "v21-custody")

    @property
    def v20(self) -> bool:
        return self.profile in ("v20-conservative", "v20-experiment", "v20-weighted-experiment", "v21-custody")

    @property
    def weighted_rewards(self) -> bool:
        return self.profile in ("v20-weighted-experiment", "v21-custody")


def parse(w: object) -> Params:
    weighted = type(w) is dict and w.get("profile") in ("v20-weighted-experiment", "v21-custody")
    expected = (f for f in Params.__dataclass_fields__ if weighted or f not in REWARD_FIELDS)
    require(fields(w, " ".join(expected)), "parameter fields")
    return Params(**w)


def accelerated(round_seconds: int = 2, lock_rounds: int = 6, probation_rounds: int = 4,
                recycle_rounds: int = 12, rotation_cooldown: int = 2, catchup_window: int = 4,
                max_clock_skew: int = 1, min_reserve: int = 1,
                inactivity_rounds: int = 20) -> Params:
    return Params(profile="accelerated-test", round_seconds=round_seconds, lock_rounds=lock_rounds,
                  probation_rounds=probation_rounds, recycle_rounds=recycle_rounds,
                  rotation_cooldown=rotation_cooldown, catchup_window=catchup_window,
                  max_clock_skew=max_clock_skew, min_reserve=min_reserve,
                  inactivity_rounds=inactivity_rounds)


def experiment(round_seconds: int = 15) -> Params:
    return Params(profile="v20-experiment", round_seconds=round_seconds, max_clock_skew=1,
                  recycle_rounds=V20_RECYCLE_ROUNDS)


def weighted_experiment(round_seconds=15, *, weight=20, floor=40, tasks=4, model="weighted"):
    return Params(profile="v20-weighted-experiment", round_seconds=round_seconds, max_clock_skew=1,
                  recycle_rounds=V20_RECYCLE_ROUNDS, reward_model=model, guardian_weight=weight,
                  guardian_floor_percent=floor, full_task_limit=tasks)


def fmt(atoms: int) -> str:
    """Exact decimal rendering, no floating point."""
    require(type(atoms) is int, "atoms")
    sign = "-" if atoms < 0 else ""
    q, r = divmod(abs(atoms), ATOMS)
    return f"{sign}{q}.{r:08d}"


def parse_amount(text: str) -> int:
    """Parse a decimal C3T amount exactly (max 8 decimals) into atoms."""
    require(type(text) is str and 0 < len(text) <= 32, "amount")
    t = text.strip()
    require(t and t.isascii() and t.count(".") <= 1 and all(c.isdigit() or c == "." for c in t) and t != ".", "amount syntax")
    whole, _, frac = t.partition(".")
    require(len(frac) <= DECIMALS, "at most 8 decimal places")
    atoms = int(whole or "0") * ATOMS + int((frac + "0" * DECIMALS)[:DECIMALS])
    require(0 < atoms <= MAX_SUPPLY_ATOMS, "amount out of range")
    return atoms
