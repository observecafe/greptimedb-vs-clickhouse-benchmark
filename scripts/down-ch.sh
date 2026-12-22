#!/usr/bin/env bash
# 停掉 ClickHouse。docker/data-clickhouse 保留；要清空就 rm -rf 它。
# 只停 clickhouse 这一个服务，GreptimeDB 若在跑不受影响。
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
docker compose -f docker/docker-compose.yml stop clickhouse
