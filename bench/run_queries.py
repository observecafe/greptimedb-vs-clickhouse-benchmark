"""Run the query matrix while ingest is still going, and record every latency.

Phases:
  1. single queries   - each (api, query, scope, range) run once untimed, then
                        `repeat` timed runs; the median of those is reported.
  2. concurrency      - N copies at once. For 1,000 series each copy reads a
                        different metric; for larger scopes each copy shifts its
                        time window by one step, so no two copies run the same
                        query (same rule the article used).

Output: one CSV row per timed run, so percentiles can be recomputed later
without rerunning anything.

Run: python3 bench/run_queries.py --config bench/configs/smoke.json \
        --out results/smoke --ingest-start-epoch 1797763000
"""

import argparse
import csv
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from bench_core import Client, GreptimeError, load_config, summarise
from queries import QUERIES, QUERY_SCOPES, SCOPES


def build(api, name, cfg, scope, lookback_s, step_s, metric_index=0, window_shift=0):
    workload = cfg["workload"]
    sql_builder, promql_builder = QUERIES[name]
    sql_pred, promql_match = SCOPES[scope]
    end = time.time() - window_shift
    start = end - lookback_s
    if api == "sql":
        text = sql_builder(cfg["table"], sql_pred, lookback_s, step_s)
        if window_shift:
            # keep copies distinct without changing the scanned row count
            text = text.replace(
                f"INTERVAL '{lookback_s} seconds'",
                f"INTERVAL '{lookback_s + window_shift} seconds'",
            )
        return text, None
    metric = f"avalanche_counter_metric_{metric_index}_0_0_total"
    window = f"{step_s}s"
    return promql_builder(metric, promql_match, window), (start, end, step_s)


def run_once(api, text, rng, client, timeout):
    if api == "sql":
        rows, wall = client.sql(text, timeout=timeout)
        return wall, len(rows)
    start, end, step = rng
    points, wall = client.promql_range(text, start, end, step, timeout=timeout)
    return wall, points


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True, help="results directory")
    ap.add_argument("--ingest-start-epoch", type=float, default=None)
    ap.add_argument("--skip-concurrency", action="store_true")
    args = ap.parse_args()

    cfg = load_config(args.config)
    client = Client(cfg["greptime"]["http"], cfg["greptime"]["db"])
    qcfg = cfg["queries"]
    timeout = qcfg.get("timeout_s", 120)
    repeat = qcfg.get("repeat", 2)

    os.makedirs(args.out, exist_ok=True)
    csv_path = os.path.join(args.out, "queries.csv")
    footer_path = os.path.join(args.out, "queries_summary.txt")
    started = args.ingest_start_epoch or qcfg.get("ingest_start_epoch") or time.time()
    elapsed = max(60.0, time.time() - started)

    handle = open(csv_path, "w", newline="")
    writer = csv.writer(handle)
    writer.writerow(
        [
            "api", "query", "scope_series", "lookback_s", "step_s",
            "phase", "concurrency", "copy", "run", "latency_s", "points", "status",
            "distinct_windows",
        ]
    )

    def record(api, query, scope, lookback, step, phase, conc, copy, run, latency, points, status,
               distinct=False):
        writer.writerow(
            [api, query, scope, int(lookback), step, phase, conc, copy, run,
             f"{latency:.4f}", points, status, 1 if distinct else 0]
        )
        handle.flush()

    print(f"[queries] writing {csv_path}")
    for rng_cfg in qcfg["ranges"]:
        lookback = min(rng_cfg["lookback_s"], elapsed)
        step = rng_cfg["step_s"]
        clamped = " (clamped to available data)" if lookback < rng_cfg["lookback_s"] else ""
        print(f"[queries] range {rng_cfg['name']}: lookback {lookback:.0f}s step {step}s{clamped}")
        for api in qcfg["apis"]:
            for name, scopes in QUERY_SCOPES.items():
                for scope in scopes:
                    text, rng = build(api, name, cfg, scope, lookback, step)
                    try:  # warm-up, not timed
                        run_once(api, text, rng, client, timeout)
                    except (GreptimeError, OSError) as exc:
                        record(api, name, scope, lookback, step, "warmup", 1, 0, 0, 0, 0, str(exc)[:120])
                        print(f"  ! {api} {name} @{scope}: {exc}")
                        continue
                    lats = []
                    for run in range(repeat):
                        try:
                            wall, points = run_once(api, text, rng, client, timeout)
                            record(api, name, scope, lookback, step, "single", 1, 0, run, wall, points, "ok")
                            lats.append(wall)
                        except (GreptimeError, OSError) as exc:
                            record(api, name, scope, lookback, step, "single", 1, 0, run, 0, 0, str(exc)[:120])
                    if lats:
                        stats = summarise(lats)
                        print(f"  {api:6s} {name} @{scope:>6d} series  p50={stats['p50'] * 1000:8.1f} ms")

    if not args.skip_concurrency:
        print("[queries] concurrency phase")
        for level_cfg in qcfg["concurrency"]:
            conc = level_cfg["copies"]
            scope = level_cfg["scope_series"]
            for api in qcfg["apis"]:
                metric_count = cfg["workload"]["metrics"]
                texts = []
                for copy in range(conc):
                    if scope <= 1000 and metric_count > 1:
                        text, rng = build(api, level_cfg["query"], cfg, scope,
                                          min(1800, max(60, elapsed / 2)), 300,
                                          metric_index=copy % metric_count)
                    else:
                        # Half the available window, capped at 30 min: leaves
                        # room to slide copies back without scanning nothing.
                        lookback = min(1800, max(60, elapsed / 2))
                        # Shift each copy back by one step, but never further
                        # than the data allows: a window that starts before the
                        # first sample scans nothing and reports a fake fast
                        # query. When the shift collapses to zero the copies are
                        # identical, and the CSV says so in the `distinct`
                        # column instead of pretending otherwise.
                        max_shift = max(0, int(elapsed - lookback))
                        shift = min(copy * 300, max_shift)
                        text, rng = build(api, level_cfg["query"], cfg, scope,
                                          lookback, 300, window_shift=shift)
                    texts.append((text, rng, shift if scope > 1000 else 0))

                def one(copy):
                    text, rng, _shift = texts[copy]
                    t0 = time.perf_counter()
                    try:
                        wall, points = run_once(api, text, rng, client, timeout)
                        return copy, wall, points, "ok"
                    except (GreptimeError, OSError) as exc:
                        return copy, time.perf_counter() - t0, 0, str(exc)[:120]

                for round_no in range(level_cfg.get("rounds", 3)):
                    names = f"{conc} copies x {scope} series"
                    with ThreadPoolExecutor(max_workers=conc) as pool:
                        results = list(pool.map(one, range(conc)))
                    lats = []
                    for copy, wall, points, status in results:
                        shift = texts[copy][2]
                        record(api, level_cfg["query"], scope, min(3600, elapsed), 300,
                               "concurrency", conc, copy, round_no, wall, points, status,
                               distinct=shift > 0 or scope <= 1000)
                        if status == "ok":
                            lats.append(wall)
                    if lats:
                        print(f"  {api:6s} {names:32s} median={sorted(lats)[len(lats) // 2] * 1000:8.1f} ms")

    handle.close()
    with open(footer_path, "w") as fh:
        fh.write(f"rows: {sum(1 for _ in open(csv_path)) - 1}\n")
        fh.write(f"finished: {time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print(f"[queries] done -> {csv_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
