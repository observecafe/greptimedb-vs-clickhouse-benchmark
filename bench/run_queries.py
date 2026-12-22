"""在灌数进行中跑 PromQL 查询矩阵，两个后端用同一套用例、同一份 CSV。

设计约束（也是这一版最重要的改动）：

  * 用例只有 PromQL，没有 SQL。表达式由 bench/queries.py 生成，两边逐字相同；
  * 两个后端都通过各自的 Prometheus HTTP API `/api/v1/query_range` 执行，
    请求参数、超时、点数统计口径完全一致，CSV 里唯一的差别是 `backend` 列；
  * 每个后端单独跑一遍矩阵（数据是各自灌的），所以同一 (query, scope, range)
    的两行可以直接相减/相除。

Phase:
  1. single queries - 每条先不计时跑一次预热，再 `repeat` 次计时，报告 p50；
  2. concurrency    - N 份同时打。1,000 序列档让每份打不同 metric；更大档位
                      每份把时间窗口往前挪一个 step，避免 N 个完全相同的查询。

Output: 每次计时一行 CSV，事后可重算百分位。

Run: python3 bench/run_queries.py --config bench/configs/promql-smoke.json \
        --out results/promql-smoke --ingest-start-epoch 1797763000
"""

import argparse
import csv
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from bench_core import Client, GreptimeError, load_config, summarise
from ch_core import ClickHouseClient, ClickHouseError
from queries import METRIC, QUERY_SCOPES, build, metric_for_copy

BACKEND_LABEL = {"greptime": "GreptimeDB", "clickhouse": "ClickHouse"}


def make_client(backend, timeout):
    if backend["type"] == "clickhouse":
        return ClickHouseClient(backend["http"], backend.get("db", "default"),
                                timeout=timeout,
                                promql_base=backend.get("promql_base"))
    return Client(backend["http"], backend.get("db", "public"), timeout=timeout)


def backends_of(cfg):
    """兼容旧配置：没有 backends 列表时，按单后端 GreptimeDB 处理。"""
    if cfg.get("backends"):
        return cfg["backends"]
    g = cfg.get("greptime") or {}
    return [{"name": "greptime", "type": "greptime",
             "http": g.get("http", "http://localhost:4000"), "db": g.get("db", "public")}]


