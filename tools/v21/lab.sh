#!/bin/sh
set -eu
export OMUNTA_API_PORT=8745 OMUNTA_WALLET_PORT=8750 OMUNTA_WALLET_B_PORT=8751 OMUNTA_EXPLORER_PORT=8760
exec docker compose -f docker/compose.v21.yml "$@"
