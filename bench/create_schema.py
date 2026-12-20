"""Create the metric-engine physical tables used by the two ingest paths.

Why bother pre-creating them instead of letting GreptimeDB auto-create:

  * options are fixed at creation time (index type, float encoding) and the
    auto-created default table has none of them;
  * the time index precision has to be chosen before the first sample;
  * path A (remote write) and path B (OTLP) must not share storage, otherwise
    bytes/sample from one path pollutes the other.

Run: python3 bench/create_schema.py --config bench/configs/smoke.json
"""

import argparse
import sys

from bench_core import Client, load_config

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    args = ap.parse_args()

    cfg = load_config(args.config)
    client = Client(cfg["greptime"]["http"], cfg["greptime"]["db"])

    for table in (cfg["ingest"]["physical_table"], cfg["ingest"]["otlp_physical_table"]):
        ddl = PHYSICAL_TABLE_DDL.format(table=table)
        _, wall = client.sql(ddl)
        shown = client.sql_one(f"SHOW CREATE TABLE {table}")
        print(f"[schema] {table} ready in {wall * 1000:.0f} ms")
        print(shown)


if __name__ == "__main__":
    sys.exit(main())
