"""Economic Security Index (ESI), exact and category-separated (v0.25).

Definition (research requirement, not an established standard)::

    ESI = (C + R * P * V) / G

    C  provable additional unavoidable cost of the attack      (atoms)
    R  reserve that is actually available and at risk           (atoms)
    P  probability of a timely, final sanction                  (0..1)
    V  effective share of the confiscated amount that is a real
       economic loss for the attacker                           (0..1)
    G  maximum plausible gross gain of the attack               (atoms)

Rules implemented here:

* Amounts are integer atoms (1 OMT = 10^8 atoms). Probabilities and shares
  are ``fractions.Fraction``; ``float`` is rejected everywhere so no binary
  rounding can enter a result.
* Unknown inputs are ``None`` and stay unknown. Nothing is replaced by a
  positive default. A result with an unknown input has ``value is None``.
* Rounding is always against the defender: required reserves are rounded up,
  coverable gains and effective penalties down, displayed ESI values down.
* Four result categories are kept apart. ``P`` and ``V`` carry the category
  they were derived for; combining a MODEL probability with an OBSERVED
  loss share (or any other mix) raises :class:`CategoryMix`.

    MODEL         declared planning values (assumptions, not evidence)
    OBSERVED      point estimates from recorded experiments
    CONSERVATIVE  one-sided confidence bounds from recorded experiments
    GUARANTEED    only what follows from protocol rules without any
                  probabilistic or behavioural assumption, or from a
                  conditional theorem whose every assumption is verified
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from ..core.params import ATOMS, MAX_SUPPLY_ATOMS

CATEGORIES = ("MODEL", "OBSERVED", "CONSERVATIVE", "GUARANTEED")
STATUSES = ("UNKNOWN", "INSUFFICIENT_DATA", "BELOW_TARGET", "MODEL_TARGET_MET", "OBSERVED_TARGET_MET",
            "GUARANTEED")
DEFAULT_TARGET = 10
# Amount bound for inputs. Gains are valued in OMT atoms; anything above the
# maximum money supply cannot be paid out in OMT and is rejected as
# contradictory instead of being silently clipped.
MAX_AMOUNT = MAX_SUPPLY_ATOMS


class EconError(ValueError):
    """Contradictory or malformed economic input."""


class CategoryMix(EconError):
    """Inputs from different ESI categories were combined."""


@dataclass(frozen=True)
class Estimate:
    """A probability or share with its category and provenance."""
    value: Fraction | None
    category: str
    source: str = ""
    assumptions: tuple = ()          # GUARANTEED: names of conditions
    verified: bool = False           # GUARANTEED: every assumption verified

    def __post_init__(self):
        if self.category not in CATEGORIES:
            raise EconError(f"unknown ESI category {self.category!r}")
        if self.value is not None:
            object.__setattr__(self, "value", fraction(self.value, "estimate"))
        if self.category == "GUARANTEED" and self.value not in (None, Fraction(0)):
            if not self.assumptions:
                raise EconError("a GUARANTEED value other than 0 needs documented assumptions")

    @property
    def known(self) -> bool:
        return self.value is not None


def fraction(x, name: str = "value") -> Fraction:
    """Exact probability/share in [0, 1]. Accepts Fraction, int, or a decimal
    string such as ``"0.9"``. Floats are refused (binary rounding)."""
    if isinstance(x, bool) or isinstance(x, float):
        raise EconError(f"{name}: float or bool not allowed, use Fraction or a decimal string")
    if isinstance(x, str):
        try:
            x = Fraction(x.strip())
        except ValueError as e:
            raise EconError(f"{name}: not a decimal number") from e
    if isinstance(x, int):
        x = Fraction(x)
    if not isinstance(x, Fraction):
        raise EconError(f"{name}: unsupported type {type(x).__name__}")
    if not 0 <= x <= 1:
        raise EconError(f"{name} must lie in [0, 1], got {x}")
    return x


def atoms(x, name: str = "amount", *, allow_none: bool = True):
    """Validated non-negative integer amount in atoms (or None = unknown)."""
    if x is None:
        if allow_none:
            return None
        raise EconError(f"{name} is unknown")
    if isinstance(x, bool) or not isinstance(x, int):
        raise EconError(f"{name} must be integer atoms")
    if not 0 <= x <= MAX_AMOUNT:
        raise EconError(f"{name} outside 0 … {MAX_AMOUNT} atoms")
    return x


def omt(text: str) -> int:
    """Exact decimal OMT string -> atoms (helper for reference cases)."""
    v = Fraction(text) * ATOMS
    if v.denominator != 1:
        raise EconError("more than 8 decimal places")
    return atoms(int(v))


def _value(e) -> Fraction | None:
    return None if e is None else (e.value if isinstance(e, Estimate) else fraction(e))


def _category(category: str, *estimates) -> None:
    if category not in CATEGORIES:
        raise EconError(f"unknown ESI category {category!r}")
    for e in estimates:
        if isinstance(e, Estimate) and e.category != category:
            raise CategoryMix(f"{e.category} input used for an ESI_{category} result")


def ceil_div(x: Fraction) -> int:
    return -((-x.numerator) // x.denominator)


def floor_div(x: Fraction) -> int:
    return x.numerator // x.denominator


@dataclass(frozen=True)
class Result:
    category: str
    value: Fraction | None
    missing: tuple = ()
    note: str = ""
    inputs: dict = field(default_factory=dict)

    @property
    def known(self) -> bool:
        return self.value is not None

    def meets(self, target=DEFAULT_TARGET) -> bool | None:
        return None if self.value is None else self.value >= Fraction(target)

    def display(self, digits: int = 6) -> str:
        """Decimal string rounded *down* (never in favour of security)."""
        if self.value is None:
            return "UNKNOWN"
        scale = 10 ** digits
        q = floor_div(self.value * scale)
        whole, frac = divmod(q, scale)
        return f"{whole}.{frac:0{digits}d}"

    def wire(self) -> dict:
        return {"category": self.category, "value": None if self.value is None else
                [self.value.numerator, self.value.denominator], "display": self.display(),
                "missing": list(self.missing), "note": self.note}


def calculate_esi(*, C, R, P, V, G, category: str) -> Result:
    """ESI = (C + R*P*V) / G for one category.

    ``P`` and ``V`` must be Estimates of ``category`` (or plain values, which
    are then taken to belong to it). Amounts are atoms or None.
    """
    _category(category, P, V)
    c, r, g = atoms(C, "C"), atoms(R, "R"), atoms(G, "G")
    p, v = _value(P), _value(V)
    inputs = {"C": c, "R": r, "P": p, "V": v, "G": g}
    missing = tuple(k for k, x in inputs.items() if x is None)
    if g == 0:
        return Result(category, None, missing, "G = 0: ESI undefined; a zero gain must be shown, not assumed", inputs)
    if p is not None and v is not None and p * v == 0 and c is not None and g is not None:
        # The reserve term vanishes; R does not matter, even if unknown.
        return Result(category, Fraction(c, g), (), "P*V = 0: only provable cost counts", inputs)
    if missing:
        return Result(category, None, missing, "unknown input", inputs)
    return Result(category, (c + r * p * v) / g, (), "", inputs)


@dataclass(frozen=True)
class Bound:
    """An amount bound. ``state``: OK, UNKNOWN or INFEASIBLE."""
    atoms: int | None
    state: str
    note: str = ""


def required_reserve(*, G, C=0, P, V, target=DEFAULT_TARGET) -> Bound:
    """R_min = max(0, (target*G - C) / (P*V)), rounded *up* to whole atoms."""
    g, c = atoms(G, "G"), atoms(C, "C")
    p, v = _value(P), _value(V)
    t = Fraction(target)
    if t <= 0:
        raise EconError("target must be positive")
    if g is None or c is None:
        return Bound(None, "UNKNOWN", "G or C unknown")
    need = t * g - c
    if need <= 0:
        return Bound(0, "OK", "cost alone reaches the target")
    if p is None or v is None:
        return Bound(None, "UNKNOWN", "P or V unknown")
    if p * v == 0:
        return Bound(None, "INFEASIBLE", "P*V = 0: no reserve can reach the target")
    return Bound(ceil_div(need / (p * v)), "OK")


def maximum_covered_gain(*, R, C=0, P, V, target=DEFAULT_TARGET) -> Bound:
    """G_max = (C + R*P*V) / target, rounded *down* to whole atoms."""
    r, c = atoms(R, "R"), atoms(C, "C")
    p, v = _value(P), _value(V)
    t = Fraction(target)
    if t <= 0:
        raise EconError("target must be positive")
    if c is None:
        return Bound(None, "UNKNOWN", "C unknown")
    if p is not None and v is not None and p * v == 0:
        return Bound(floor_div(Fraction(c) / t), "OK", "P*V = 0: reserve contributes nothing")
    if r is None or p is None or v is None:
        return Bound(None, "UNKNOWN", "R, P or V unknown")
    return Bound(floor_div((c + r * p * v) / t), "OK")


def effective_penalty(*, R, P, V) -> Bound:
    """Expected effective loss R*P*V, rounded down to whole atoms."""
    r = atoms(R, "R")
    p, v = _value(P), _value(V)
    if p is not None and v is not None and p * v == 0:
        return Bound(0, "OK")
    if r is None or p is None or v is None:
        return Bound(None, "UNKNOWN")
    return Bound(floor_div(r * p * v), "OK")


# ----------------------------------------------------------------- reserve budget
OPEN, RELEASED, CONFISCATED = "open", "released", "confiscated"


def available_security_budget(obligations, *, at_round: int, min_deadline: int | None = None,
                              op: str | None = None) -> dict:
    """Exclusive reserve that backs signatures up to ``min_deadline``.

    ``obligations`` are reserve obligation records (``core.reserve`` wire
    format). Counted once each, only while OPEN and not past their proof
    deadline, and only if their deadline is not earlier than ``min_deadline``
    (a reserve whose deadline ends earlier may be released before a later
    proof arrives). Duplicate ids, negative amounts and unknown states are
    contradictions and raise :class:`EconError`.
    """
    if isinstance(at_round, bool) or not isinstance(at_round, int) or at_round < 0:
        raise EconError("at_round")
    seen, out = set(), {"bound": 0, "counted": 0, "expired": 0, "expired_atoms": 0, "early_deadline": 0,
                        "early_deadline_atoms": 0, "closed": 0}
    for ob in obligations:
        oid = ob.get("id")
        if oid in seen:
            raise EconError(f"obligation {oid} counted twice")
        seen.add(oid)
        if op is not None and ob.get("op") != op:
            continue
        amount = atoms(ob.get("amount"), "obligation amount", allow_none=False)
        status = ob.get("status")
        if status not in (OPEN, RELEASED, CONFISCATED):
            raise EconError(f"obligation {oid}: unknown status {status!r}")
        if status != OPEN:
            out["closed"] += 1
            continue
        if ob["deadline"] < at_round:
            out["expired"] += 1
            out["expired_atoms"] += amount
            continue
        if min_deadline is not None and ob["deadline"] < min_deadline:
            out["early_deadline"] += 1
            out["early_deadline_atoms"] += amount
            continue
        out["bound"] += amount
        out["counted"] += 1
    return out


def coalition_reserve(bound_by_op: dict, size: int) -> int | None:
    """Smallest total exclusive reserve of any ``size`` distinct operators.

    Any coalition that can create conflicting commits must contain at least
    ``size`` (= minimal conflicting key count) distinct guardians, so the
    sum of the ``size`` smallest exclusive reserves is a lower bound for what
    such a coalition has at stake. None if fewer operators are known."""
    if size <= 0:
        return 0
    values = sorted(atoms(v, "bound reserve", allow_none=False) for v in bound_by_op.values())
    if len(values) < size:
        return None
    return sum(values[:size])


# ----------------------------------------------------------------- status
@dataclass(frozen=True)
class Assessment:
    status: str
    results: dict
    target: Fraction
    reasons: tuple

    @property
    def green(self) -> bool:
        """Only measured or proven target attainment may be shown green."""
        return self.status in ("OBSERVED_TARGET_MET", "GUARANTEED")

    def wire(self) -> dict:
        return {"status": self.status, "green": self.green, "target": str(self.target),
                "results": {k: r.wire() for k, r in self.results.items()}, "reasons": list(self.reasons)}


def evaluate_security_status(results: dict, *, target=DEFAULT_TARGET, measurement: str = "none",
                             guarantee: Estimate | None = None) -> Assessment:
    """Map category results to one display status (precedence top-down).

    ``measurement`` describes the pre-registered sanction experiment series:
    ``none`` (never run), ``incomplete`` (fewer valid trials than planned or
    aborted trials) or ``complete``.

    1. GUARANTEED          ESI_GUARANTEED >= target and the guarantee's
                           assumptions are documented *and* verified
    2. OBSERVED_TARGET_MET complete series and ESI_CONSERVATIVE >= target
    3. BELOW_TARGET        complete series and ESI_CONSERVATIVE < target
    4. INSUFFICIENT_DATA   series incomplete (whatever the model says)
    5. MODEL_TARGET_MET    no series, model value >= target (not evidence)
    6. BELOW_TARGET        no series, model value < target
    7. UNKNOWN             no category has all inputs
    """
    if measurement not in ("none", "incomplete", "complete"):
        raise EconError("measurement must be none, incomplete or complete")
    t = Fraction(target)
    for k, r in results.items():
        if k not in CATEGORIES or r.category != k:
            raise CategoryMix(f"result {k} has category {r.category}")
    reasons = []
    g = results.get("GUARANTEED")
    if g is not None and g.known and g.value >= t:
        if guarantee is not None and guarantee.assumptions and guarantee.verified:
            return Assessment("GUARANTEED", results, t, ("guarantee assumptions verified",))
        reasons.append("guaranteed value needs verified assumptions")
    known = [r for r in results.values() if r.known]
    c = results.get("CONSERVATIVE")
    if measurement == "complete":
        if c is not None and c.known:
            if c.value >= t:
                return Assessment("OBSERVED_TARGET_MET", results, t, tuple(reasons))
            return Assessment("BELOW_TARGET", results, t, tuple(reasons + ["conservative bound below target"]))
        reasons.append("complete series but conservative inputs unknown")
        return Assessment("UNKNOWN" if not known else "INSUFFICIENT_DATA", results, t, tuple(reasons))
    if measurement == "incomplete":
        reasons.append("no complete measurement for this network")
        return Assessment("INSUFFICIENT_DATA" if known else "UNKNOWN", results, t, tuple(reasons))
    m = results.get("MODEL")
    reasons.append("no measurement series")
    if m is not None and m.known:
        if m.value >= t:
            return Assessment("MODEL_TARGET_MET", results, t, tuple(reasons))
        return Assessment("BELOW_TARGET", results, t, tuple(reasons))
    return Assessment("UNKNOWN", results, t, tuple(reasons + ["no category has all inputs"]))
