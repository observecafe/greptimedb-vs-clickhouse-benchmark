# Benchmark report - tier-2.5m

- generated: 2026-12-21T00:24:29+0800
- ingest path: `remote_write`

## Ingest

| measure | value |
|---|---|
| active series | 2,500,000 |
| scrape interval | 15 s |
| target rate | 166,667 samples/s |
| committed rate, rolling 60s (median) | 116,790 samples/s |
| committed rate, rolling 60s (p05 / p95) | 78,325 / 150,065 samples/s |
| samples committed by generator | 414,692,556 |
| failed requests | 0 |
| run duration | 3,602 s |
| GreptimeDB container CPU (mean / p95 / max, % of one core) | 368.0 / 766.0 / 1015.8 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (full count) | 407,904,267 |
| completeness vs committed | 98.36 % |
| achieved rate | 113,242 samples/s |
| SST data | 4.44 GB |
| WAL (transient, purge-bound) | 1.71 GB |
| whole data directory | 6.16 GB |
| bytes per sample (SST only) | 10.87 B |
| bytes per sample (SST + WAL) | 15.09 B |
| bytes per series (SST only) | 1774 B |

## Query latency, single query (median of timed runs)

| api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|
| promql | q1 | 1 | 5m | 300s | 0.158 s | 0.167 s | 3 |
| promql | q1 | 1 | 5m | 60s | 0.169 s | 0.171 s | 3 |
| promql | q1 | 1,000 | 5m | 300s | 0.349 s | 0.379 s | 3 |
| promql | q1 | 1,000 | 5m | 60s | 0.264 s | 0.266 s | 3 |
| promql | q1 | 25,000 | 5m | 300s | 0.618 s | 0.743 s | 3 |
| promql | q1 | 25,000 | 5m | 60s | 0.749 s | 0.808 s | 3 |
| promql | q1 | 100,000 | 5m | 300s | 0.824 s | 1.205 s | 3 |
| promql | q1 | 100,000 | 5m | 60s | 0.927 s | 1.198 s | 3 |
| promql | q1 | 250,000 | 5m | 300s | 1.927 s | 2.551 s | 3 |
| promql | q1 | 250,000 | 5m | 60s | 2.636 s | 2.920 s | 3 |
| promql | q2 | 100,000 | 5m | 300s | 1.005 s | 1.016 s | 3 |
| promql | q2 | 100,000 | 5m | 60s | 1.127 s | 1.708 s | 3 |
| promql | q2 | 250,000 | 5m | 300s | 2.045 s | 5.026 s | 3 |
| promql | q2 | 250,000 | 5m | 60s | 1.837 s | 2.906 s | 3 |
| promql | q3 | 250,000 | 5m | 300s | 2.686 s | 3.221 s | 3 |
| promql | q3 | 250,000 | 5m | 60s | 1.920 s | 1.941 s | 3 |
| sql | q1 | 1 | 5m | 300s | 0.412 s | 0.638 s | 3 |
| sql | q1 | 1 | 5m | 60s | 0.392 s | 0.490 s | 3 |
| sql | q1 | 1,000 | 5m | 300s | 1.274 s | 1.397 s | 3 |
| sql | q1 | 1,000 | 5m | 60s | 0.864 s | 0.954 s | 3 |
| sql | q1 | 25,000 | 5m | 300s | 1.801 s | 1.952 s | 3 |
| sql | q1 | 25,000 | 5m | 60s | 1.689 s | 1.812 s | 3 |
| sql | q1 | 100,000 | 5m | 300s | 3.174 s | 4.491 s | 3 |
| sql | q1 | 100,000 | 5m | 60s | 2.631 s | 2.967 s | 3 |
| sql | q1 | 250,000 | 5m | 300s | 3.867 s | 4.666 s | 3 |
| sql | q1 | 250,000 | 5m | 60s | 4.001 s | 4.100 s | 3 |
| sql | q2 | 100,000 | 5m | 300s | 3.632 s | 4.257 s | 3 |
| sql | q2 | 100,000 | 5m | 60s | 3.744 s | 3.761 s | 3 |
| sql | q2 | 250,000 | 5m | 300s | 3.386 s | 4.445 s | 3 |
| sql | q2 | 250,000 | 5m | 60s | 3.760 s | 3.806 s | 3 |
| sql | q3 | 250,000 | 5m | 300s | 3.700 s | 4.348 s | 3 |
| sql | q3 | 250,000 | 5m | 60s | 3.926 s | 4.002 s | 3 |

## Concurrency (per-query latency while N copies run at once)

| api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|
| promql | q1 | 1,000 | 1 | 0.545 s | 0.869 s | 5 | 0 |
| promql | q1 | 1,000 | 8 | 2.274 s | 4.143 s | 40 | 0 |
| promql | q1 | 1,000 | 32 | 6.032 s | 7.074 s | 133 | 27 |
| promql | q1 | 1,000 | 128 | 8.059 s | 9.726 s | 140 | 500 |
| promql | q1 | 250,000 | 1 | 1.088 s | 1.423 s | 5 | 0 |
| promql | q1 | 250,000 | 4 | 2.855 s | 4.706 s | 20 | 0 |
| sql | q1 | 1,000 | 1 | 0.988 s | 1.494 s | 5 | 0 |
| sql | q1 | 1,000 | 8 | 0.947 s | 1.403 s | 40 | 0 |
| sql | q1 | 1,000 | 32 | 2.618 s | 3.687 s | 160 | 0 |
| sql | q1 | 1,000 | 128 | 9.383 s | 12.123 s | 521 | 119 |
| sql | q1 | 250,000 | 1 | 0.457 s | 0.576 s | 5 | 0 |
| sql | q1 | 250,000 | 4 | 1.869 s | 2.631 s | 20 | 0 |

每行的 p50/p95 只统计成功的请求；failed 列是被拒绝的次数。拒绝不是超时，是查询内存上限：报错 `Exceeded memory limit`，此时引擎宁可失败也不拖垮进程 —— 这类失败要按"该并发取自该序列范围的容量上界"来读，而不是当成噪声。

## Failed runs

- 1 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 36.5MiB requested, 5
- 5 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 37.5MiB requested, 5
- 6 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 37.8MiB requested, 5
- 2 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 38.1MiB requested, 5
- 27 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 38.6MiB requested, 5
- 79 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 38.7MiB requested, 5
- 2 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 38.8MiB requested, 5
- 180 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.1MiB requested, 5
- 103 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.3MiB requested, 5
- 86 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.4MiB requested, 5
- 6 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.5MiB requested, 5
- 15 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.6MiB requested, 5
- 5 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.7MiB requested, 5
- 10 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.8MiB requested, 5
- 50 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 37.5MiB requested, 5.8GiB
- 3 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 37.5MiB requested, 5.9GiB
- 3 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 37.8MiB requested, 5.8GiB
- 1 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 37.8MiB requested, 5.9GiB
- 8 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 38.6MiB requested, 5.9GiB
- 13 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 39.4MiB requested, 5.8GiB
- 8 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 39.4MiB requested, 5.9GiB
- 25 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 39.7MiB requested, 5.8GiB
- 8 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 39.7MiB requested, 5.9GiB

