#!/usr/bin/env python3
"""Build the Omunta whitepaper: Markdown -> site/whitepaper/index.html -> PDF.

Requires pandoc (>= 3) and Node. Formulas are prerendered with the vendored KaTeX
(MIT, tools/whitepaper/vendor); the PDF needs Playwright/Chromium.
Usage: python3 tools/whitepaper/build.py [--no-pdf]
"""
import subprocess
import sys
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
    if '--no-pdf' not in sys.argv:
        subprocess.run(['node', str(ROOT / 'tools/whitepaper/pdf.cjs'), str(SITE), str(PDF)], check=True)


if __name__ == '__main__':
    main()
