#!/bin/sh
# Release artefacts for one commit: git bundle (dev history), source archive,
# wheel/sdist, commit history, reports and SHA-256 checksums.
#   sh tools/v24/package_release.sh /mnt/project-files/omunta/v24
set -eu
OUT=${1:?output directory}
REV=$(git rev-parse --short HEAD)
test -z "$(git status --porcelain --untracked-files=no)" || { echo "working tree not clean" >&2; exit 1; }
mkdir -p "$OUT"
git bundle create "$OUT/omunta-v0.24-$REV.bundle" dev
git bundle verify "$OUT/omunta-v0.24-$REV.bundle" >/dev/null
git archive --format=tar.gz --prefix="omunta-0.24.0-$REV/" -o "$OUT/omunta-0.24.0-$REV-source.tar.gz" HEAD
git log --format='%h %ad %s' --date=iso b77a711..HEAD > "$OUT/commit-history-v0.24.txt"
git log --stat b77a711..HEAD > "$OUT/commit-history-v0.24-stat.txt"
tmp=$(mktemp -d)
git archive HEAD | tar -x -C "$tmp"
python -m pip wheel --no-deps -q -w "$OUT" "$tmp"
(cd "$tmp" && python -m build --sdist -o "$OUT" >/dev/null 2>&1) || true
rm -rf "$tmp"
mkdir -p "$OUT/docs" "$OUT/research"
cp docs/v24/*.md "$OUT/docs/"
cp -r research/v24/. "$OUT/research/"
(cd "$OUT" && find . -type f ! -name SHA256SUMS | sort | xargs sha256sum > SHA256SUMS)
echo "$OUT ($REV)"
