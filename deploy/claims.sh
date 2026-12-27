#!/usr/bin/env bash
# Keep the project name, persistent volume and production overrides consistent.
set -euo pipefail
cd "$(dirname "$0")/.."
if docker compose version >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    compose=(docker compose)
elif sudo docker compose version >/dev/null 2>&1; then
    compose=(sudo docker compose)
elif docker info >/dev/null 2>&1 && docker-compose version --short 2>/dev/null | grep -Eq '^v?[2-9]\.'; then
    compose=(docker-compose)
elif sudo docker-compose version --short 2>/dev/null | grep -Eq '^v?[2-9]\.'; then
    compose=(sudo docker-compose)
else
    echo "Docker Compose v2 or newer must be available to this user or sudo." >&2
    exit 1
fi
overrides=()
if [[ ${1:-} == --ollama ]]; then
    overrides=(-f compose.ollama.yaml)
    shift
fi
exec "${compose[@]}" -p starr --env-file .env -f compose.yaml -f compose.deploy.yaml "${overrides[@]}" "$@"
