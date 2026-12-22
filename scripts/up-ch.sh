#!/usr/bin/env bash
# 启动 ClickHouse（PromQL 对照后端），等到 /ping 与 Prometheus API 都就绪。
# 只动 clickhouse 这一个服务，不碰正在跑的 GreptimeDB。
set -euo pipefail
cd "$(dirname "$0")/.."

export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
# 社区最新稳定版：26.12（2026-12-17 发布），原生 PromQL 走 TimeSeries 引擎。
export CLICKHOUSE_IMAGE="${CLICKHOUSE_IMAGE:-clickhouse/clickhouse-server:26.12}"

docker compose -f docker/docker-compose.yml up -d clickhouse

for _ in $(seq 1 120); do
  if curl -sf http://localhost:8123/ping 2>/dev/null | grep -q '^Ok'; then
    break
  fi
  sleep 1
done

if ! curl -sf http://localhost:8123/ping 2>/dev/null | grep -q '^Ok'; then
  echo "clickhouse did not become healthy in 120s; last log lines:" >&2
  docker logs --tail 40 ghc-clickhouse >&2 || true
  exit 1
fi

# handler 把库表钉在 prometheus.metrics 上，所以先把它建出来（幂等），
# 否则连 vector(1) 都会因为 UNKNOWN_DATABASE 失败。
curl -s http://localhost:8123/ --data-binary "CREATE DATABASE IF NOT EXISTS prometheus" >/dev/null
curl -s http://localhost:8123/ --data-binary "CREATE TABLE IF NOT EXISTS prometheus.metrics ENGINE = TimeSeries" >/dev/null

# Prometheus HTTP API 是 config.d 挂出来的，单独探一次：只 ping 通而 API 没挂上，
# 后面的查询阶段会全部记成失败，不如在这里就报出来。
if ! curl -sf "http://localhost:8123/prometheus/api/v1/query?query=vector(1)" \
    | grep -q '"status":"success"'; then
  echo "clickhouse /prometheus/api/v1 未就绪：检查 docker/clickhouse 的挂载与 enable_time_series_table" >&2
  docker logs --tail 20 ghc-clickhouse >&2 || true
  exit 1
fi

echo "clickhouse ready on http://localhost:8123 (Prometheus API ok)"
