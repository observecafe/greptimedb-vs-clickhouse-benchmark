"""Drive the load generator and record what the box was doing meanwhile.

Three streams land in the results directory:

  ingest_samples.jsonl  per-5s committed rate reported by the generator itself
  system.csv            docker CPU%/memory of the database container, plus
                        on-disk bytes of the data home, sampled every 5s
  ingest_meta.json      start/end epoch, workload shape, target rate

`ingest_meta.json` matters: the query runner clamps a 6-hour range to however
much data actually exists, and the verifier needs the expected sample count.

Run: python3 bench/run_ingest.py --config bench/configs/smoke.json --out results/smoke
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time

from bench_core import backend_cfg, ingest_cfg, load_config

DOCKER_FALLBACK = "/Applications/Docker.app/Contents/Resources/bin/docker"


def docker_bin():
    found = shutil.which("docker")
    if found:
        return found
    return DOCKER_FALLBACK


def dir_size_bytes(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--backend", default="greptime", help="greptime / clickhouse")
    ap.add_argument("--duration-override", type=int, default=None)
    ap.add_argument("--no-system-sampling", action="store_true")
    args = ap.parse_args()

    cfg = load_config(args.config)
    wl = cfg["workload"]
    backend = backend_cfg(cfg, args.backend)
    ing = ingest_cfg(cfg, args.backend)
    os.makedirs(args.out, exist_ok=True)

    duration = args.duration_override or ing["duration_s"]
    series = wl["pods"] * wl["series_per_pod"] * wl["metrics"]
    target = series / wl["interval_s"]

    gen = [
        ing["binary"],
        "-pods", str(wl["pods"]),
        "-pods-per-service", str(wl.get("pods_per_service", 25)),
        "-series-per-pod", str(wl["series_per_pod"]),
        "-metrics", str(wl["metrics"]),
        "-label-keys", str(wl["label_keys"]),
        "-interval", f"{wl['interval_s']}s",
        "-workers", str(ing.get("workers", 0)),
        "-batch-bytes", str(ing.get("batch_bytes", 4194304)),
        "-duration", f"{duration}s",
        "-stats-out", os.path.join(args.out, "ingest_samples.jsonl"),
    ]
    # 两个后端走同一条 remote write 协议（protobuf + snappy），只有端点不同：
    # GreptimeDB 是 /v1/prometheus/write?db=...&physical_table=...，
    # ClickHouse 是 /prometheus/api/v1/write（库表固定在该 handler 配置里）。
    url = ing.get("remote_write_url") or ing.get("url")
    if not url:
        raise SystemExit(f"backend {args.backend!r} has no remote write url")
    gen += ["-remote-write-url", url]
    print("[ingest] " + " ".join(gen))

    stop = threading.Event()
    t0 = time.time()
    meta = {
        "config": cfg["name"],
        "backend": args.backend,
        "series": series,
        "target_samples_per_s": target,
        "interval_s": wl["interval_s"],
        "duration_s": duration,
        "started_at": t0,
        "path": "remote_write",
        "state": "running",
    }
    # Written before the first sample so a concurrent query runner can clamp its
    # time ranges to the data that exists so far.
    with open(os.path.join(args.out, "ingest_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=2)

    proc = subprocess.Popen(gen, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def tail_output():
        # Mirror the generator's own log into the run directory: a benchmark
        # whose evidence only exists on someone's terminal is not evidence.
        log_path = os.path.join(args.out, "ingest.log")
        with open(log_path, "a") as log:
            for line in proc.stdout:
                log.write(line)
                log.flush()
                sys.stdout.write("  gen| " + line)
                sys.stdout.flush()
        proc.stdout.close()

    threading.Thread(target=tail_output, daemon=True).start()

    data_home = cfg.get("data_home", os.path.join(os.path.dirname(os.path.abspath(args.config)),
                                                  "..", "..", "docker", "data"))
    data_home = os.path.normpath(data_home)
    # 每个后端各自的容器名与数据目录，未配置时沿用历史默认（GreptimeDB）。
    container = backend.get("container", cfg.get("container", "ghc-greptimedb"))
    if backend.get("data_home"):
        data_home = os.path.normpath(backend["data_home"])

    def sample_system():
        path = os.path.join(args.out, "system.csv")
        with open(path, "w") as fh:
            fh.write("ts,elapsed_s,container_cpu_pct,container_mem_mb,data_bytes\n")
            while not stop.wait(5):
                cpu, mem = "", ""
                if not args.no_system_sampling:
                    try:
                        out = subprocess.run(
                            [docker_bin(), "stats", "--no-stream", "--format", "{{json .}}", container],
                            capture_output=True, text=True, timeout=20,
                        ).stdout.strip()
                        if out:
                            row = json.loads(out.splitlines()[-1])
                            cpu = row.get("CPUPerc", "").rstrip("%")
                            mem = row.get("MemUsage", "").split("/")[0].strip()
                    except Exception as exc:  # never let sampling kill a run
                        cpu, mem = "", ""
                        print(f"  [system] sample failed: {exc}")
                size = dir_size_bytes(data_home) if os.path.isdir(data_home) else ""
                fh.write(f"{int(time.time())},{time.time() - t0:.0f},{cpu},{mem},{size}\n")
                fh.flush()

    if not args.no_system_sampling:
        threading.Thread(target=sample_system, daemon=True).start()

    rc = proc.wait()
    stop.set()
    t1 = time.time()

    meta.update(
        {
            "finished_at": t1,
            "elapsed_s": t1 - t0,
            "exit_code": rc,
            "state": "finished",
        }
    )
    with open(os.path.join(args.out, "ingest_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=2)
    print(f"[ingest] finished in {t1 - t0:.0f}s (exit {rc})")
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
