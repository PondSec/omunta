# Citing Omunta in new publications

The public source of record is [PondSec/omunta on GitLab](https://gitlab.pondsec.com/PondSec/omunta).
Use it for future whitepapers, preprints, research reports and companion data links.

1. Record the full commit of the implementation and of each separate dataset when the experiment runs. Check for local changes with `git status --porcelain`.
2. Resolve a revision with `git rev-parse --verify "REV^{commit}"`. Cite the actual tested revision, including any differing data revision.
3. Link a file with `https://gitlab.pondsec.com/PondSec/omunta/-/blob/<40-hex-commit>/<path>` or a directory with `/-/tree/<40-hex-commit>/<path>`. Check each link as a signed-out reader.
4. Update both Markdown and LaTeX. Verify the generated links, title, version, DOI and page count before a new release. Preserve the bytes of earlier archived or DOI-published editions.

The public site also hosts separately archived editions. A development build of this directory does not replace them.
