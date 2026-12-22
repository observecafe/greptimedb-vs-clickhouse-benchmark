# Benchmark report - promql-1m

- generated: 2026-12-23T00:35:10+0800
- ingest path: `remote_write`

## Ingest

| measure | value |
|---|---|
| active series | 1,000,000 |
| scrape interval | 15 s |
| target rate | 66,667 samples/s |
| committed rate, rolling 60s (median) | 61,556 samples/s |
| committed rate, rolling 60s (p05 / p95) | 32,318 / 70,553 samples/s |
| samples committed by generator | 200,951,087 |
| failed requests | 0 |
| run duration | 3,602 s |
| ClickHouse container CPU (mean / p95 / max, % of one core) | 564.1 / 668.7 / 722.4 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (sum(length(samples)) over TimeSeries table) | 196,098,913 |
| completeness vs committed | 97.59 % |
| achieved rate | 54,441 samples/s |
| SST data | 2.95 GB |
| WAL (transient, purge-bound) | 0.00 GB |
| whole data directory | 2.95 GB |
| bytes per sample (SST only) | 15.03 B |
| bytes per sample (SST + WAL) | 15.03 B |
| bytes per series (SST only) | 2947 B |

## Query latency, single query (median of timed runs)

| backend | api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|---|
| ClickHouse | promql | q1 | 1 | 45m | 60s | 0.042 s | 0.078 s | 3 |
| ClickHouse | promql | q1 | 1 | 5m | 15s | 0.034 s | 0.036 s | 3 |
| ClickHouse | promql | q1 | 1,000 | 45m | 60s | 0.170 s | 0.203 s | 3 |
| ClickHouse | promql | q1 | 1,000 | 5m | 15s | 0.165 s | 0.174 s | 3 |
| ClickHouse | promql | q1 | 25,000 | 45m | 60s | 0.392 s | 0.520 s | 3 |
| ClickHouse | promql | q1 | 25,000 | 5m | 15s | 0.251 s | 0.294 s | 3 |
| ClickHouse | promql | q1 | 100,000 | 45m | 60s | 0.729 s | 0.804 s | 3 |
| ClickHouse | promql | q1 | 100,000 | 5m | 15s | 0.432 s | 0.494 s | 3 |
| ClickHouse | promql | q1 | 250,000 | 45m | 60s | 0.579 s | 0.588 s | 3 |
| ClickHouse | promql | q1 | 250,000 | 5m | 15s | 0.414 s | 0.468 s | 3 |
| ClickHouse | promql | q2 | 100,000 | 45m | 60s | 0.605 s | 0.629 s | 3 |
| ClickHouse | promql | q2 | 100,000 | 5m | 15s | 0.558 s | 0.607 s | 3 |
| ClickHouse | promql | q2 | 250,000 | 45m | 60s | 0.591 s | 0.627 s | 3 |
| ClickHouse | promql | q2 | 250,000 | 5m | 15s | 0.464 s | 0.549 s | 3 |
| ClickHouse | promql | q3 | 250,000 | 45m | 60s | 0.735 s | 0.764 s | 3 |
| ClickHouse | promql | q3 | 250,000 | 5m | 15s | 0.578 s | 0.626 s | 3 |
| GreptimeDB | promql | q1 | 1 | 37m | 60s | 0.026 s | 0.038 s | 3 |
| GreptimeDB | promql | q1 | 1 | 4m | 15s | 0.014 s | 0.023 s | 3 |
| GreptimeDB | promql | q1 | 1,000 | 37m | 60s | 0.605 s | 0.626 s | 3 |
| GreptimeDB | promql | q1 | 1,000 | 4m | 15s | 0.194 s | 0.200 s | 3 |
| GreptimeDB | promql | q1 | 25,000 | 37m | 60s | 0.945 s | 1.101 s | 3 |
| GreptimeDB | promql | q1 | 25,000 | 4m | 15s | 0.799 s | 0.833 s | 3 |
| GreptimeDB | promql | q1 | 100,000 | 37m | 60s | 3.083 s | 3.097 s | 3 |
| GreptimeDB | promql | q1 | 100,000 | 4m | 15s | 3.031 s | 3.041 s | 3 |
| GreptimeDB | promql | q1 | 250,000 | 37m | 60s | 3.120 s | 3.204 s | 3 |
| GreptimeDB | promql | q1 | 250,000 | 4m | 15s | 2.926 s | 2.951 s | 3 |
| GreptimeDB | promql | q2 | 100,000 | 37m | 60s | 3.049 s | 3.110 s | 3 |
| GreptimeDB | promql | q2 | 100,000 | 4m | 15s | 3.264 s | 3.359 s | 3 |
| GreptimeDB | promql | q2 | 250,000 | 37m | 60s | 3.249 s | 3.296 s | 3 |
| GreptimeDB | promql | q2 | 250,000 | 4m | 15s | 3.164 s | 4.152 s | 3 |
| GreptimeDB | promql | q3 | 250,000 | 37m | 60s | 3.081 s | 3.142 s | 3 |
| GreptimeDB | promql | q3 | 250,000 | 4m | 15s | 3.027 s | 3.047 s | 3 |

## Concurrency (per-query latency while N copies run at once)

| backend | api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|---|
| ClickHouse | promql | q1 | 1,000 | 1 | 0.180 s | 0.196 s | 5 | 0 |
| ClickHouse | promql | q1 | 1,000 | 8 | 1.250 s | 2.928 s | 40 | 0 |
| ClickHouse | promql | q1 | 1,000 | 32 | 3.009 s | 4.147 s | 160 | 0 |
| ClickHouse | promql | q1 | 1,000 | 128 | 11.105 s | 13.515 s | 640 | 0 |
| ClickHouse | promql | q1 | 250,000 | 1 | 0.739 s | 1.160 s | 5 | 0 |
| ClickHouse | promql | q1 | 250,000 | 4 | 1.633 s | 2.084 s | 20 | 0 |
| GreptimeDB | promql | q1 | 1,000 | 1 | 0.046 s | 0.141 s | 5 | 0 |
| GreptimeDB | promql | q1 | 1,000 | 8 | 0.355 s | 3.633 s | 40 | 0 |
| GreptimeDB | promql | q1 | 1,000 | 32 | 1.221 s | 1.827 s | 160 | 0 |
| GreptimeDB | promql | q1 | 1,000 | 128 | 18.817 s | 19.941 s | 640 | 0 |
| GreptimeDB | promql | q1 | 250,000 | 1 | 0.920 s | 1.472 s | 5 | 0 |
| GreptimeDB | promql | q1 | 250,000 | 4 | 2.189 s | 3.140 s | 20 | 0 |

