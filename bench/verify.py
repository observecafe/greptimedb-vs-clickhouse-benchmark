"""Check that everything the generator claims to have sent actually landed.

Completeness is the one number a benchmark cannot fake: every sample the
generator said it committed must be countable in the database. The check is
`count(*)` over the run window when that is affordable, and over a 10-minute
window extrapolated to the whole run when it is not (a 24-hour run at 1.67M
samples/s holds 144 billion rows; nobody runs count(*) on that).

Storage is measured as bytes on disk divided by samples counted, the same
definition as the article's "bytes per sample".

Run: python3 bench/verify.py --config bench/configs/smoke.json --out results/smoke
"""

import argparse
import json
import os
import sys
import time

from bench_core import Client, backend_cfg, ingest_cfg, load_config
from run_ingest import dir_size_bytes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data-home", default=None)
    # 慢引擎（v1.4 narthex：9M 行 count(*) 要 46 秒）上全量 count(*) 会跑十几分钟，
    # 用固定切片外推代替。切片宽度由 config 的 ingest.count_slice_s 或本参数给出。
    ap.add_argument("--slice-seconds", type=int, default=None)
    args = ap.parse_args()

    cfg = load_config(args.config)
    backend = backend_cfg(cfg, "greptime")
    ing = ingest_cfg(cfg, "greptime")
    client = Client(backend["http"], backend["db"], timeout=900)
    table = cfg.get("table", "avalanche_counter_metric_0_0_0_total")
    # With metrics > 1 the logical table only holds one metric's share of the
    # samples, while the generator's totals cover all of them. Count the
    # physical table in that case, otherwise completeness reads ~1/metrics.
    metrics = cfg["workload"].get("metrics", 1)
    count_target = ing.get("physical_table", table) if metrics > 1 else table

    with open(os.path.join(args.out, "ingest_meta.json")) as fh:
        meta = json.load(fh)

    committed, attempted = 0, 0
    samples_path = os.path.join(args.out, "ingest_samples.jsonl")
    if os.path.exists(samples_path):
        with open(samples_path) as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                committed = max(committed, row.get("committed_samples", 0))
                attempted = max(attempted, row.get("attempted", 0))

    # The generator prints its authoritative totals to stdout at exit; prefer
    # them when the stats file is short (old runs written before the final
    # record was emitted).
    log_path = os.path.join(args.out, "ingest.log")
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

    # Flush memtables so the on-disk SST size reflects the whole run instead of
    # whatever happened to be flushed by the auto-flush timer.
    try:
        client.sql(f"ADMIN FLUSH_TABLE('{count_target}')")
    except Exception as exc:  # noqa: BLE001 - storage numbers must not block the run
        print(f"[verify] flush skipped: {exc}")
    # 与 ClickHouse 侧 verify_ch.py 的 OPTIMIZE TABLE ... FINAL 对齐：把 SST 合并到
    # 同一个窗口之后再测读，否则"CH 已整理、G 仍带碎片"会让读性能对比不公平。
    try:
        t0 = time.time()
        client.sql(f"ADMIN COMPACT_TABLE('{count_target}', 'swcs', '86400')")
        print(f"[verify] compact_table {count_target} took {time.time() - t0:.0f}s")
    except Exception as exc:  # noqa: BLE001
        print(f"[verify] compact skipped: {exc}")
    time.sleep(5)

    # Slice counting: a 24-hour run at 1.67M samples/s holds 144B rows, and a
    # slow engine (v1.4 narthex: 9M rows take 46s) makes even a 1-hour full
    # count cost minutes. Either way count one slice and extrapolate, recording
    # the method in verify.json.
    forced_slice = args.slice_seconds or ing.get("count_slice_s")
    rows_total = None
    if forced_slice:
        width = forced_slice
        # Anchor the slice at the end of ingest, not at "now": a slow engine can
        # keep verify waiting long enough (or stop writing early) that the last
        # <width> seconds before now() are empty and the count reads 0.
        ingest_end = float(meta["started_at"]) + float(meta["elapsed_s"])
        offset = max(0, int(time.time() - ingest_end))
        slice_rows = client.sql_one(
            f"SELECT count(*) FROM {count_target} "
            f"WHERE greptime_timestamp >= now() - INTERVAL '{offset + width} seconds' "
            f"AND greptime_timestamp < now() - INTERVAL '{offset} seconds'"
        ) or 0
        expected_slice = meta["series"] * width / meta["interval_s"]
        counted = slice_rows * (meta["elapsed_s"] / width)
        method = f"extrapolated from {width}s slice ({slice_rows} rows)"
    else:
        # count(*) right after a flush can over-report by a few percent while
        # compaction is still rewriting regions (observed +2.6% on a 10M-row
        # table). It settles within seconds, so recount and keep the smallest
        # reading instead of trusting one shot.
        rows_total = client.sql_one(f"SELECT count(*) FROM {count_target}") or 0
        retries = 0
        while committed and rows_total > committed * 1.005 and retries < 3:
            time.sleep(10)
            retries += 1
            again = client.sql_one(f"SELECT count(*) FROM {count_target}") or 0
            print(f"[verify] count(*) {rows_total} > committed, recount #{retries}: {again}")
            if again < rows_total:
                rows_total = again

        if meta["elapsed_s"] > 7200:
            width = 600
            slice_rows = client.sql_one(
                f"SELECT count(*) FROM {count_target} WHERE greptime_timestamp >= "
                f"now() - INTERVAL '{width} seconds'"
            ) or 0
            expected_slice = meta["series"] * width / meta["interval_s"]
            counted = slice_rows * (meta["elapsed_s"] / width)
            method = f"extrapolated from {width}s slice ({slice_rows} rows)"
        else:
            counted = rows_total
            expected_slice = None
            method = f"full count" + (f" (recounted {retries}x)" if retries else "")

    repo_root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(args.config)), "..", ".."))
    # configs carry their own data_home when the run does not use docker/data
    # (v1.4 narthex lands in docker/data-1.4-narthex*), otherwise assume docker/data.
    configured_home = cfg.get("data_home")
    data_home = args.data_home or (
        configured_home if configured_home and os.path.isabs(configured_home)
        else os.path.join(repo_root, configured_home) if configured_home
        else os.path.join(repo_root, "docker", "data")
    )
    data_home = os.path.normpath(data_home)
    disk = {}
    if os.path.isdir(data_home):
        for entry in os.listdir(data_home):
            full = os.path.join(data_home, entry)
            if os.path.isdir(full):
                disk[entry] = dir_size_bytes(full)
        disk["_total"] = dir_size_bytes(data_home)

    expected = meta["series"] * meta["elapsed_s"] / meta["interval_s"]
    sst = disk.get("data", 0)
    wal = disk.get("wal", 0)
    result = {
        "table": table,
        "samples_expected_by_wall_clock": int(expected),
        "samples_generator_attempted": attempted,
        "samples_generator_committed": committed,
        "samples_in_database": int(counted),
        "count_method": method,
        "completeness_vs_committed": (counted / committed) if committed else None,
        "disk_bytes": disk,
        # Two different questions, two different numbers:
        #   sst  - what the data permanently costs on this node
        #   total- what the directory costs right now, WAL included. WAL is a
        #          transient write-ahead buffer bounded by the purge policy, not
        #          by data volume, so it must not be read as storage cost.
        "bytes_per_sample": (sst / counted) if counted else None,
        "bytes_per_sample_total_on_disk": (disk.get("_total", 0) / counted) if counted else None,
        "bytes_per_series": (sst / meta["series"]) if meta["series"] else None,
        "wal_bytes": wal,
        "series": meta["series"],
        "target_samples_per_s": meta["target_samples_per_s"],
        "achieved_samples_per_s": (counted / meta["elapsed_s"]) if meta["elapsed_s"] else None,
    }
    if expected_slice is not None:
        result["expected_rows_in_slice"] = int(expected_slice)

    with open(os.path.join(args.out, "verify.json"), "w") as fh:
        json.dump(result, fh, indent=2)

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
