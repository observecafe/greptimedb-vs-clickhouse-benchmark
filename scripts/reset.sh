#!/usr/bin/env bash
# Wipe the data directory and start from an empty node.
# This deletes docker/data - that is the point, but it is irreversible.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"

docker compose -f docker/docker-compose.yml --profile otlp down >/dev/null 2>&1 || true
rm -rf docker/data
mkdir -p docker/data
./scripts/up.sh
