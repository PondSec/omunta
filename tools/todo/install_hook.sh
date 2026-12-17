#!/bin/sh
# Installs tools/todo/pre-commit as .git/hooks/pre-commit only if no hook exists.
# An existing (private) hook is never overwritten; call the check from it instead:
#   "$(git rev-parse --show-toplevel)/tools/todo/pre-commit" || exit 1
set -e
root=$(git rev-parse --show-toplevel)
hooks=$(git rev-parse --git-path hooks)
case "$hooks" in /*) ;; *) hooks="$root/$hooks" ;; esac
target="$hooks/pre-commit"
if [ -e "$target" ] || [ -L "$target" ]; then
    if grep -q "tools/todo/pre-commit" "$target" 2>/dev/null; then echo "TODO-Hook bereits eingebunden: $target"; exit 0; fi
    echo "Vorhandener Hook $target bleibt unverändert. Bitte dort ergänzen:"
    echo '  "$(git rev-parse --show-toplevel)/tools/todo/pre-commit" || exit 1'
    exit 0
fi
mkdir -p "$hooks"
printf '#!/bin/sh\nexec "$(git rev-parse --show-toplevel)/tools/todo/pre-commit"\n' > "$target"
chmod +x "$target"
echo "TODO-Hook installiert: $target"
