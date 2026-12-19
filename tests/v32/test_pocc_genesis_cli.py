"""POCC-002. The CLI must actually bind the requested number of probers."""
import pytest

from omunta import cli
from omunta.core.params import STRICT_POCC_PROFILE, parse


def test_prober_count_bound_only_in_pocc():
    parser = cli.build_parser()
    args = parser.parse_args(["devnet", "init", "--dir", "unused", "--profile", STRICT_POCC_PROFILE,
                              "--pocc-probers", "15"])
    p = cli._params(args.profile, 300, args, seats=28)
    assert parse(p.wire()).pocc_probers == 15
    with pytest.raises(SystemExit, match="PoCC profile"):
        cli._params("testnet", 300, args)


def test_unit_genesis_has_no_cohort_override():
    from omunta.core.params import UNIT_POCC_PROFILE

    parser = cli.build_parser()
    base = ["devnet", "init", "--dir", "unused", "--profile", UNIT_POCC_PROFILE]
    args = parser.parse_args(base)
    p = cli._params(args.profile, 300, args, seats=28)
    assert parse(p.wire()).pocc_probers == 15
    for extra in [["--pocc-probers", "3"], ["--cohort-rounds", "4"], ["--cohort-seat-cap", "2"]]:
        with pytest.raises(SystemExit, match="unit elections"):
            cli._params(args.profile, 300, parser.parse_args(base + extra), seats=28)


def test_unit_registration_rejects_bad_inputs_before_reading_keys():
    from types import SimpleNamespace
    from omunta.core.params import UNIT_POCC_PROFILE
    from omunta.core.codec import Reject
    from omunta.pocc_cli import register

    args = SimpleNamespace(group="lab", plot=["0=a", "1=b"])
    work = dict(profile=UNIT_POCC_PROFILE, ticket=None, guardian_seat=None)
    with pytest.raises(Reject, match="one plot"):
        register(args, work)
    args.plot.pop()
    with pytest.raises(Reject, match="seated"):
        register(args, dict(work, guardian_seat="s0"))
