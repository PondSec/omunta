from pathlib import Path
import sys, shutil
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "field"))
import sites
from omunta.core.codec import Reject, decode
from omunta.node.daemon import load_config, load_genesis
from omunta.core.registry import Registry


@pytest.mark.parametrize("bad", ["127.0.0.1", "0.0.0.0", "8.8.8.8", "224.0.0.1"])
def test_private(bad):
    with pytest.raises(Reject):
        sites.host(bad)


def test_ceremony(tmp_path):
    pub = tmp_path / "public"
    pub.mkdir()
    out = tmp_path / "genesis.json"
    for i, r in enumerate(sites.REGIONS):
        root = tmp_path / r
        sites.init(root, r, f"10.88.0.{i+1}")
        shutil.copy(root / (r + ".public.json"), pub)
    pin = sites.assemble(pub, out, 1900000000)
    with pytest.raises(Reject):
        sites.install(tmp_path / "r0", "r0", out, "0" * 64)
    g = decode(out.read_bytes())
    for r in sites.REGIONS:
        root = tmp_path / r
        sites.install(root, r, out, pin)
        with pytest.raises(Reject):
            sites.install(root, r, out, pin)
        for node in root.glob("*/node.toml"):
            cfg = load_config(str(node))
            assert cfg["api"]["listen_host"] == "127.0.0.1"
            assert cfg["node"]["admin_socket"]
            assert (
                load_genesis(
                    str(node.parent / "genesis.json"), cfg["node"]["fingerprint"]
                )
                == g
            )
    assert len(list(tmp_path.glob("r*/*/node.toml"))) == 28
    assert len(list(tmp_path.glob("r*/*/keys/*.key"))) == 84
    assert not list(pub.glob("**/*.key"))
    geo = Registry(g).geometry
    assert geo.min_blocking_keys() == 6 and geo.min_conflict_keys() == 10
    assert not geo.conflict_possible((4, 4, 0, 0, 0, 0, 0))
    assert geo.conflict_possible((4, 4, 4, 0, 0, 0, 0))
    assert not geo.conflict_possible((1, 1, 1, 1, 1, 1, 1))
    assert not geo.capacity(
        {s for s in geo.seats if not (s[1] in "012" and s[-1] in "01")}
    )
