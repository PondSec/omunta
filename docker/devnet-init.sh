#!/bin/sh
# One-shot initialiser for the local Docker devnet.
# Generates INSECURE development keys for every node into its own
# subdirectory of the /devnet volume (each node container mounts only its own
# subdirectory). Runs once; later starts reuse the existing state.
set -eu
OUT=/devnet
if [ -f "$OUT/shared/fingerprint" ]; then
  echo "devnet already initialised (fingerprint $(cat "$OUT/shared/fingerprint"))"
  exit 0
fi
umask 077
TMP=$(mktemp -d)
if [ -n "${OMUNTA_PROFILE:-}" ]; then
  set -- --profile "$OMUNTA_PROFILE"
elif [ -n "${OMUNTA_ACCELERATED:-}" ]; then
  set -- --accelerated
else
  set --
fi
omunta devnet init --dir "$TMP/dn" --host-pattern '{seat}' --sizes "${OMUNTA_SIZES:-4}" \
  --full-nodes "${OMUNTA_FULL_NODES:-1}" --p2p-base 9645 --api-base 8645 \
  --round-seconds "${OMUNTA_ROUND_SECONDS:-2}" --delay "${OMUNTA_START_DELAY:-20}" \
  --network "${OMUNTA_NETWORK:-omunta-docker-devnet}" "$@" > "$TMP/out.json"
cat "$TMP/out.json"
for d in "$TMP"/dn/*/; do
  name=$(basename "$d")
  mkdir -p "$OUT/$name"
  cp -R "$d". "$OUT/$name/"
done
mkdir -p "$OUT/shared" "$OUT/wallet" "$OUT/wallet-b" "$OUT/explorer"
python -c "import json,sys; print(json.load(open(sys.argv[1]))['fingerprint'])" "$TMP/out.json" > "$OUT/shared/fingerprint.tmp"
cp "$TMP"/dn/full0/genesis.json "$OUT/shared/genesis.json"
mv "$OUT/shared/fingerprint.tmp" "$OUT/shared/fingerprint"
rm -rf "$TMP"
echo "devnet initialised; genesis fingerprint $(cat "$OUT/shared/fingerprint")"
echo "WARNING: development keys generated on one machine - NOT independent operators."
