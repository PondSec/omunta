# omunta.org – static website

Plain HTML, CSS and JavaScript. No build step, third-party resources, cookies or tracking. The testnet monitor reads an aggregate JSON file from the same origin.

| Path | Content |
|---|---|
| `index.html` | German start page |
| `testnet/` | German and English monitor, installer and operator guide |
| `en/index.html` | English start page |
| `whitepaper/index.html` | Whitepaper (generated, do not edit by hand) |
| `whitepaper/omunta-whitepaper.pdf` | Whitepaper as PDF (generated) |
| `assets/` | styles, theme switch, logos, KaTeX fonts (MIT, see `assets/katex/LICENSE`) |
| `_headers` | security headers for Cloudflare Pages (ignored by other hosts) |

The whitepaper sources are [`docs/whitepaper/omunta-whitepaper.md`](../docs/whitepaper/omunta-whitepaper.md) (web)
and [`docs/whitepaper/omunta-whitepaper.tex`](../docs/whitepaper/omunta-whitepaper.tex) (PDF). After editing,
run `make whitepaper` (pandoc ≥ 3, Node, latexmk with a TeX Live that has tikz, booktabs and orcidlink).

## Preview

```sh
python3 -m http.server -d site 8000   # then open http://127.0.0.1:8000
```

## Live deployment

The [collector and deployment notes](../tools/portal/README.md) describe the separate runtime files and privacy checks. A static preview shows the unavailable state until the JSON feed is provisioned. The installer also needs the pinned launch genesis at its existing path.

## Static hosting options

The pages use absolute paths (`/assets/…`), so serve the folder at the root of a domain.

* **Cloudflare Pages** (recommended, the site no longer depends on a home IP):
  connect the repository, build command empty, output directory `site`,
  production branch `main`. `_headers` is applied automatically.
* **GitLab** hosts the [source repository](https://gitlab.pondsec.com/PondSec/omunta).
  Use the canonical production URLs in the sitemap. Update lastmod only on substantive changes.
  The forum and private wallet have separate indexing policies.
* **Own web server**: copy the folder as the document root and set the headers from
  `_headers` in the server configuration.

## Content rules

The site informs; it does not sell. Keep it that way: no donation buttons, no ads, no
token or price talk, no third-party embeds, fonts or analytics. Every number on the page
must be traceable to the whitepaper or to `TODO.md`.

## Explorer domain

Serve `site/explorer/robots.txt` and `site/explorer/sitemap.xml` at the root of
`explorer.omunta.org`. Only the canonical entry page belongs in this sitemap.
Keep user-specific identifiers, transaction searches and API responses out of it.
