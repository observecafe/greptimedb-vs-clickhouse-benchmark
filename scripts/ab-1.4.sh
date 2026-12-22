#!/usr/bin/env bash
# 1.4 beta 归因测试：同一份 100 万序列负载分别写入
#   1) narthex_min  - 官方最小示例 (sst_format=narthex，无 inverted index)
#   2) parquet14    - 与 1.3.3 完全相同的 Parquet 物理表选项
# 各写 150 秒后量一次 count(*) / q1 SQL / q1 PromQL(默认与原生)，
# 用来分离「1.4 版本」和「narthex 存储格式」两个变量。
set -uo pipefail
cd "$(dirname "$0")/.."

run_write() {
  local db="$1" table="$2"
  echo "== write $db ($table)"
  ./bin/datagen -pods 100 -pods-per-service 25 -series-per-pod 1000 -metrics 10 \
    -label-keys 20 -interval 15s -workers 12 -batch-bytes 4194304 -duration 150s \
    -stats-out "/tmp/dg-${db}.jsonl" \
    -remote-write-url "http://localhost:4000/v1/prometheus/write?db=${db}&physical_table=${table}" \
    2>&1 | tail -3
}

measure() {
  local db="$1" table="$2" label="$3"
  python3 - "$db" "$table" "$label" <<'PY'
import sys, time
sys.path.insert(0, "bench")
from bench_core import Client
db, table, label = sys.argv[1], sys.argv[2], sys.argv[3]
c = Client("http://localhost:4000", db, timeout=600)
t0 = time.perf_counter()
rows, _ = c.sql(f"SELECT count(*) FROM {table}")
print(f"[{label}] count(*) = {rows[0][0]:,} in {time.perf_counter()-t0:.1f}s")
M = "avalanche_counter_metric_0_0_0_total"
q1 = f"""
WITH per_series AS (
  SELECT service, series_id,
         date_bin(INTERVAL '300 seconds', greptime_timestamp, TIMESTAMP '1970-01-01 00:00:00') AS t,
         (max(greptime_value) - min(greptime_value)) / 300.0 AS rate
  FROM {M}
  WHERE greptime_timestamp >= now() - INTERVAL '3600 seconds' AND pod = 'avalanche-0'
  GROUP BY service, series_id, t
)
SELECT service, t, sum(rate) FROM per_series GROUP BY service, t ORDER BY t
"""
for i in range(2):
    r, w = c.sql(q1)
    print(f"[{label}] q1 SQL 1k series: {w*1000:.0f} ms ({len(r)} rows)")
now = time.time()
for name, params in (("default", None), ("native", {"experimental_narthex": "true"})):
    for scope, matcher in (("1k", '{pod="avalanche-0"}'), ("all", "")):
        q = f"sum by (service) (rate({M}{matcher}[300s]))"
        try:
            pts, w = c.promql_range(q, now - 3600, now, 300, timeout=600, params=params)
            print(f"[{label}] q1 PromQL {name} {scope}: {w*1000:.0f} ms ({pts} points)")
        except Exception as exc:
            print(f"[{label}] q1 PromQL {name} {scope}: ERROR {exc}")
PY
}

run_write narthex_min narthex_min
measure narthex_min narthex_min "narthex-min"

run_write parquet14 parquet14_metrics
measure parquet14 parquet14_metrics "parquet-1.4"
