# Benchmark report - promql-smoke

- generated: 2026-12-22T22:48:36+0800
- ingest path: `remote_write`

## Ingest

| measure | value |
|---|---|
| active series | 2,000 |
| scrape interval | 15 s |
| target rate | 133 samples/s |
| committed rate, rolling 60s (median) | 133 samples/s |
| committed rate, rolling 60s (p05 / p95) | 123 / 154 samples/s |
| samples committed by generator | 23,000 |
| failed requests | 0 |
| run duration | 182 s |
| GreptimeDB container CPU (mean / p95 / max, % of one core) | 0.3 / 2.5 / 3.5 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (full count) | 23,000 |
| completeness vs committed | 100.00 % |
| achieved rate | 126 samples/s |
| SST data | 2.63 GB |
| WAL (transient, purge-bound) | 1.61 GB |
| whole data directory | 4.24 GB |
| bytes per sample (SST only) | 114344.31 B |
| bytes per sample (SST + WAL) | 184529.22 B |
| bytes per series (SST only) | 1314960 B |

## Query latency, single query (median of timed runs)

| backend | api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|---|
| GreptimeDB | promql | q1 | 1 | 1m | 30s | 0.013 s | 0.020 s | 2 |
| GreptimeDB | promql | q1 | 1,000 | 1m | 30s | 0.013 s | 0.016 s | 2 |
| GreptimeDB | promql | q1 | 25,000 | 1m | 30s | 0.019 s | 0.019 s | 2 |
| GreptimeDB | promql | q1 | 100,000 | 1m | 30s | 0.025 s | 0.038 s | 2 |
| GreptimeDB | promql | q1 | 250,000 | 1m | 30s | 0.025 s | 0.035 s | 2 |
| GreptimeDB | promql | q2 | 100,000 | 1m | 30s | 0.035 s | 0.047 s | 2 |
| GreptimeDB | promql | q2 | 250,000 | 1m | 30s | 0.028 s | 0.041 s | 2 |
| GreptimeDB | promql | q3 | 250,000 | 1m | 30s | 0.032 s | 0.035 s | 2 |

## Concurrency (per-query latency while N copies run at once)

| backend | api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|---|
| GreptimeDB | promql | q1 | 1,000 | 2 | 0.018 s | 0.018 s | 4 | 0 |
| GreptimeDB | promql | q1 | 1,000 | 8 | 0.029 s | 0.036 s | 16 | 0 |

