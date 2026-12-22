"""Create the metric-engine physical tables used by the two ingest paths.

Why bother pre-creating them instead of letting GreptimeDB auto-create:

  * options are fixed at creation time (index type, float encoding) and the
    auto-created default table has none of them;
  * the time index precision has to be chosen before the first sample;
  * path A (remote write) and path B (OTLP) must not share storage, otherwise
    bytes/sample from one path pollutes the other.

v1.4 beta's experimental Narthex format (config `ingest.sst_format = "narthex"`)
uses the documented minimal DDL instead: Narthex carries its own series index
and column encoding, so the Parquet-only options (inverted index, byte-stream
split float encoding) are left out on purpose.

Run: python3 bench/create_schema.py --config bench/configs/smoke.json
"""

import argparse
import sys

from bench_core import Client, backend_cfg, ingest_cfg, load_config

PHYSICAL_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS {table} (
  greptime_timestamp TIMESTAMP(3) NOT NULL,
  greptime_value DOUBLE NULL,
  TIME INDEX (greptime_timestamp)
)
ENGINE = metric
WITH (
  "physical_metric_table" = "",
  "index.type" = "inverted",
  "experimental_sst_float_field_encoding" = "byte_stream_split",
  ttl = "7d"
)
"""

# docs: user-guide/ingest-data/for-observability/prometheus → 写入 Narthex
NARTHEX_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS {table} (
  greptime_timestamp TIMESTAMP(3) TIME INDEX,
  greptime_value DOUBLE
)
ENGINE = metric
WITH (
  physical_metric_table = '',
  sst_format = 'narthex'
)
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    args = ap.parse_args()

    cfg = load_config(args.config)
    backend = backend_cfg(cfg, "greptime")
    ing = ingest_cfg(cfg, "greptime")
    client = Client(backend["http"], backend["db"])
    # Narthex 物理表只能有一个值列，且 remote write 会拒绝把已有 Parquet 物理表
    # 转成 narthex，所以这条链路用独立数据库（OTLP 表不参与）。
    sst_format = ing.get("sst_format")
    _, wall = Client(backend["http"], "public").sql(
        f"CREATE DATABASE IF NOT EXISTS {backend['db']}"
    )
    print(f"[schema] database {backend['db']} ready in {wall * 1000:.0f} ms")
    tables = [ing["physical_table"]]
    if sst_format:
        ddl_template = NARTHEX_TABLE_DDL
    else:
        if ing.get("otlp_physical_table"):
            tables.append(ing["otlp_physical_table"])
        ddl_template = PHYSICAL_TABLE_DDL

    for table in tables:
        _, wall = client.sql(ddl_template.format(table=table))
        shown = client.sql_one(f"SHOW CREATE TABLE {table}")
        print(f"[schema] {table} ready in {wall * 1000:.0f} ms")
        print(shown)


if __name__ == "__main__":
    sys.exit(main())
