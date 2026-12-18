#!/usr/bin/env python3
"""Build the Omunta whitepaper.

Web edition: docs/whitepaper/omunta-whitepaper.md -> site/whitepaper/index.html
(pandoc >= 3 and Node; formulas prerendered with the vendored KaTeX, MIT).
PDF edition: docs/whitepaper/omunta-whitepaper.tex -> site/whitepaper/omunta-whitepaper.pdf
(latexmk/pdflatex with lmodern, tikz, booktabs, cleveref, orcidlink).
Usage: python3 tools/whitepaper/build.py [--no-pdf] [--html-pdf]
  --html-pdf  print the web edition with Chromium instead of LaTeX (fallback)
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'docs/whitepaper/omunta-whitepaper.md'
SITE = ROOT / 'site'
OUT = SITE / 'whitepaper/index.html'
PDF = SITE / 'whitepaper/omunta-whitepaper.pdf'


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['pandoc', str(SRC), '--from', 'markdown', '--to', 'html5', '--standalone',
                    '--katex', '--toc', '--toc-depth=1', '--section-divs',
                    '--template', str(ROOT / 'tools/whitepaper/template.html'),
                    '--output', str(OUT)], check=True)
    subprocess.run(['node', str(ROOT / 'tools/whitepaper/math.cjs'), str(OUT)], check=True)
    print('wrote', OUT.relative_to(ROOT))
    if '--no-pdf' in sys.argv:
        return
    if '--html-pdf' in sys.argv:
        subprocess.run(['node', str(ROOT / 'tools/whitepaper/pdf.cjs'), str(SITE), str(PDF)], check=True)
        return
    tex = ROOT / 'docs/whitepaper/omunta-whitepaper.tex'
    with tempfile.TemporaryDirectory() as out:
        subprocess.run(['latexmk', '-pdf', '-interaction=nonstopmode', '-halt-on-error',
                        f'-outdir={out}', tex.name], cwd=tex.parent, check=True,
                       stdout=subprocess.DEVNULL)
        shutil.copyfile(Path(out) / 'omunta-whitepaper.pdf', PDF)
    print('wrote', PDF.relative_to(ROOT))


if __name__ == '__main__':
    main()
