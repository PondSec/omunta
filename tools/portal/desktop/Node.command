#!/bin/sh
set -eu
cd "$(dirname "$0")"
sh ./engine.sh
docker compose up -d node
docker compose ps node
echo "Node started in the background. Check progress with docker compose logs --tail 20 node"
