#!/bin/sh
# Use only the selected local Docker engine. Never change a remote context.
set -eu
command -v docker >/dev/null || { echo "Install Docker with the Compose plugin first." >&2; exit 1; }
if [ -n "${DOCKER_CONTEXT:-}" ] || [ -z "${DOCKER_HOST:-}" ]; then
  endpoint=$(docker context inspect --format '{{.Endpoints.docker.Host}}')
else
  endpoint=$DOCKER_HOST
fi
case "$endpoint" in
  unix://*) ;;
  *) echo "Select a local Docker context first." >&2; exit 1 ;;
esac
docker compose version >/dev/null
case "$(uname -s)" in
  Linux)
    case "$endpoint" in
      unix:///var/run/docker.sock|unix:///run/docker.sock)
        if command -v systemctl >/dev/null && [ -d /run/systemd/system ]; then
          if ! systemctl is-enabled --quiet docker.service || ! systemctl is-active --quiet docker.service; then
            if [ "$(id -u)" = 0 ]; then
              systemctl enable --now docker.service
            else
              echo "For boot startup run: sudo systemctl enable --now docker.service" >&2
            fi
          fi
        else
          echo "Enable the local Docker service at boot with your system manager."
        fi ;;
      *) echo "For rootless Docker, enable the user service and login lingering." ;;
    esac ;;
  Darwin)
    if ! docker info >/dev/null 2>&1; then
      case "$(docker context show)" in
        default|desktop-linux) open -gj -a Docker ;;
        *) echo "Start your selected Docker runtime first." >&2; exit 1 ;;
      esac
    fi
    echo "For automatic startup, enable Docker Desktop at sign-in." ;;
esac
i=0
until docker info >/dev/null 2>&1; do
  i=$((i+1))
  if [ "$i" -ge 60 ]; then docker info >&2; exit 1; fi
  sleep 2
done
