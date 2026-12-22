"""Turn the raw CSVs of a run into one markdown report.

Nothing here recomputes anything expensive: it only groups the per-run latencies
that run_queries.py already recorded, so a report can be regenerated after the
fact (or after dropping a suspicious run).

Run: python3 bench/report.py --out results/smoke
"""

import argparse
import csv
import json
import os
import sys
from collections import defaultdict

from bench_core import pctl


BACKEND_LABEL = {"greptime": "GreptimeDB", "clickhouse": "ClickHouse"}


def backend_of(row):
    """老 CSV 没有 backend 列，一律按 GreptimeDB 读。"""
    return BACKEND_LABEL.get(row.get("backend") or "greptime", row.get("backend"))


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def fmt(value, digits=3, suffix=""):
    if value is None or value == "" or value != value:
        return "-"
    if isinstance(value, str):
        return value
    return f"{value:.{digits}f}{suffix}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    queries = read_csv(os.path.join(args.out, "queries.csv"))
    system = read_csv(os.path.join(args.out, "system.csv"))

    meta = {}
    meta_path = os.path.join(args.out, "ingest_meta.json")
    if os.path.exists(meta_path):
        with open(meta_path) as fh:
            meta = json.load(fh)

    verify = {}
    verify_path = os.path.join(args.out, "verify.json")
    if os.path.exists(verify_path):
        with open(verify_path) as fh:
            verify = json.load(fh)

    # ---- ingest summary
    samples = []
    samples_path = os.path.join(args.out, "ingest_samples.jsonl")
    if os.path.exists(samples_path):
        with open(samples_path) as fh:
            for line in fh:
                try:
                    samples.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    # Rolling 60s committed rate. The generator flushes once per scrape
    # interval, so 5s windows alternate between 0 and interval-worth of samples;
    # a 60s window is the shortest one that averages that out honestly.
    steady = []
    for i, row in enumerate(samples):
        base = None
        for j in range(i - 1, -1, -1):
            if row["elapsed_s"] - samples[j]["elapsed_s"] >= 60:
                base = samples[j]
                break
        if base and row["elapsed_s"] - base["elapsed_s"] > 0:
            delta = row.get("committed_samples", 0) - base.get("committed_samples", 0)
            steady.append(delta / (row["elapsed_s"] - base["elapsed_s"]))
    committed = max((s.get("committed_samples", 0) for s in samples), default=0)
    failed = max((s.get("failed_requests", 0) for s in samples), default=0)
    # verify.json parses the generator's exit line, which is authoritative when
    # the stats file is missing its final record.
    committed = max(committed, verify.get("samples_generator_committed") or 0)
    failed = max(failed, 0)

    cpu = [float(r["container_cpu_pct"]) for r in system if r.get("container_cpu_pct") not in ("", None)]
    # verify.json 里带 engine 字段时（目前只有 ClickHouse 那条链路会写）用它命名，
    # 否则沿用 GreptimeDB，历史结果目录的报告不会变。
    engine = verify.get("engine", "")
    backend = "ClickHouse" if engine.startswith("clickhouse") else "GreptimeDB"

    lines = []
    add = lines.append
    add(f"# Benchmark report - {meta.get('config', os.path.basename(args.out))}")
    add("")
    add(f"- generated: {__import__('time').strftime('%Y-%m-%dT%H:%M:%S%z')}")
    add(f"- ingest path: `{meta.get('path', 'unknown')}`")
    add("")

    add("## Ingest")
    add("")
    add("| measure | value |")
    add("|---|---|")
    add(f"| active series | {meta.get('series', '-'):,} |")
    add(f"| scrape interval | {meta.get('interval_s', '-')} s |")
    add(f"| target rate | {meta.get('target_samples_per_s', 0):,.0f} samples/s |")
    if steady:
        add(f"| committed rate, rolling 60s (median) | {pctl(steady, 0.5):,.0f} samples/s |")
        add(f"| committed rate, rolling 60s (p05 / p95) | {pctl(steady, 0.05):,.0f} / {pctl(steady, 0.95):,.0f} samples/s |")
    add(f"| samples committed by generator | {committed:,} |")
    add(f"| failed requests | {failed:,} |")
    add(f"| run duration | {meta.get('elapsed_s', 0):,.0f} s |")
    if cpu:
        # Ingest arrives in scrape-sized bursts, so the median 5s sample is
        # near idle and says nothing useful; report the mean and the burst peak.
        add(f"| {backend} container CPU (mean / p95 / max, % of one core) | "
            f"{sum(cpu) / len(cpu):.1f} / {pctl(cpu, 0.95):.1f} / {max(cpu):.1f} |")
    add("")

    if verify:
        add("## Completeness and storage")
        add("")
        add("| measure | value |")
        add("|---|---|")
        add(f"| samples in database ({verify.get('count_method', '')}) | {verify.get('samples_in_database', 0):,} |")
        add(f"| completeness vs committed | {fmt((verify.get('completeness_vs_committed') or 0) * 100, 2, ' %')} |")
        add(f"| achieved rate | {verify.get('achieved_samples_per_s', 0):,.0f} samples/s |")
        disk = verify.get("disk_bytes") or {}
        add(f"| SST data | {(disk.get('data') or 0) / 1e9:.2f} GB |")
        add(f"| WAL (transient, purge-bound) | {(disk.get('wal') or 0) / 1e9:.2f} GB |")
        add(f"| whole data directory | {disk.get('_total', 0) / 1e9:.2f} GB |")
        add(f"| bytes per sample (SST only) | {fmt(verify.get('bytes_per_sample'), 2, ' B')} |")
        add(f"| bytes per sample (SST + WAL) | {fmt(verify.get('bytes_per_sample_total_on_disk'), 2, ' B')} |")
        add(f"| bytes per series (SST only) | {fmt(verify.get('bytes_per_series'), 0, ' B')} |")
        add("")

    # ---- single query latency
    single = defaultdict(list)
    for row in queries:
        if row["phase"] == "single" and row["status"] == "ok":
            key = (backend_of(row), row["api"], row["query"], int(row["scope_series"]),
                   int(row["lookback_s"]), int(row["step_s"]))
            single[key].append(float(row["latency_s"]))
    if single:
        add("## Query latency, single query (median of timed runs)")
        add("")
        add("| backend | api | query | series | lookback | step | p50 | p95 | runs |")
        add("|---|---|---|---|---|---|---|---|---|")
        for key in sorted(single, key=lambda k: (k[0], k[1], k[2], k[3], -k[4])):
            backend_name, api, query, scope, lookback, step = key
            vals = single[key]
            add(
                f"| {backend_name} | {api} | {query} | {scope:,} | {lookback / 60:.0f}m | {step}s | "
                f"{fmt(pctl(vals, 0.5), 3, ' s')} | {fmt(pctl(vals, 0.95), 3, ' s')} | {len(vals)} |"
            )
        add("")

    # ---- concurrency
    conc = defaultdict(list)
    conc_fail = defaultdict(int)
    for row in queries:
        if row["phase"] != "concurrency":
            continue
        key = (backend_of(row), row["api"], row["query"], int(row["scope_series"]),
               int(row["concurrency"]))
        if row["status"] == "ok":
            conc[key].append(float(row["latency_s"]))
        else:
            conc_fail[key] += 1
    if conc:
        add("## Concurrency (per-query latency while N copies run at once)")
        add("")
        add("| backend | api | query | series | copies at once | p50 | p95 | ok runs | failed |")
        add("|---|---|---|---|---|---|---|---|---|")
        for key in sorted(conc, key=lambda k: (k[0], k[1], k[2], k[3], k[4])):
            backend_name, api, query, scope, level = key
            vals = conc[key]
            add(
                f"| {backend_name} | {api} | {query} | {scope:,} | {level} | "
                f"{fmt(pctl(vals, 0.5), 3, ' s')} | {fmt(pctl(vals, 0.95), 3, ' s')} | "
                f"{len(vals)} | {conc_fail.get(key, 0)} |"
            )
        add("")
        if conc_fail:
            add(
                "每行的 p50/p95 只统计成功的请求；failed 列是被拒绝的次数。"
                "拒绝不是超时，是查询内存上限：报错 `Exceeded memory limit`，"
                "此时引擎宁可失败也不拖垮进程 —— 这类失败要按"
                "\"该并发取自该序列范围的容量上界\"来读，而不是当成噪声。"
            )
            add("")

    errors = defaultdict(int)
    for row in queries:
        if row["status"] != "ok":
            errors[f"{backend_of(row)} {row['api']} {row['query']} @{row['scope_series']}: "
                   f"{row['status'][:80]}"] += 1
    if errors:
        add("## Failed runs")
        add("")
        for key, count in sorted(errors.items()):
            add(f"- {count} x {key}")
        add("")

    report = "\n".join(lines) + "\n"
    out_path = os.path.join(args.out, "report.md")
    with open(out_path, "w") as fh:
        fh.write(report)
    print(report)
    print(f"[report] written to {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
