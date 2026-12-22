# Benchmark report - tier-1m-1.4-narthex

- generated: 2026-12-22T20:37:53+0800
- ingest path: `remote_write`

## Ingest

| measure | value |
|---|---|
| active series | 1,000,000 |
| scrape interval | 15 s |
| target rate | 66,667 samples/s |
| committed rate, rolling 60s (median) | 60,451 samples/s |
| committed rate, rolling 60s (p05 / p95) | 0 / 75,518 samples/s |
| samples committed by generator | 154,464,188 |
| failed requests | 180 |
| run duration | 3,602 s |
| GreptimeDB container CPU (mean / p95 / max, % of one core) | 673.2 / 802.5 / 869.6 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (extrapolated from 300s slice (15217 rows)) | 182,708 |
| completeness vs committed | 0.12 % |
| achieved rate | 51 samples/s |
| SST data | 18.24 GB |
| WAL (transient, purge-bound) | 1.66 GB |
| whole data directory | 19.90 GB |
| bytes per sample (SST only) | 99808.37 B |
| bytes per sample (SST + WAL) | 108893.67 B |
| bytes per series (SST only) | 18236 B |

## Query latency, single query (median of timed runs)

| api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|
| promql_native | q1 | 1 | 5m | 60s | 3.223 s | 6.637 s | 2 |
| promql_native | q1 | 1,000 | 5m | 60s | 5.779 s | 23.763 s | 2 |
| promql_native | q1 | 25,000 | 5m | 60s | 6.706 s | 28.323 s | 2 |
| promql_native | q1 | 100,000 | 5m | 60s | 14.285 s | 18.882 s | 2 |
| promql_native | q1 | 250,000 | 5m | 60s | 15.620 s | 18.380 s | 2 |
| promql_native | q2 | 100,000 | 5m | 60s | 13.964 s | 15.154 s | 2 |
| promql_native | q2 | 250,000 | 5m | 60s | 17.083 s | 18.939 s | 2 |
| promql_native | q3 | 250,000 | 5m | 60s | 17.119 s | 24.950 s | 2 |
| sql | q1 | 1 | 5m | 60s | 3.761 s | 5.277 s | 2 |
| sql | q1 | 1,000 | 5m | 60s | 12.681 s | 27.980 s | 2 |
| sql | q1 | 25,000 | 5m | 60s | 28.850 s | 34.254 s | 2 |
| sql | q1 | 100,000 | 5m | 60s | 56.247 s | 73.156 s | 2 |
| sql | q1 | 250,000 | 5m | 60s | 33.058 s | 63.761 s | 2 |
| sql | q2 | 100,000 | 5m | 60s | 61.386 s | 82.908 s | 2 |
| sql | q2 | 250,000 | 5m | 60s | 42.198 s | 61.980 s | 2 |
| sql | q3 | 250,000 | 5m | 60s | 43.832 s | 57.091 s | 2 |

## Concurrency (per-query latency while N copies run at once)

| api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|
| promql_native | q1 | 1,000 | 1 | 5.254 s | 8.409 s | 2 | 0 |
| promql_native | q1 | 1,000 | 8 | 20.625 s | 28.328 s | 16 | 0 |
| promql_native | q1 | 1,000 | 128 | 22.460 s | 23.918 s | 256 | 0 |
| promql_native | q1 | 250,000 | 1 | 0.043 s | 0.056 s | 2 | 0 |
| sql | q1 | 1,000 | 1 | 36.181 s | 50.078 s | 2 | 0 |
| sql | q1 | 1,000 | 8 | 136.917 s | 138.340 s | 16 | 0 |
| sql | q1 | 1,000 | 128 | 104.036 s | 114.341 s | 127 | 129 |
| sql | q1 | 250,000 | 1 | 0.045 s | 0.053 s | 2 | 0 |

每行的 p50/p95 只统计成功的请求；failed 列是被拒绝的次数。拒绝不是超时，是查询内存上限：报错 `Exceeded memory limit`，此时引擎宁可失败也不拖垮进程 —— 这类失败要按"该并发取自该序列范围的容量上界"来读，而不是当成噪声。

## Failed runs

- 64 x promql_native q1 @1000: timed out
- 7 x sql q1 @1000: [Errno 54] Connection reset by peer
- 186 x sql q1 @1000: timed out

