# Benchmark report - ch-smoke

- generated: 2026-12-21T23:43:16+0800
- ingest path: `clickhouse`

## Ingest

| measure | value |
|---|---|
| active series | 200,000 |
| scrape interval | 15 s |
| target rate | 13,333 samples/s |
| samples committed by generator | 800,000 |
| failed requests | 0 |
| run duration | 64 s |
| ClickHouse container CPU (mean / p95 / max, % of one core) | 15.2 / 71.8 / 71.8 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (full count (MergeTree part metadata)) | 800,000 |
| completeness vs committed | 100.00 % |
| achieved rate | 12,515 samples/s |
| SST data | 0.00 GB |
| WAL (transient, purge-bound) | 0.00 GB |
| whole data directory | 0.00 GB |
| bytes per sample (SST only) | 4.05 B |
| bytes per sample (SST + WAL) | 4.05 B |
| bytes per series (SST only) | 16 B |

## Query latency, single query (median of timed runs)

| api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|
| sql | q1 | 1 | 1m | 300s | 0.011 s | 0.011 s | 1 |
| sql | q1 | 1 | 1m | 60s | 0.013 s | 0.013 s | 1 |
| sql | q1 | 1,000 | 1m | 300s | 0.037 s | 0.037 s | 1 |
| sql | q1 | 1,000 | 1m | 60s | 0.011 s | 0.011 s | 1 |
| sql | q1 | 25,000 | 1m | 300s | 0.016 s | 0.016 s | 1 |
| sql | q1 | 25,000 | 1m | 60s | 0.016 s | 0.016 s | 1 |
| sql | q1 | 100,000 | 1m | 300s | 0.015 s | 0.015 s | 1 |
| sql | q1 | 100,000 | 1m | 60s | 0.017 s | 0.017 s | 1 |
| sql | q1 | 250,000 | 1m | 300s | 0.015 s | 0.015 s | 1 |
| sql | q1 | 250,000 | 1m | 60s | 0.014 s | 0.014 s | 1 |
| sql | q2 | 100,000 | 1m | 300s | 0.024 s | 0.024 s | 1 |
| sql | q2 | 100,000 | 1m | 60s | 0.024 s | 0.024 s | 1 |
| sql | q2 | 250,000 | 1m | 300s | 0.020 s | 0.020 s | 1 |
| sql | q2 | 250,000 | 1m | 60s | 0.033 s | 0.033 s | 1 |
| sql | q3 | 250,000 | 1m | 300s | 0.014 s | 0.014 s | 1 |
| sql | q3 | 250,000 | 1m | 60s | 0.022 s | 0.022 s | 1 |

## Concurrency (per-query latency while N copies run at once)

| api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|
| sql | q1 | 1,000 | 1 | 0.017 s | 0.017 s | 1 | 0 |
| sql | q1 | 1,000 | 8 | 0.024 s | 0.026 s | 8 | 0 |
| sql | q1 | 1,000 | 32 | 0.107 s | 0.130 s | 32 | 0 |
| sql | q1 | 1,000 | 128 | 0.873 s | 0.989 s | 128 | 0 |
| sql | q1 | 250,000 | 1 | 0.016 s | 0.016 s | 1 | 0 |
| sql | q1 | 250,000 | 4 | 0.026 s | 0.028 s | 4 | 0 |

