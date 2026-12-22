# Benchmark report - clickhouse-1m

- generated: 2026-12-22T02:59:16+0800
- ingest path: `clickhouse`

## Ingest

| measure | value |
|---|---|
| active series | 1,000,000 |
| scrape interval | 15 s |
| target rate | 66,667 samples/s |
| committed rate, rolling 60s (median) | 66,667 samples/s |
| committed rate, rolling 60s (p05 / p95) | 61,538 / 76,923 samples/s |
| samples committed by generator | 239,911,135 |
| failed requests | 0 |
| run duration | 3,602 s |
| ClickHouse container CPU (mean / p95 / max, % of one core) | 102.2 / 517.1 / 575.3 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (full count (MergeTree part metadata)) | 239,972,400 |
| completeness vs committed | 100.03 % |
| achieved rate | 66,621 samples/s |
| SST data | 1.55 GB |
| WAL (transient, purge-bound) | 0.00 GB |
| whole data directory | 1.55 GB |
| bytes per sample (SST only) | 6.45 B |
| bytes per sample (SST + WAL) | 6.45 B |
| bytes per series (SST only) | 1547 B |

## Query latency, single query (median of timed runs)

| api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|
| sql | q1 | 1 | 5m | 300s | 0.083 s | 0.101 s | 3 |
| sql | q1 | 1 | 5m | 60s | 0.018 s | 0.018 s | 3 |
| sql | q1 | 1,000 | 5m | 300s | 0.066 s | 0.072 s | 3 |
| sql | q1 | 1,000 | 5m | 60s | 0.019 s | 0.024 s | 3 |
| sql | q1 | 25,000 | 5m | 300s | 0.031 s | 0.032 s | 3 |
| sql | q1 | 25,000 | 5m | 60s | 0.023 s | 0.023 s | 3 |
| sql | q1 | 100,000 | 5m | 300s | 0.075 s | 0.083 s | 3 |
| sql | q1 | 100,000 | 5m | 60s | 0.056 s | 0.058 s | 3 |
| sql | q1 | 250,000 | 5m | 300s | 0.066 s | 0.081 s | 3 |
| sql | q1 | 250,000 | 5m | 60s | 0.054 s | 0.055 s | 3 |
| sql | q2 | 100,000 | 5m | 300s | 0.100 s | 0.101 s | 3 |
| sql | q2 | 100,000 | 5m | 60s | 0.114 s | 0.123 s | 3 |
| sql | q2 | 250,000 | 5m | 300s | 0.077 s | 0.080 s | 3 |
| sql | q2 | 250,000 | 5m | 60s | 0.093 s | 0.094 s | 3 |
| sql | q3 | 250,000 | 5m | 300s | 0.044 s | 0.053 s | 3 |
| sql | q3 | 250,000 | 5m | 60s | 0.042 s | 0.044 s | 3 |

## Concurrency (per-query latency while N copies run at once)

| api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|
| sql | q1 | 1,000 | 1 | 0.014 s | 0.016 s | 5 | 0 |
| sql | q1 | 1,000 | 8 | 0.026 s | 0.030 s | 40 | 0 |
| sql | q1 | 1,000 | 32 | 0.078 s | 0.098 s | 160 | 0 |
| sql | q1 | 1,000 | 128 | 0.340 s | 0.531 s | 640 | 0 |
| sql | q1 | 250,000 | 1 | 0.029 s | 0.040 s | 5 | 0 |
| sql | q1 | 250,000 | 4 | 0.102 s | 0.148 s | 20 | 0 |

