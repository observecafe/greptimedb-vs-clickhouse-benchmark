# Benchmark report - clickhouse-smoke

- generated: 2026-12-21T23:46:11+0800
- ingest path: `clickhouse`

## Ingest

| measure | value |
|---|---|
| active series | 200,000 |
| scrape interval | 15 s |
| target rate | 13,333 samples/s |
| committed rate, rolling 60s (median) | 13,333 samples/s |
| committed rate, rolling 60s (p05 / p95) | 12,308 / 16,128 samples/s |
| samples committed by generator | 1,200,000 |
| failed requests | 0 |
| run duration | 92 s |
| ClickHouse container CPU (mean / p95 / max, % of one core) | 43.6 / 196.5 / 256.3 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (full count (MergeTree part metadata)) | 1,200,000 |
| completeness vs committed | 100.00 % |
| achieved rate | 13,039 samples/s |
| SST data | 0.01 GB |
| WAL (transient, purge-bound) | 0.00 GB |
| whole data directory | 0.01 GB |
| bytes per sample (SST only) | 5.22 B |
| bytes per sample (SST + WAL) | 5.22 B |
| bytes per series (SST only) | 31 B |

## Query latency, single query (median of timed runs)

| api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|
| sql | q1 | 1 | 1m | 300s | 0.014 s | 0.014 s | 1 |
| sql | q1 | 1 | 1m | 60s | 0.018 s | 0.018 s | 1 |
| sql | q1 | 1,000 | 1m | 300s | 0.013 s | 0.013 s | 1 |
| sql | q1 | 1,000 | 1m | 60s | 0.035 s | 0.035 s | 1 |
| sql | q1 | 25,000 | 1m | 300s | 0.023 s | 0.023 s | 1 |
| sql | q1 | 25,000 | 1m | 60s | 0.018 s | 0.018 s | 1 |
| sql | q1 | 100,000 | 1m | 300s | 0.029 s | 0.029 s | 1 |
| sql | q1 | 100,000 | 1m | 60s | 0.016 s | 0.016 s | 1 |
| sql | q1 | 250,000 | 1m | 300s | 0.014 s | 0.014 s | 1 |
| sql | q1 | 250,000 | 1m | 60s | 0.017 s | 0.017 s | 1 |
| sql | q2 | 100,000 | 1m | 300s | 0.032 s | 0.032 s | 1 |
| sql | q2 | 100,000 | 1m | 60s | 0.032 s | 0.032 s | 1 |
| sql | q2 | 250,000 | 1m | 300s | 0.045 s | 0.045 s | 1 |
| sql | q2 | 250,000 | 1m | 60s | 0.040 s | 0.040 s | 1 |
| sql | q3 | 250,000 | 1m | 300s | 0.015 s | 0.015 s | 1 |
| sql | q3 | 250,000 | 1m | 60s | 0.018 s | 0.018 s | 1 |

## Concurrency (per-query latency while N copies run at once)

| api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|
| sql | q1 | 1,000 | 1 | 0.012 s | 0.012 s | 1 | 0 |
| sql | q1 | 1,000 | 8 | 0.022 s | 0.023 s | 8 | 0 |
| sql | q1 | 1,000 | 32 | 0.088 s | 0.095 s | 32 | 0 |
| sql | q1 | 1,000 | 128 | 0.511 s | 0.601 s | 128 | 0 |
| sql | q1 | 250,000 | 1 | 0.021 s | 0.021 s | 1 | 0 |
| sql | q1 | 250,000 | 4 | 0.021 s | 0.025 s | 4 | 0 |

