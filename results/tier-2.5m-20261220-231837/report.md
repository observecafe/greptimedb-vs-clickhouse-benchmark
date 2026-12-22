# Benchmark report - tier-2.5m

- generated: 2026-12-21T00:24:30+0800
- ingest path: `remote_write`

## Ingest

| measure | value |
|---|---|
| active series | 2,500,000 |
| scrape interval | 15 s |
| target rate | 166,667 samples/s |
| committed rate, rolling 60s (median) | 119,398 samples/s |
| committed rate, rolling 60s (p05 / p95) | 31,047 / 161,096 samples/s |
| samples committed by generator | 416,231,337 |
| failed requests | 0 |
| run duration | 3,602 s |
| GreptimeDB container CPU (mean / p95 / max, % of one core) | 452.8 / 790.5 / 844.8 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (full count) | 331,508,081 |
| completeness vs committed | 79.65 % |
| achieved rate | 92,033 samples/s |
| SST data | 6.50 GB |
| WAL (transient, purge-bound) | 1.51 GB |
| whole data directory | 6.32 GB |
| bytes per sample (SST only) | 19.62 B |
| bytes per sample (SST + WAL) | 19.06 B |
| bytes per series (SST only) | 2602 B |

## Query latency, single query (median of timed runs)

| api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|
| promql | q1 | 1 | 5m | 300s | 0.291 s | 0.292 s | 3 |
| promql | q1 | 1 | 5m | 60s | 0.262 s | 0.271 s | 3 |
| promql | q1 | 1,000 | 5m | 300s | 0.463 s | 0.468 s | 3 |
| promql | q1 | 1,000 | 5m | 60s | 0.432 s | 0.457 s | 3 |
| promql | q1 | 25,000 | 5m | 300s | 0.557 s | 1.206 s | 3 |
| promql | q1 | 25,000 | 5m | 60s | 0.475 s | 0.532 s | 3 |
| promql | q1 | 100,000 | 5m | 300s | 2.826 s | 2.904 s | 3 |
| promql | q1 | 100,000 | 5m | 60s | 0.852 s | 0.885 s | 3 |
| promql | q1 | 250,000 | 5m | 300s | 3.990 s | 4.471 s | 3 |
| promql | q1 | 250,000 | 5m | 60s | 1.619 s | 1.673 s | 3 |
| promql | q2 | 100,000 | 5m | 300s | 1.171 s | 1.325 s | 3 |
| promql | q2 | 100,000 | 5m | 60s | 0.891 s | 0.912 s | 3 |
| promql | q2 | 250,000 | 5m | 300s | 2.196 s | 2.248 s | 3 |
| promql | q2 | 250,000 | 5m | 60s | 3.196 s | 3.771 s | 3 |
| promql | q3 | 250,000 | 5m | 300s | 2.184 s | 2.668 s | 3 |
| promql | q3 | 250,000 | 5m | 60s | 3.833 s | 4.094 s | 3 |
| sql | q1 | 1 | 5m | 300s | 0.767 s | 0.993 s | 3 |
| sql | q1 | 1 | 5m | 60s | 0.780 s | 0.889 s | 3 |
| sql | q1 | 1,000 | 5m | 300s | 1.774 s | 1.924 s | 3 |
| sql | q1 | 1,000 | 5m | 60s | 2.128 s | 2.612 s | 3 |
| sql | q1 | 25,000 | 5m | 300s | 1.787 s | 1.804 s | 3 |
| sql | q1 | 25,000 | 5m | 60s | 1.926 s | 2.211 s | 3 |
| sql | q1 | 100,000 | 5m | 300s | 4.057 s | 6.018 s | 3 |
| sql | q1 | 100,000 | 5m | 60s | 3.176 s | 3.465 s | 3 |
| sql | q1 | 250,000 | 5m | 300s | 4.057 s | 5.885 s | 3 |
| sql | q1 | 250,000 | 5m | 60s | 5.061 s | 6.071 s | 3 |
| sql | q2 | 100,000 | 5m | 300s | 3.728 s | 3.917 s | 3 |
| sql | q2 | 100,000 | 5m | 60s | 3.666 s | 4.207 s | 3 |
| sql | q2 | 250,000 | 5m | 300s | 5.445 s | 7.284 s | 3 |
| sql | q2 | 250,000 | 5m | 60s | 3.802 s | 4.978 s | 3 |
| sql | q3 | 250,000 | 5m | 300s | 3.686 s | 3.740 s | 3 |
| sql | q3 | 250,000 | 5m | 60s | 4.762 s | 4.794 s | 3 |

## Concurrency (per-query latency while N copies run at once)

| api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|
| promql | q1 | 1,000 | 1 | 0.452 s | 0.499 s | 5 | 0 |
| promql | q1 | 1,000 | 8 | 2.483 s | 5.257 s | 40 | 0 |
| promql | q1 | 1,000 | 32 | 12.573 s | 16.564 s | 150 | 10 |
| promql | q1 | 1,000 | 128 | 24.728 s | 46.133 s | 287 | 353 |
| promql | q1 | 250,000 | 1 | 3.286 s | 4.276 s | 5 | 0 |
| promql | q1 | 250,000 | 4 | 4.076 s | 4.782 s | 20 | 0 |
| sql | q1 | 1,000 | 1 | 1.150 s | 1.290 s | 5 | 0 |
| sql | q1 | 1,000 | 8 | 1.560 s | 2.386 s | 40 | 0 |
| sql | q1 | 1,000 | 32 | 5.086 s | 7.653 s | 160 | 0 |
| sql | q1 | 1,000 | 128 | 10.745 s | 14.216 s | 640 | 0 |
| sql | q1 | 250,000 | 1 | 0.665 s | 0.934 s | 5 | 0 |
| sql | q1 | 250,000 | 4 | 2.376 s | 3.036 s | 20 | 0 |

每行的 p50/p95 只统计成功的请求；failed 列是被拒绝的次数。拒绝不是超时，是查询内存上限：报错 `Exceeded memory limit`，此时引擎宁可失败也不拖垮进程 —— 这类失败要按"该并发取自该序列范围的容量上界"来读，而不是当成噪声。

## Failed runs

- 3 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 37.5MiB requested, 6
- 1 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 37.6MiB requested, 6
- 5 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 37.7MiB requested, 6
- 46 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 37.8MiB requested, 6
- 18 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 37.9MiB requested, 6
- 2 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 38.0MiB requested, 6
- 19 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 38.3MiB requested, 6
- 96 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 38.4MiB requested, 6
- 13 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 38.5MiB requested, 6
- 22 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 38.6MiB requested, 6
- 40 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.0MiB requested, 6
- 16 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.1MiB requested, 6
- 11 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.2MiB requested, 6
- 15 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.3MiB requested, 6
- 3 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.4MiB requested, 6
- 2 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.6MiB requested, 6
- 12 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.7MiB requested, 6
- 38 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.8MiB requested, 6
- 1 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.9MiB requested, 6

