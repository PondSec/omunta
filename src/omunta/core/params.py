"""Monetary policy and protocol parameters (normative for v0.19).

All amounts are integer *atoms* (1 OMT = 10^8 atoms). Nothing here can be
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

TICKER = "OMT"
NAME = "Omunta"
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
AQ7_LIVE_PROFILE = "v32-aq7-live"
AQ7_BATCH_PROFILE = "v32-aq7-delivery-batch"
POCC_PROFILE = "v32-pocc"
STRICT_POCC_PROFILE = "v32-pocc-strict"
UNIT_POCC_PROFILE = "v32-pocc-units"
STRICT_POCC_PROFILES = (STRICT_POCC_PROFILE, UNIT_POCC_PROFILE)
POCC_PROFILES = (POCC_PROFILE, *STRICT_POCC_PROFILES)
PROFILES = ("testnet", "accelerated-test", "v20-conservative", "v20-experiment", "v20-weighted-experiment", "v21-custody",
            "v23-cooperative", "v24-open", "v24-objective", "v25-secure", "v26-decentralized", "v28-q7", "v32-adaptive-q7", "v32-service-rotation", AQ7_LIVE_PROFILE, AQ7_BATCH_PROFILE, *POCC_PROFILES)
# v0.24: cooperative profiles. "v24-open" adds the certified open service pool and
# binding mandate terms; "v24-objective" (experimental) additionally replaces
# discretionary endorsement by objective, capacity-limited admission.
COOP_PROFILES = ("v23-cooperative", "v24-open", "v24-objective", "v25-secure", "v26-decentralized", "v28-q7", "v32-adaptive-q7", "v32-service-rotation", AQ7_LIVE_PROFILE, AQ7_BATCH_PROFILE, *POCC_PROFILES)
V24_PROFILES = ("v24-open", "v24-objective", "v25-secure", "v26-decentralized", "v28-q7", "v32-adaptive-q7", "v32-service-rotation", AQ7_LIVE_PROFILE, AQ7_BATCH_PROFILE, *POCC_PROFILES)
# v0.25: "v25-secure" = v24-open plus exclusive reserve obligations (core/reserve.py).
V25_PROFILES = ("v25-secure", "v26-decentralized", "v28-q7", "v32-adaptive-q7", "v32-service-rotation", AQ7_LIVE_PROFILE, AQ7_BATCH_PROFILE, *POCC_PROFILES)
# v0.26: "v26-decentralized" = v25-secure plus cohort-capped successor selection
# (ocgp/selection.py). Both parameters are genesis-pinned like every other field.
V26_PROFILES = ("v26-decentralized", "v28-q7", "v32-adaptive-q7", "v32-service-rotation", AQ7_LIVE_PROFILE, AQ7_BATCH_PROFILE, POCC_PROFILE, STRICT_POCC_PROFILE)
# v0.28: "v28-q7" = v26-decentralized (same economics, admission, cohort cap and
# election policy) with the Q7 certificate rule for exactly 7 regions x 4 seats
# (core/quorum.py, docs/v028/Q7.md). Only for new private test networks; no
# existing network is migrated. Every other profile keeps the dual floor.
Q7_PROFILES = ("v28-q7",)
# v0.32 research: "v32-adaptive-q7" = v28-q7 economics/admission/cohort cap with
# the adaptive rule aq7 for 7 regions x n seats (n = 4, 8, 12, ...; core/aq7.py,
# docs/v32/ADAPTIVE_Q7.md). Geometry changes only through certified
# reconfiguration (omunta.v32.reconfig). Lab profile, not for public networks.
AQ7_PROFILES = ("v32-adaptive-q7", AQ7_LIVE_PROFILE, AQ7_BATCH_PROFILE, *POCC_PROFILES)
# v0.32 research: "v32-pocc" = v32-adaptive-q7 plus Proof of Continuous Capacity in
# the consensus path (ocgp/pocc.py, docs/v32/aq7/SYBIL_RESISTANCE.md): ticket-bound
# chiapos plots verified by every replica, attested concurrent bandwidth probes,
# qualification only with sustained PoCC units, a per-credential household cap,
# a unit-weighted guardian lottery under the v0.26 cohort cap and a separate
# genesis cohort (ROT-001e). Lab profile, not for public networks.
POCC_FIELDS = ("pocc_epoch_rounds", "pocc_response_rounds", "pocc_probation_epochs", "pocc_availability_permille",
               "pocc_validity_epochs", "pocc_s0_bytes", "pocc_b0_bps", "pocc_min_k", "pocc_challenges",
               "pocc_min_proofs", "pocc_unit_cap", "pocc_probe_seconds", "pocc_probe_lead_seconds",
               "pocc_probe_tolerance_permille", "pocc_genesis_cohort", "pocc_probers",
               "pocc_beacon_min_reveals")
# S0 = one uncompressed k = 32 chiapos plot (0.762 * 32 * 2^32 bytes, about 97.5 GiB):
# 64 GiB cannot hold a single admitted plot (POCC-001). Household cap 10 units,
# about 1 TiB and 50 Mbit/s (v0.31 recommendation 1 to 4 TiB).
POCC_DEFAULTS = dict(pocc_epoch_rounds=288, pocc_response_rounds=1, pocc_probation_epochs=180,
                     pocc_availability_permille=980, pocc_validity_epochs=2, pocc_s0_bytes=int(0.762 * 32 * (1 << 32)),
                     pocc_b0_bps=5_000_000, pocc_min_k=32, pocc_challenges=16, pocc_min_proofs=4, pocc_unit_cap=10,
                     pocc_probe_seconds=20, pocc_probe_lead_seconds=4, pocc_probe_tolerance_permille=30,
                     pocc_genesis_cohort=1, pocc_probers=3, pocc_beacon_min_reveals=1)
V26_FIELDS = ("cohort_rounds", "cohort_seat_cap")
# One admission cohort = 7 days at 300 s rounds; at most one seat per cohort.
V26_DEFAULTS = dict(cohort_rounds=2016, cohort_seat_cap=1)
V26_MAX_COHORT_ROUNDS = 10 * 51_840
V25_FIELDS = ("obligation_rounds", "evidence_window")
# One signing epoch per day at 300 s rounds; proofs for it are accepted for one more day.
V25_DEFAULTS = dict(obligation_rounds=288, evidence_window=288)
V24_FIELDS = ("service_pool_max", "service_queue_max", "service_admit_interval", "service_inactivity",
              "service_registration_window", "transitional_reward_percent")
V24_DEFAULTS = dict(service_pool_max=1024, service_queue_max=256, service_admit_interval=1, service_inactivity=8,
                    service_registration_window=64, transitional_reward_percent=100)
REWARD_FIELDS = ("reward_model", "guardian_weight", "guardian_floor_percent", "full_task_limit")
# v0.23 OCGP research parameters (genesis-pinned, only in the v23-cooperative profile)
OCGP_FIELDS = ("election_interval", "snapshot_lead", "rotation_k", "admissions_per_election",
               "application_ttl", "endorsement_ttl", "qualification_min_tasks", "qualification_percent",
               "qualification_min_rounds", "max_overdue_elections", "checkpoint_max_age")
ELECTION_INTERVAL = 20   # certified emission rounds between regular elections (fixed)
OCGP_DEFAULTS = dict(election_interval=ELECTION_INTERVAL, snapshot_lead=4, rotation_k=1, admissions_per_election=1,
                     application_ttl=40, endorsement_ttl=40, qualification_min_tasks=100,
                     qualification_percent=95, qualification_min_rounds=51_840, max_overdue_elections=2,
                     checkpoint_max_age=8_640)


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
    election_interval: int | None = None
    snapshot_lead: int | None = None
    rotation_k: int | None = None
    admissions_per_election: int | None = None
    application_ttl: int | None = None
    endorsement_ttl: int | None = None
    qualification_min_tasks: int | None = None
    qualification_percent: int | None = None
    qualification_min_rounds: int | None = None
    max_overdue_elections: int | None = None
    checkpoint_max_age: int | None = None
    service_pool_max: int | None = None
    service_queue_max: int | None = None
    service_admit_interval: int | None = None
    service_inactivity: int | None = None
    service_registration_window: int | None = None
    transitional_reward_percent: int | None = None
    obligation_rounds: int | None = None
    evidence_window: int | None = None
    cohort_rounds: int | None = None
    cohort_seat_cap: int | None = None
    pocc_epoch_rounds: int | None = None
    pocc_response_rounds: int | None = None
    pocc_probation_epochs: int | None = None
    pocc_availability_permille: int | None = None
    pocc_validity_epochs: int | None = None
    pocc_s0_bytes: int | None = None
    pocc_b0_bps: int | None = None
    pocc_min_k: int | None = None
    pocc_challenges: int | None = None
    pocc_min_proofs: int | None = None
    pocc_unit_cap: int | None = None
    pocc_probe_seconds: int | None = None
    pocc_probe_lead_seconds: int | None = None
    pocc_probe_tolerance_permille: int | None = None
    pocc_genesis_cohort: int | None = None
    pocc_probers: int | None = None
    pocc_beacon_min_reveals: int | None = None

    def __post_init__(self):
        require(self.profile in PROFILES, "unknown parameter profile")
        if self.weighted_rewards:
            require(self.reward_model not in ("weighted-cursor", "split-cursor") or self.custody,
                    "certified cursor requires v21 custody")
            require(self.reward_model in MODELS and type(self.guardian_weight) is int and self.guardian_weight in WEIGHTS
                    and integer(self.guardian_floor_percent, 0, 100)
                    and integer(self.full_task_limit, 1, MAX_TASKS), "experimental reward policy")
        else:
            require(all(getattr(self, field) is None for field in REWARD_FIELDS), "reward policy requires experimental genesis")
        if self.cooperative:
            require(self.election_interval == ELECTION_INTERVAL, "OCGP election interval is 20 certified rounds")
            require(integer(self.snapshot_lead, 1, ELECTION_INTERVAL - 1), "snapshot lead 1 <= d < 20")
            require(integer(self.rotation_k, 1, 16), "rotation_k")
            require(integer(self.admissions_per_election, 1, 16), "admissions_per_election")
            require(integer(self.application_ttl, 1, 10 * ELECTION_INTERVAL), "application_ttl")
            require(integer(self.endorsement_ttl, 1, 10 * ELECTION_INTERVAL), "endorsement_ttl")
            require(integer(self.qualification_min_tasks, 0, 1_000_000), "qualification_min_tasks")
            require(integer(self.qualification_percent, 0, 100), "qualification_percent")
            require(integer(self.qualification_min_rounds, 0, 10 * PROBATION_ROUNDS), "qualification_min_rounds")
            require(integer(self.max_overdue_elections, 0, 16), "max_overdue_elections")
            require(integer(self.checkpoint_max_age, 1, 10 * INACTIVITY_ROUNDS), "checkpoint_max_age")
        else:
            require(all(getattr(self, field) is None for field in OCGP_FIELDS), "OCGP parameters require v23-cooperative")
        if self.open_service:
            require(integer(self.service_pool_max, 1, 65_536), "service_pool_max")
            require(integer(self.service_queue_max, 1, 4_096), "service_queue_max")
            require(integer(self.service_admit_interval, 1, 10_000), "service_admit_interval")
            require(integer(self.service_inactivity, 1, 10_000), "service_inactivity")
            require(integer(self.service_registration_window, 1, 1_024), "service_registration_window")
            require(integer(self.transitional_reward_percent, 0, 100), "transitional_reward_percent")
        else:
            require(all(getattr(self, field) is None for field in V24_FIELDS), "open service parameters require a v24 profile")
        if self.reserve_obligations:
            require(integer(self.obligation_rounds, 1, LOCK_ROUNDS), "obligation_rounds")
            require(integer(self.evidence_window, 1, LOCK_ROUNDS), "evidence_window")
        else:
            require(all(getattr(self, field) is None for field in V25_FIELDS), "reserve obligations require v25-secure")
        if self.cohort_cap:
            require(integer(self.cohort_rounds, 1, V26_MAX_COHORT_ROUNDS), "cohort_rounds")
            require(integer(self.cohort_seat_cap, 1, 64), "cohort_seat_cap")
        else:
            require(all(getattr(self, field) is None for field in V26_FIELDS), "cohort parameters require v26-decentralized")
        if self.pocc:
            require(integer(self.pocc_epoch_rounds, 2, 10 * PROBATION_ROUNDS)
                    and integer(self.pocc_response_rounds, 1, self.pocc_epoch_rounds), "PoCC epoch/response rounds")
            require(integer(self.pocc_probation_epochs, 1, 10_000) and integer(self.pocc_availability_permille, 0, 1000)
                    and integer(self.pocc_validity_epochs, 1, 1000), "PoCC probation/availability/validity")
            require(integer(self.pocc_s0_bytes, 1) and integer(self.pocc_b0_bps, 1), "PoCC S0/B0")
            require(integer(self.pocc_min_k, 18, 50) and integer(self.pocc_challenges, 1, 64)
                    and integer(self.pocc_min_proofs, 1, 1024), "PoCC proof parameters")
            require(integer(self.pocc_unit_cap, 1, 1024), "PoCC household cap")
            require(integer(self.pocc_probe_seconds, 1, 3600) and integer(self.pocc_probe_lead_seconds, 0, 600)
                    and integer(self.pocc_probe_tolerance_permille, 0, 200), "PoCC probe window")
            if self.profile in STRICT_POCC_PROFILES:
                require(self.pocc_probe_tolerance_permille == 0, "strict PoCC requires zero tolerance")
                require(self.pocc_validity_epochs == 1, "strict PoCC requires latest epoch")
            if self.profile == UNIT_POCC_PROFILE:
                require(self.pocc_unit_cap == 1 and self.rotation_k == 1, "one unit and one regional replacement")
                require(self.pocc_genesis_cohort == 0, "unit elections have no cohorts")
                require(self.pocc_probers == 15, "unit elections require 15 probers")
                require(self.pocc_availability_permille > 0, "positive unit availability")
            require(self.pocc_genesis_cohort in (0, 1) and type(self.pocc_genesis_cohort) is int, "PoCC genesis cohort rule")
            require(integer(self.pocc_probers, 1, 15) and self.pocc_probers % 2 == 1, "PoCC probers per group (odd)")
            require(integer(self.pocc_beacon_min_reveals, 1, 64), "PoCC beacon minimum reveals")
        else:
            require(all(getattr(self, field) is None for field in POCC_FIELDS), "PoCC parameters require v32-pocc")
        fixed = dict(initial_reward=INITIAL_REWARD, halving_interval=HALVING_INTERVAL,
                     reserve_percent=RESERVE_PERCENT, recycle_cap=RECYCLE_CAP_PER_ROUND,
                     max_rounds_per_slot=MAX_ROUNDS_PER_SLOT, max_supply=MAX_SUPPLY_ATOMS)
        for k, v in fixed.items():
            require(getattr(self, k) == v and type(getattr(self, k)) is int, f"{k} is fixed by the monetary policy")
        if not self.accelerated and not self.cooperative:
            normative = dict(round_seconds=ROUND_SECONDS, lock_rounds=LOCK_ROUNDS,
                             probation_rounds=PROBATION_ROUNDS, recycle_rounds=RECYCLE_ROUNDS,
                             rotation_cooldown=ROTATION_COOLDOWN, catchup_window=CATCHUP_WINDOW,
                             max_clock_skew=MAX_CLOCK_SKEW, min_reserve=MIN_RESERVE_ATOMS,
                             inactivity_rounds=INACTIVITY_ROUNDS)
            for k, v in normative.items():
                require(getattr(self, k) == v, f"testnet profile requires {k}={v}")
        else:
            require(integer(self.round_seconds, 1, ROUND_SECONDS), "round_seconds")
            experiment = self.profile in ("v20-experiment", "v20-weighted-experiment", "v21-custody") + COOP_PROFILES
            if experiment:
                # v0.25: an *accelerated* v25-secure lab network may shorten the
                # lock horizon so that maturity, proof deadlines and deferred
                # releases can be observed in minutes. Normative 300 s networks
                # keep 51,840 rounds.
                short_lock = self.reserve_obligations and self.accelerated
                require((short_lock or self.lock_rounds == LOCK_ROUNDS) and self.recycle_rounds == V20_RECYCLE_ROUNDS,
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
        drop = set() if self.weighted_rewards else set(REWARD_FIELDS)
        if not self.cooperative:
            drop |= set(OCGP_FIELDS)
        if not self.open_service:
            drop |= set(V24_FIELDS)
        if not self.reserve_obligations:
            drop |= set(V25_FIELDS)
        if not self.cohort_cap:
            drop |= set(V26_FIELDS)
        if not self.pocc:
            drop |= set(POCC_FIELDS)
        return {k: v for k, v in obj.items() if k not in drop}

    @property
    def accelerated(self) -> bool:
        """Shortened time horizons. v23-cooperative is accelerated only when
        its round is shorter than the normative 300 s (lab mode)."""
        if self.profile in COOP_PROFILES:
            return self.round_seconds != ROUND_SECONDS
        return self.profile in ("accelerated-test", "v20-experiment", "v20-weighted-experiment", "v21-custody")

    @property
    def v20(self) -> bool:
        return self.profile in ("v20-conservative", "v20-experiment", "v20-weighted-experiment",
                                "v21-custody") + COOP_PROFILES

    @property
    def weighted_rewards(self) -> bool:
        return self.profile in ("v20-weighted-experiment", "v21-custody") + COOP_PROFILES

    @property
    def custody(self) -> bool:
        return self.profile in ("v21-custody",) + COOP_PROFILES

    @property
    def cooperative(self) -> bool:
        return self.profile in COOP_PROFILES

    @property
    def open_service(self) -> bool:
        """v0.24: certified dynamic service registration and binding mandate terms."""
        return self.profile in V24_PROFILES

    @property
    def reserve_obligations(self) -> bool:
        """v0.25: exclusive reserve obligations with proof deadlines."""
        return self.profile in V25_PROFILES

    @property
    def cohort_cap(self) -> bool:
        """v0.26: cohort-capped successor selection (ocgp/selection.py)."""
        return self.profile in V26_PROFILES

    @property
    def pocc(self) -> bool:
        """v0.32 research: PoCC qualification, household cap and guardian lottery (ocgp/pocc.py)."""
        return self.profile in POCC_PROFILES

    @property
    def quorum_rule(self) -> str:
        """v0.28: certificate rule pinned by the genesis profile."""
        if self.profile in AQ7_PROFILES:
            return "aq7"
        return "q7" if self.profile in Q7_PROFILES else "dual"

    @property
    def objective_admission(self) -> bool:
        """v0.24 experimental: admission by objective service record, no endorsement veto."""
        return self.profile == "v24-objective"


def parse(w: object) -> Params:
    profile = w.get("profile") if type(w) is dict else None
    weighted = profile in ("v20-weighted-experiment", "v21-custody") + COOP_PROFILES
    coop = profile in COOP_PROFILES
    v24 = profile in V24_PROFILES
    v25 = profile in V25_PROFILES
    v26 = profile in V26_PROFILES
    pocc = profile in POCC_PROFILES
    expected = (f for f in Params.__dataclass_fields__
                if (weighted or f not in REWARD_FIELDS) and (coop or f not in OCGP_FIELDS)
                and (v24 or f not in V24_FIELDS) and (v25 or f not in V25_FIELDS)
                and (v26 or f not in V26_FIELDS) and (pocc or f not in POCC_FIELDS))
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
    """Parse a decimal OMT amount exactly (max 8 decimals) into atoms."""
    require(type(text) is str and 0 < len(text) <= 32, "amount")
    t = text.strip()
    require(t and t.isascii() and t.count(".") <= 1 and all(c.isdigit() or c == "." for c in t) and t != ".", "amount syntax")
    whole, _, frac = t.partition(".")
    require(len(frac) <= DECIMALS, "at most 8 decimal places")
    atoms = int(whole or "0") * ATOMS + int((frac + "0" * DECIMALS)[:DECIMALS])
    require(0 < atoms <= MAX_SUPPLY_ATOMS, "amount out of range")
    return atoms


V24_GUARDIAN_SHARE = 60   # percent of each emission round for guardian seats (v24 profiles)


def cooperative(round_seconds: int = ROUND_SECONDS, *, weight=20, floor=40, tasks=4, profile="v23-cooperative",
                share=None, **ocgp) -> Params:
    """Cooperative research profiles. 300 s rounds are normative; a shorter
    round marks an accelerated lab network (wallet/explorer warn)."""
    require(profile in COOP_PROFILES, "cooperative profile")
    values = dict(OCGP_DEFAULTS)
    if profile in V24_PROFILES:
        values.update(V24_DEFAULTS)
    if profile in V25_PROFILES:
        values.update(V25_DEFAULTS)
    if profile in V26_PROFILES:
        values.update(V26_DEFAULTS)
    if profile in POCC_PROFILES:
        values.update(POCC_DEFAULTS)
        if profile in STRICT_POCC_PROFILES:
            values["pocc_probe_tolerance_permille"] = 0
            values["pocc_validity_epochs"] = 1
        if profile == UNIT_POCC_PROFILE:
            values.update(pocc_unit_cap=1, pocc_genesis_cohort=0, pocc_probers=15)
    values.update(ocgp)
    model = "weighted-cursor"
    if profile in V24_PROFILES:
        # v0.24: measured/simulated finding - the weighted model gave Full Nodes
        # 0.31 % of emission at 64 seats. v24 profiles pin a fixed split;
        # ``guardian_floor_percent`` is then the guardian share.
        model, floor = "split-cursor", V24_GUARDIAN_SHARE if share is None else share
    return Params(profile=profile, round_seconds=round_seconds,
                  max_clock_skew=1 if round_seconds < ROUND_SECONDS else MAX_CLOCK_SKEW,
                  recycle_rounds=V20_RECYCLE_ROUNDS, reward_model=model, guardian_weight=weight,
                  guardian_floor_percent=floor, full_task_limit=tasks, **values)
