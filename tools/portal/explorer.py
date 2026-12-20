"""Stage immutable explorer assets, then atomically replace its entry page."""
import hashlib
from pathlib import Path
import re
import sys

SITE = Path(__file__).resolve().parents[2] / "site"
REFERENCE = re.compile(r'((?:href|src)=")/((?:assets|explorer)/[\w.-]+\.(?:css|js))(?:\?[^"]*)?"')


def build(output, site=SITE):
    html = (site/"explorer/index.html").read_text()
    (output/"assets").mkdir(parents=True, exist_ok=True)
    (output/"explorer").mkdir(exist_ok=True)

    def publish(match):
        source = site/match[2]
        data = source.read_bytes()
        digest = hashlib.sha256(data).hexdigest()[:20]
        name = f"explorer-{source.stem}-{digest}{source.suffix}"
        dest = output/"assets"/name
        dest.write_bytes(data)
        return f'{match[1]}/assets/{name}"'

    page = REFERENCE.sub(publish, html)
    tmp = output/"explorer/index.html.new"
    tmp.write_text(page)
    tmp.replace(output/"explorer/index.html")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
