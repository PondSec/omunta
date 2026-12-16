#!/bin/sh
# Create an isolated venv and install this checkout. Uses ./wheels offline if present.
set -eu
root=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$root"
python3 -m venv .venv-bench
. .venv-bench/bin/activate
if [ -d wheels ]; then
  pip install --no-index --find-links wheels -e .
else
  pip install -c constraints-dev.txt -e .
fi
python -c "import omunta, sys; print('installed', omunta.__file__, sys.version.split()[0])"
