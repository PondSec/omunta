#!/bin/sh
set -eu
cd "$(dirname "$0")"
docker compose up -d wallet
echo "Omunta · Wallet"
docker compose exec -T wallet python -Bs start.py link
