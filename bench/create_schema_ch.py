"""ClickHouse 侧建表：TimeSeries 引擎（原生 Prometheus 模型）。

26.12 的 PromQL 只在 TimeSeries 表上求值 —— 这张表不是"换一种表布局"，
而是 PromQL 通路的必要条件。表本身不存数据，样本/标签/指标族分别落在
引擎自动创建的三张内部表里（详见 docs/promql-benchmark.md）。

前置条件（docker/clickhouse/ 下已随仓库提供）：
  * users.d: enable_time_series_table = 1
  * config.d: /prometheus/api/v1 前缀挂 prometheus_api_v1 handler，
    database=prometheus、table=metrics

Run: python3 bench/create_schema_ch.py --config bench/configs/promql-smoke.json
"""

import argparse
import sys

from bench_core import load_config
from ch_core import ClickHouseClient

DDL = "CREATE TABLE IF NOT EXISTS {db}.{table} ENGINE = TimeSeries"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--backend", default="clickhouse")
    args = ap.parse_args()

    cfg = load_config(args.config)
    backend = next(b for b in cfg["backends"] if b["name"] == args.backend)
    db = backend.get("db", "prometheus")
    table = backend.get("table", "metrics")
    client = ClickHouseClient(backend["http"], "default", timeout=120)

    wall = client.execute(f"CREATE DATABASE IF NOT EXISTS {db}")
    print(f"[schema-ch] database {db} ready in {wall * 1000:.0f} ms")
    wall = client.execute(DDL.format(db=db, table=table))
    print(f"[schema-ch] {db}.{table} (TimeSeries) ready in {wall * 1000:.0f} ms")

    print(client.query_text(f"DESCRIBE {db}.{table}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
