"""ClickHouse 侧（TimeSeries 引擎）的完整性与存储成本，输出与 verify.py 同结构。

TimeSeries 表不直接存样本，`SELECT ... FROM prometheus.metrics` 看到的是
引擎把三张内部表拼出来的"虚拟表"：

  * 样本数：`sum(length(samples))`，等价于 MergeTree 时代的 count(*)；
  * 序列数：`count()`，每行一个 tagset；
  * 磁盘：`system.parts` 里该库所有 active part 之和（samples + recentsamples
    + tags + metricfamilies）。recentsamples 是"最近样本"的缓存表（后台会往
    samples 归并），把它的字节算进来是偏保守的读法，报告里会注明。

OPTIMIZE ... FINAL 在 TimeSeries 表上只收敛 samples 系列表，不保证
recentsamples 被合并，所以 `optimize_final` 只是"尽力而为"的标记。

Run: python3 bench/verify_ch.py --config bench/configs/promql-smoke.json --out results/promql-ch
"""

import argparse
import json
import os
import sys

from bench_core import backend_cfg, load_config
from ch_core import ClickHouseClient


def read_generator_totals(out_dir):
    """从生成器自己记的两份账里取 committed / attempted，取最大值。"""
    committed, attempted = 0, 0
    samples_path = os.path.join(out_dir, "ingest_samples.jsonl")
    if os.path.exists(samples_path):
        with open(samples_path) as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                committed = max(committed, row.get("committed_samples", 0))
                attempted = max(attempted, row.get("attempted", 0))

    log_path = os.path.join(out_dir, "ingest.log")
    if os.path.exists(log_path):
        with open(log_path, errors="replace") as fh:
            for raw in fh:
                if "done: attempted=" not in raw:
                    continue
                parts = raw.split("done: attempted=")[1].split()
                try:
                    attempted = max(attempted, int(parts[0]))
                    committed = max(committed, int(parts[1].split("=")[1]))
                except (IndexError, ValueError):
                    pass
    return committed, attempted


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--optimize-timeout", type=int, default=1800,
                    help="OPTIMIZE TABLE ... FINAL 的等待上限（秒）")
    args = ap.parse_args()

    cfg = load_config(args.config)
    backend = backend_cfg(cfg, "clickhouse")
    client = ClickHouseClient(backend["http"], "default", timeout=900)
    db = backend.get("db", "prometheus")
    table = backend.get("table", "metrics")
    qualified = f"{db}.{table}"

    with open(os.path.join(args.out, "ingest_meta.json")) as fh:
        meta = json.load(fh)
    committed, attempted = read_generator_totals(args.out)

    optimized = True
    try:
        wall = client.execute(f"OPTIMIZE TABLE {qualified} FINAL", timeout=args.optimize_timeout)
        print(f"[verify-ch] OPTIMIZE TABLE {qualified} FINAL in {wall:.0f}s")
    except Exception as exc:  # noqa: BLE001 - 存储数字不能因为合并没做完就丢掉
        optimized = False
        print(f"[verify-ch] optimize skipped: {exc}")

    # count() 在 TimeSeries 表上数的是物理行（同一序列在合并前会分散在多个
    # part 里，实测能读到 2 倍），序列数要用 uniqExact(metric_name, tags)。
    samples, series_in_db = client.query(
        f"SELECT sum(length(samples)), uniqExact(metric_name, tags) FROM {qualified}", timeout=1800
    )[0][0]
    samples = int(samples or 0)
    series_in_db = int(series_in_db or 0)

    disk_bytes, uncompressed_bytes, parts_active = client.query(
        "SELECT sum(bytes_on_disk), sum(data_uncompressed_bytes), count() "
        "FROM system.parts "
        f"WHERE database = '{db}' AND active"
    )[0][0]
    disk_bytes = int(disk_bytes or 0)
    uncompressed_bytes = int(uncompressed_bytes or 0)
    parts_active = int(parts_active or 0)

    disk = {
        "data": disk_bytes,  # samples + recentsamples + tags + metricfamilies
        "wal": 0,            # TimeSeries 引擎没有独立 WAL 目录
        "logs": 0,
        "metadata": 0,
        "_total": disk_bytes,
    }

    expected = meta["series"] * meta["elapsed_s"] / meta["interval_s"]
    result = {
        "table": qualified,
        "engine": "clickhouse-timeseries",
        "clickhouse_version": client.sql_one("SELECT version()"),
        "samples_expected_by_wall_clock": int(expected),
        "samples_generator_attempted": attempted,
        "samples_generator_committed": committed,
        "samples_in_database": samples,
        "series_in_database": series_in_db,
        "count_method": "sum(length(samples)) over TimeSeries table",
        "completeness_vs_committed": (samples / committed) if committed else None,
        "disk_bytes": disk,
        "bytes_per_sample": (disk_bytes / samples) if samples else None,
        "bytes_per_sample_total_on_disk": (disk_bytes / samples) if samples else None,
        "bytes_per_series": (disk_bytes / meta["series"]) if meta["series"] else None,
        "wal_bytes": 0,
        "series": meta["series"],
        "target_samples_per_s": meta["target_samples_per_s"],
        "achieved_samples_per_s": (samples / meta["elapsed_s"]) if meta["elapsed_s"] else None,
        "optimize_final": optimized,
        "active_parts": parts_active,
        "uncompressed_bytes": uncompressed_bytes,
    }

    with open(os.path.join(args.out, "verify.json"), "w") as fh:
        json.dump(result, fh, indent=2)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
