"""WEB-001 / DOC-002. Public entry points and publication source references."""
import re
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
REPO = "https://gitlab.pondsec.com/PondSec/omunta"


def test_public_sitemap():
    base = "https://omunta.org/"
    robots = (SITE / "robots.txt").read_text()
    assert "Sitemap: " + base + "sitemap.xml" in robots
    root = ElementTree.parse(SITE / "sitemap.xml")
    urls = [e.text for e in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    assert len(set(urls)) == len(urls)
    for url in urls:
        assert url.startswith(base)
        path = SITE / url.removeprefix(base)
        if path.is_dir():
            text = (path / "index.html").read_text()
            assert f'rel="canonical" href="{url}"' in text
            assert "github.com/PondSec/omunta" not in text
            assert REPO in text
        else:
            assert path.suffix == ".pdf" and path.is_file()


def test_paper_citations_are_pinned_to_gitlab():
    for suffix in ("md", "tex"):
        text = (ROOT / "docs" / "whitepaper" / ("omunta-whitepaper." + suffix)).read_text()
        assert "github.com/PondSec/omunta" not in text
        paths = re.findall(re.escape(REPO) + r"/-/([^)}\s]+)", text)
        assert paths and all(re.match(r"(blob|tree)/[a-f0-9]{40}/", path) for path in paths)


def test_explorer_sitemap_only_lists_the_public_entry():
    root = ElementTree.parse(SITE / "explorer" / "sitemap.xml")
    urls = [e.text for e in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    assert urls == ["https://explorer.omunta.org/"]
    assert urls[0] + "sitemap.xml" in (SITE / "explorer" / "robots.txt").read_text()