def run_once(client, text, rng, timeout, params=None):
    start, end, step = rng
    points, wall = client.promql_range(text, start, end, step, timeout=timeout, params=params)
    return wall, points


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True, help="results directory")
    ap.add_argument("--backend", default=None, help="只跑某个后端（默认全部）")
    ap.add_argument("--ingest-start-epoch", type=float, default=None)
    ap.add_argument("--skip-concurrency", action="store_true")
    ap.add_argument("--anchor", type=float, default=None,
                    help="静态数据：全局锚点（覆盖 backend 的 anchor_epoch）")
    args = ap.parse_args()

    cfg = load_config(args.config)
    qcfg = cfg["queries"]
    timeout = qcfg.get("timeout_s", 300)
    repeat = qcfg.get("repeat", 3)
    metric_count = cfg["workload"]["metrics"]

    backends = [b for b in backends_of(cfg)
                if args.backend in (None, b["name"])]
    if not backends:
        print(f"[queries] no backend matches {args.backend!r}", file=sys.stderr)
        return 2

    os.makedirs(args.out, exist_ok=True)
    csv_path = os.path.join(args.out, "queries.csv")
    footer_path = os.path.join(args.out, "queries_summary.txt")
    # 静态数据模式：两个数据集都已经灌满、不再写入，查询窗口必须锚定在
    # 各自最后一个样本的时间戳上，否则 end=now() 会落在数据之外，查询会
    # 以"返回 0 个点、耗时 2 ms"被记成好成绩。
    static = bool(qcfg.get("static")) or args.anchor is not None
    started = args.ingest_start_epoch or qcfg.get("ingest_start_epoch") or time.time()
    elapsed = float("inf") if static else max(60.0, time.time() - started)

    handle = open(csv_path, "w", newline="")
    writer = csv.writer(handle)
    writer.writerow(
        [
            "backend", "api", "query", "scope_series", "lookback_s", "step_s",
            "phase", "concurrency", "copy", "run", "latency_s", "points", "status",
            "distinct_windows",
        ]
    )

    def record(backend, query, scope, lookback, step, phase, conc, copy, run, latency, points,
               status, distinct=False):
        writer.writerow(
            [backend, "promql", query, scope, int(lookback), step, phase, conc, copy, run,
             f"{latency:.4f}", points, status, 1 if distinct else 0]
        )
        handle.flush()

    print(f"[queries] writing {csv_path}")
    for backend in backends:
        name = backend["name"]
        client = make_client(backend, timeout)
        print(f"[queries] backend {name} -> {backend['http']}")
        params = qcfg.get("params") if name == "greptime" else None
        anchor = args.anchor or (float(backend.get("anchor_epoch") or 0.0) if static else time.time())
        if static and anchor <= 0:
            record(name, "probe", 0, 0, 0, "probe", 1, 0, 0, 0, 0,
                   "static anchor missing (set backend.anchor_epoch)")
            print(f"  ! {name}: 静态模式缺少 anchor_epoch")
            continue
        # 每个后端前先确认 Prometheus API 通，避免把"端点没挂出来"记成慢查询。
        try:
            client.promql_range("vector(1)", anchor - 60, anchor, 60, timeout=30)
            if static:  # 锚点上真的还有数据，才值得开始计时
                points, _ = client.promql_range(
                    f"count({METRIC})", anchor - 120, anchor, 60, timeout=120, params=params)
                if points <= 0:
                    record(name, "probe", 0, 0, 0, "probe", 1, 0, 0, 0, 0,
                           f"no data around static anchor {anchor:.0f}")
                    print(f"  ! {name}: 锚点 {anchor:.0f} 附近没有数据")
                    continue
                print(f"[queries] {name}: static anchor {anchor:.0f} "
                      f"({time.strftime('%Y-%m-%d %H:%M:%SZ', time.gmtime(anchor))})")
        except (GreptimeError, ClickHouseError, OSError) as exc:
            record(name, "probe", 0, 0, 0, "probe", 1, 0, 0, 0, 0, f"promql probe failed: {exc}")
            print(f"  ! {name}: Prometheus API 不可用：{exc}")
            continue

        for rng_cfg in qcfg["ranges"]:
            # 两个数据集密度可能不同（写入吞吐不同），按后端覆盖窗口可以把
            # "扫描的样本数"对齐，而不是强行让两边扫不同量的数据。
            override = rng_cfg.get("lookback_override") or {}
            lookback = min(override.get(name, rng_cfg["lookback_s"]), elapsed)
            step = rng_cfg["step_s"]
            # rate() 的窗口默认等于 step；窗口比抓取间隔还小（例如 step=15s 对
            # 15s 抓取）时窗口里只剩 1 个点，rate 会返回空结果且要扫完全部序列。
            window = int(rng_cfg.get("window_s", step))
            clamped = " (clamped to available data)" if lookback < rng_cfg["lookback_s"] else ""
            print(f"[queries] range {rng_cfg['name']}: lookback {lookback:.0f}s step {step}s "
                  f"window {window}s{clamped}")
            for qname, scopes in QUERY_SCOPES.items():
                for scope in scopes:
                    text, _matcher = build(qname, scope, f"{window}s")
                    end = anchor
                    rng = (end - lookback, end, step)
                    try:  # warm-up, not timed
                        run_once(client, text, rng, timeout, params)
                    except (GreptimeError, ClickHouseError, OSError) as exc:
                        record(name, qname, scope, lookback, step, "warmup", 1, 0, 0, 0, 0,
                               str(exc)[:120])
                        print(f"  ! {name} {qname} @{scope}: {exc}")
                        continue
                    lats = []
                    for run in range(repeat):
                        try:
                            wall, points = run_once(client, text, rng, timeout, params)
                            record(name, qname, scope, lookback, step, "single", 1, 0, run,
                                   wall, points, "ok")
                            lats.append(wall)
                        except (GreptimeError, ClickHouseError, OSError) as exc:
                            record(name, qname, scope, lookback, step, "single", 1, 0, run,
                                   0, 0, str(exc)[:120])
                    if lats:
                        stats = summarise(lats)
                        print(f"  {name:10s} {qname} @{scope:>6d} series  "
                              f"p50={stats['p50'] * 1000:8.1f} ms")

    if not args.skip_concurrency:
        print("[queries] concurrency phase")
        for level_cfg in qcfg["concurrency"]:
            conc = level_cfg["copies"]
            scope = level_cfg["scope_series"]
            for backend in backends:
                name = backend["name"]
                client = make_client(backend, timeout)
                params = qcfg.get("params") if name == "greptime" else None
                anchor = args.anchor or (float(backend.get("anchor_epoch") or 0.0) if static else time.time())
                conc_lb = int(qcfg.get("concurrency_lookback_s", 1800))
                conc_lb = int((qcfg.get("concurrency_lookback_override") or {}).get(name, conc_lb))
                lookback = conc_lb if static else min(conc_lb, max(60, elapsed / 2))
                # 每份 copy 的 (promql, 窗口)
                copies = []
                for copy in range(conc):
                    if scope <= 1000 and metric_count > 1:
                        metric = metric_for_copy(copy, metric_count)
                        text, _ = build(level_cfg["query"], scope, "300s", metric=metric)
                        copies.append((text, lookback, 0, True))
                    else:
                        # 静态数据的窗口最多往回挪一个 lookback，保证整段
                        # 窗口仍落在数据集里（数据集比 2×1800s 长）。
                        max_shift = lookback if static else max(0, int(elapsed - lookback))
                        shift = min(copy * 300, max_shift)
                        # 窗口整体后移：end 往前挪 shift 秒，扫描行数不变。
                        text, _ = build(level_cfg["query"], scope, "300s")
                        copies.append((text, lookback, shift, shift > 0))

                def one(copy):
                    text, lb, shift, _distinct = copies[copy]
                    end = anchor - shift
                    t0 = time.perf_counter()
                    try:
                        points, wall = client.promql_range(text, end - lb, end, 300,
                                                           timeout=timeout, params=params)
                        return copy, wall, points, "ok"
                    except (GreptimeError, ClickHouseError, OSError) as exc:
                        return copy, time.perf_counter() - t0, 0, str(exc)[:120]

                for round_no in range(level_cfg.get("rounds", 3)):
                    label = f"{conc} copies x {scope} series"
                    with ThreadPoolExecutor(max_workers=conc) as pool:
                        results = list(pool.map(one, range(conc)))
                    lats = []
                    for copy, wall, points, status in results:
                        distinct = copies[copy][3]
                        record(name, level_cfg["query"], scope, lookback if static else min(3600, elapsed), 300,
                               "concurrency", conc, copy, round_no, wall, points, status,
                               distinct=distinct)
                        if status == "ok":
                            lats.append(wall)
                    if lats:
                        print(f"  {name:10s} {label:32s} "
                              f"median={sorted(lats)[len(lats) // 2] * 1000:8.1f} ms")

    handle.close()
    with open(footer_path, "w") as fh:
        fh.write(f"rows: {sum(1 for _ in open(csv_path)) - 1}\n")
        fh.write(f"finished: {time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print(f"[queries] done -> {csv_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
