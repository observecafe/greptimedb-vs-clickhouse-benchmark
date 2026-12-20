#!/usr/bin/env bash
# Start GreptimeDB standalone (and, with --with-otel, the OpenTelemetry Collector).
set -euo pipefail
cd "$(dirname "$0")/.."

export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
export GREPTIME_IMAGE="${GREPTIME_IMAGE:-greptime/greptimedb:v1.3.3}"
export OTELCOL_IMAGE="${OTELCOL_IMAGE:-otel/opentelemetry-collector-contrib:0.140.0}"

if [[ "${1:-}" == "--with-otel" ]]; then
  docker compose -f docker/docker-compose.yml --profile otlp up -d greptimedb
else
  docker compose -f docker/docker-compose.yml up -d greptimedb
fi

for _ in $(seq 1 90); do
  if curl -sf http://localhost:4000/health >/dev/null 2>&1; then
    echo "greptimedb ready on http://localhost:4000"
    exit 0
  fi
  sleep 1
done

echo "greptimedb did not become healthy in 90s; last log lines:" >&2
docker logs --tail 40 ghc-greptimedb >&2 || true
exit 1
