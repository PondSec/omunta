"""Build the small Compose download from tracked sources."""
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent


def build(dest):
    with ZipFile(dest, "w") as archive:
        for path in (*sorted((HERE/"desktop").glob("*.cmd*")),
                     *sorted((HERE/"desktop").glob("*.command")),
                     HERE/"desktop/engine.sh", HERE/"desktop/compose.yaml", HERE/"desktop/start.py",
                     HERE.parent.parent/"site/testnet/join.py"):
            info = ZipInfo(path.name)
            info.create_system = 3
            info.external_attr = (0o100755 if path.suffix == ".command" else 0o100644) << 16
            data = path.read_bytes().replace(b"\r\n", b"\n")
            archive.writestr(info, data.replace(b"\n", b"\r\n") if path.suffix == ".cmd" else data)


if __name__ == "__main__":
    build(sys.argv[1])
