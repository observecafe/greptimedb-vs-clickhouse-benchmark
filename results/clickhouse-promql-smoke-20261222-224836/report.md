# Benchmark report - promql-smoke

- generated: 2026-12-22T22:51:39+0800
- ingest path: `remote_write`

## Ingest

| measure | value |
|---|---|
| active series | 2,000 |
| scrape interval | 15 s |
| target rate | 133 samples/s |
| committed rate, rolling 60s (median) | 133 samples/s |
| committed rate, rolling 60s (p05 / p95) | 123 / 154 samples/s |
| samples committed by generator | 22,000 |
| failed requests | 0 |
| run duration | 182 s |
| ClickHouse container CPU (mean / p95 / max, % of one core) | 14.1 / 30.5 / 50.0 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (sum(length(samples)) over TimeSeries table) | 25,500 |
| completeness vs committed | 115.91 % |
| achieved rate | 140 samples/s |
| SST data | 0.00 GB |
| WAL (transient, purge-bound) | 0.00 GB |
| whole data directory | 0.00 GB |
| bytes per sample (SST only) | 23.90 B |
| bytes per sample (SST + WAL) | 23.90 B |
| bytes per series (SST only) | 305 B |

## Query latency, single query (median of timed runs)

| backend | api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|---|
| ClickHouse | promql | q1 | 1 | 1m | 30s | 0.022 s | 0.024 s | 2 |
| ClickHouse | promql | q1 | 1,000 | 1m | 30s | 0.038 s | 0.040 s | 2 |
| ClickHouse | promql | q1 | 25,000 | 1m | 30s | 0.042 s | 0.043 s | 2 |
| ClickHouse | promql | q1 | 100,000 | 1m | 30s | 0.040 s | 0.040 s | 2 |
| ClickHouse | promql | q1 | 250,000 | 1m | 30s | 0.026 s | 0.035 s | 2 |
| ClickHouse | promql | q2 | 100,000 | 1m | 30s | 0.033 s | 0.037 s | 2 |
| ClickHouse | promql | q2 | 250,000 | 1m | 30s | 0.027 s | 0.040 s | 2 |
| ClickHouse | promql | q3 | 250,000 | 1m | 30s | 0.050 s | 0.054 s | 2 |

## Concurrency (per-query latency while N copies run at once)

| backend | api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|---|
| ClickHouse | promql | q1 | 1,000 | 2 | 0.033 s | 0.033 s | 4 | 0 |
| ClickHouse | promql | q1 | 1,000 | 8 | 0.051 s | 0.066 s | 16 | 0 |

