# Benchmark report - smoke

- generated: 2026-12-20T20:06:41+0800
- ingest path: `remote_write`

## Ingest

| measure | value |
|---|---|
| active series | 250,000 |
| scrape interval | 15 s |
| target rate | 16,667 samples/s |
| committed rate, rolling 60s (median) | 16,667 samples/s |
| committed rate, rolling 60s (p05 / p95) | 15,385 / 19,231 samples/s |
| samples committed by generator | 10,000,000 |
| failed requests | 0 |
| run duration | 602 s |
| GreptimeDB container CPU (mean / p95 / max, % of one core) | 153.7 / 1003.4 / 1106.5 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (full count) | 10,000,000 |
| completeness vs committed | 100.00 % |
| achieved rate | 16,610 samples/s |
| SST data | 0.20 GB |
| WAL (transient, purge-bound) | 1.21 GB |
| whole data directory | 1.41 GB |
| bytes per sample (SST only) | 19.58 B |
| bytes per sample (SST + WAL) | 141.29 B |
| bytes per series (SST only) | 783 B |

## Query latency, single query (median of timed runs)

| api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|
| promql | q1 | 1 | 2m | 300s | 0.112 s | 0.113 s | 2 |
| promql | q1 | 1 | 2m | 60s | 0.143 s | 0.186 s | 2 |
| promql | q1 | 1,000 | 2m | 300s | 0.140 s | 0.145 s | 2 |
| promql | q1 | 1,000 | 2m | 60s | 0.174 s | 0.360 s | 2 |
| promql | q1 | 25,000 | 2m | 300s | 0.246 s | 0.253 s | 2 |
| promql | q1 | 25,000 | 2m | 60s | 0.394 s | 0.404 s | 2 |
| promql | q1 | 100,000 | 2m | 300s | 0.346 s | 0.431 s | 2 |
| promql | q1 | 100,000 | 2m | 60s | 0.462 s | 0.467 s | 2 |
| promql | q1 | 250,000 | 2m | 300s | 0.536 s | 0.569 s | 2 |
| promql | q1 | 250,000 | 2m | 60s | 0.531 s | 0.541 s | 2 |
| promql | q2 | 100,000 | 2m | 300s | 0.369 s | 0.386 s | 2 |
| promql | q2 | 100,000 | 2m | 60s | 0.474 s | 0.479 s | 2 |
| promql | q2 | 250,000 | 2m | 300s | 0.534 s | 0.540 s | 2 |
| promql | q2 | 250,000 | 2m | 60s | 0.534 s | 0.556 s | 2 |
| promql | q3 | 250,000 | 2m | 300s | 0.607 s | 0.645 s | 2 |
| promql | q3 | 250,000 | 2m | 60s | 0.743 s | 0.749 s | 2 |
| sql | q1 | 1 | 2m | 300s | 0.359 s | 0.377 s | 2 |
| sql | q1 | 1 | 2m | 60s | 0.156 s | 0.158 s | 2 |
| sql | q1 | 1,000 | 2m | 300s | 0.328 s | 0.336 s | 2 |
| sql | q1 | 1,000 | 2m | 60s | 0.325 s | 0.352 s | 2 |
| sql | q1 | 25,000 | 2m | 300s | 0.471 s | 0.474 s | 2 |
| sql | q1 | 25,000 | 2m | 60s | 0.474 s | 0.486 s | 2 |
| sql | q1 | 100,000 | 2m | 300s | 0.825 s | 0.826 s | 2 |
| sql | q1 | 100,000 | 2m | 60s | 0.784 s | 0.800 s | 2 |
| sql | q1 | 250,000 | 2m | 300s | 0.881 s | 0.882 s | 2 |
| sql | q1 | 250,000 | 2m | 60s | 0.928 s | 0.929 s | 2 |
| sql | q2 | 100,000 | 2m | 300s | 0.929 s | 0.952 s | 2 |
| sql | q2 | 100,000 | 2m | 60s | 0.880 s | 0.893 s | 2 |
| sql | q2 | 250,000 | 2m | 300s | 0.918 s | 0.941 s | 2 |
| sql | q2 | 250,000 | 2m | 60s | 0.873 s | 0.881 s | 2 |
| sql | q3 | 250,000 | 2m | 300s | 0.917 s | 1.012 s | 2 |
| sql | q3 | 250,000 | 2m | 60s | 0.769 s | 0.787 s | 2 |

## Concurrency (per-query latency while N copies run at once)

| api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|
| promql | q1 | 1,000 | 1 | 0.313 s | 0.319 s | 3 | 0 |
| promql | q1 | 1,000 | 8 | 0.605 s | 0.831 s | 24 | 0 |
| promql | q1 | 1,000 | 32 | 1.953 s | 2.341 s | 96 | 0 |
| promql | q1 | 1,000 | 128 | 4.690 s | 5.769 s | 181 | 203 |
| promql | q1 | 250,000 | 1 | 0.618 s | 0.709 s | 3 | 0 |
| promql | q1 | 250,000 | 4 | 2.162 s | 2.496 s | 12 | 0 |
| sql | q1 | 1,000 | 1 | 0.320 s | 0.338 s | 3 | 0 |
| sql | q1 | 1,000 | 8 | 0.553 s | 0.572 s | 24 | 0 |
| sql | q1 | 1,000 | 32 | 1.518 s | 2.652 s | 96 | 0 |
| sql | q1 | 1,000 | 128 | 5.881 s | 7.894 s | 312 | 72 |
| sql | q1 | 250,000 | 1 | 0.669 s | 0.863 s | 3 | 0 |
| sql | q1 | 250,000 | 4 | 0.932 s | 0.973 s | 12 | 0 |

每行的 p50/p95 只统计成功的请求；failed 列是被拒绝的次数。拒绝不是超时，是查询内存上限：报错 `Exceeded memory limit`，此时引擎宁可失败也不拖垮进程 —— 这类失败要按"该并发取自该序列范围的容量上界"来读，而不是当成噪声。

## Failed runs

- 111 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 35.1MiB requested, 1
- 5 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 35.2MiB requested, 1
- 1 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 35.3MiB requested, 1
- 3 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 36.3MiB requested, 1
- 83 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.5MiB requested, 1
- 5 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 215.4KiB requested, 1.9Gi
- 66 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 35.2MiB requested, 1.9GiB
- 1 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 35.3MiB requested, 1.9GiB

