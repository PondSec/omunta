#!/bin/sh
set -eu
export C3T_API_PORT=8745 C3T_WALLET_PORT=8750 C3T_WALLET_B_PORT=8751 C3T_EXPLORER_PORT=8760
exec docker compose -f docker/compose.v21.yml "$@"
