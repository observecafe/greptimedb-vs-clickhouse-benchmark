# Benchmark report - tier-1m

- generated: 2026-12-22T01:55:15+0800
- ingest path: `remote_write`

## Ingest

| measure | value |
|---|---|
| active series | 1,000,000 |
| scrape interval | 15 s |
| target rate | 66,667 samples/s |
| committed rate, rolling 60s (median) | 66,667 samples/s |
| committed rate, rolling 60s (p05 / p95) | 61,538 / 76,923 samples/s |
| samples committed by generator | 239,749,998 |
| failed requests | 0 |
| run duration | 3,602 s |
| GreptimeDB container CPU (mean / p95 / max, % of one core) | 114.0 / 507.6 / 800.3 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (full count) | 239,000,000 |
| completeness vs committed | 99.69 % |
| achieved rate | 66,351 samples/s |
| SST data | 2.63 GB |
| WAL (transient, purge-bound) | 1.63 GB |
| whole data directory | 4.26 GB |
| bytes per sample (SST only) | 11.00 B |
| bytes per sample (SST + WAL) | 17.82 B |
| bytes per series (SST only) | 2629 B |

## Query latency, single query (median of timed runs)

| api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|
| promql | q1 | 1 | 5m | 300s | 0.032 s | 0.035 s | 3 |
| promql | q1 | 1 | 5m | 60s | 0.119 s | 0.119 s | 3 |
| promql | q1 | 1,000 | 5m | 300s | 0.170 s | 0.211 s | 3 |
| promql | q1 | 1,000 | 5m | 60s | 0.134 s | 0.141 s | 3 |
| promql | q1 | 25,000 | 5m | 300s | 0.422 s | 0.430 s | 3 |
| promql | q1 | 25,000 | 5m | 60s | 0.233 s | 0.234 s | 3 |
| promql | q1 | 100,000 | 5m | 300s | 0.501 s | 0.502 s | 3 |
| promql | q1 | 100,000 | 5m | 60s | 0.444 s | 0.454 s | 3 |
| promql | q1 | 250,000 | 5m | 300s | 0.427 s | 0.431 s | 3 |
| promql | q1 | 250,000 | 5m | 60s | 0.806 s | 0.909 s | 3 |
| promql | q2 | 100,000 | 5m | 300s | 0.533 s | 0.534 s | 3 |
| promql | q2 | 100,000 | 5m | 60s | 0.581 s | 0.679 s | 3 |
| promql | q2 | 250,000 | 5m | 300s | 0.455 s | 0.494 s | 3 |
| promql | q2 | 250,000 | 5m | 60s | 0.389 s | 0.393 s | 3 |
| promql | q3 | 250,000 | 5m | 300s | 0.515 s | 0.575 s | 3 |
| promql | q3 | 250,000 | 5m | 60s | 0.467 s | 0.482 s | 3 |
| sql | q1 | 1 | 5m | 300s | 0.154 s | 0.182 s | 3 |
| sql | q1 | 1 | 5m | 60s | 0.171 s | 0.172 s | 3 |
| sql | q1 | 1,000 | 5m | 300s | 0.343 s | 0.356 s | 3 |
| sql | q1 | 1,000 | 5m | 60s | 0.310 s | 0.312 s | 3 |
| sql | q1 | 25,000 | 5m | 300s | 0.635 s | 0.808 s | 3 |
| sql | q1 | 25,000 | 5m | 60s | 0.702 s | 0.757 s | 3 |
| sql | q1 | 100,000 | 5m | 300s | 1.038 s | 1.072 s | 3 |
| sql | q1 | 100,000 | 5m | 60s | 1.100 s | 1.136 s | 3 |
| sql | q1 | 250,000 | 5m | 300s | 1.058 s | 1.117 s | 3 |
| sql | q1 | 250,000 | 5m | 60s | 1.130 s | 1.131 s | 3 |
| sql | q2 | 100,000 | 5m | 300s | 1.311 s | 1.406 s | 3 |
| sql | q2 | 100,000 | 5m | 60s | 1.319 s | 1.372 s | 3 |
| sql | q2 | 250,000 | 5m | 300s | 1.134 s | 1.150 s | 3 |
| sql | q2 | 250,000 | 5m | 60s | 1.229 s | 1.233 s | 3 |
| sql | q3 | 250,000 | 5m | 300s | 1.118 s | 1.266 s | 3 |
| sql | q3 | 250,000 | 5m | 60s | 1.115 s | 1.140 s | 3 |

## Concurrency (per-query latency while N copies run at once)

| api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|
| promql | q1 | 1,000 | 1 | 0.139 s | 0.187 s | 5 | 0 |
| promql | q1 | 1,000 | 8 | 0.366 s | 0.565 s | 40 | 0 |
| promql | q1 | 1,000 | 32 | 1.855 s | 2.636 s | 160 | 0 |
| promql | q1 | 1,000 | 128 | 4.912 s | 5.376 s | 324 | 316 |
| promql | q1 | 250,000 | 1 | 0.515 s | 0.613 s | 5 | 0 |
| promql | q1 | 250,000 | 4 | 0.649 s | 1.273 s | 20 | 0 |
| sql | q1 | 1,000 | 1 | 0.247 s | 0.254 s | 5 | 0 |
| sql | q1 | 1,000 | 8 | 0.272 s | 0.283 s | 40 | 0 |
| sql | q1 | 1,000 | 32 | 1.288 s | 1.891 s | 160 | 0 |
| sql | q1 | 1,000 | 128 | 6.036 s | 10.808 s | 579 | 61 |
| sql | q1 | 250,000 | 1 | 0.607 s | 0.711 s | 5 | 0 |
| sql | q1 | 250,000 | 4 | 1.305 s | 1.539 s | 20 | 0 |

每行的 p50/p95 只统计成功的请求；failed 列是被拒绝的次数。拒绝不是超时，是查询内存上限：报错 `Exceeded memory limit`，此时引擎宁可失败也不拖垮进程 —— 这类失败要按"该并发取自该序列范围的容量上界"来读，而不是当成噪声。

## Failed runs

- 276 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 30.5MiB requested, 6
- 4 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 33.8MiB requested, 6
- 1 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 35.0MiB requested, 6
- 16 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 35.1MiB requested, 6
- 1 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 36.2MiB requested, 6
- 11 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 36.3MiB requested, 6
- 7 x promql q1 @1000: HTTP 500: {"status":"error","error":"Exceeded memory limit: 39.5MiB requested, 6
- 41 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 30.5MiB requested, 6.0GiB
- 11 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 35.1MiB requested, 6.0GiB
- 8 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 38.6MiB requested, 6.0GiB
- 1 x sql q1 @1000: HTTP 500: {"code":3001,"error":"Exceeded memory limit: 39.5MiB requested, 6.0GiB

