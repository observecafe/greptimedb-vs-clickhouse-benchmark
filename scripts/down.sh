#!/usr/bin/env bash
# Stop the stack. Data under docker/data is kept; use reset.sh to wipe it.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
docker compose -f docker/docker-compose.yml --profile otlp down "$@"
