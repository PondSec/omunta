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
