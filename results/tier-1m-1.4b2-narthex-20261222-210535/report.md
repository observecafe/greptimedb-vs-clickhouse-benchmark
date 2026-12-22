# Benchmark report - tier-1m-1.4b2-narthex

- generated: 2026-12-22T22:06:24+0800
- ingest path: `remote_write`

## Ingest

| measure | value |
|---|---|
| active series | 1,000,000 |
| scrape interval | 15 s |
| target rate | 66,667 samples/s |
| committed rate, rolling 60s (median) | 66,667 samples/s |
| committed rate, rolling 60s (p05 / p95) | 61,538 / 76,923 samples/s |
| samples committed by generator | 239,441,392 |
| failed requests | 0 |
| run duration | 3,602 s |
| GreptimeDB container CPU (mean / p95 / max, % of one core) | 198.0 / 607.3 / 754.5 |

## Completeness and storage

| measure | value |
|---|---|
| samples in database (extrapolated from 300s slice (19502258 rows)) | 234,159,989 |
| completeness vs committed | 97.79 % |
| achieved rate | 65,008 samples/s |
| SST data | 3.98 GB |
| WAL (transient, purge-bound) | 1.65 GB |
| whole data directory | 5.64 GB |
| bytes per sample (SST only) | 17.02 B |
| bytes per sample (SST + WAL) | 24.09 B |
| bytes per series (SST only) | 3985 B |

## Query latency, single query (median of timed runs)

| api | query | series | lookback | step | p50 | p95 | runs |
|---|---|---|---|---|---|---|---|
| promql_native | q1 | 1 | 5m | 60s | 0.186 s | 0.196 s | 2 |
| promql_native | q1 | 1,000 | 5m | 60s | 0.275 s | 0.309 s | 2 |
| promql_native | q1 | 25,000 | 5m | 60s | 0.471 s | 0.612 s | 2 |
| promql_native | q1 | 100,000 | 5m | 60s | 1.033 s | 1.128 s | 2 |
| promql_native | q1 | 250,000 | 5m | 60s | 1.017 s | 2.471 s | 2 |
| promql_native | q2 | 100,000 | 5m | 60s | 1.843 s | 1.937 s | 2 |
| promql_native | q2 | 250,000 | 5m | 60s | 1.907 s | 2.240 s | 2 |
| promql_native | q3 | 250,000 | 5m | 60s | 2.724 s | 4.144 s | 2 |
| sql | q1 | 1 | 5m | 60s | 0.363 s | 0.375 s | 2 |
| sql | q1 | 1,000 | 5m | 60s | 0.466 s | 0.483 s | 2 |
| sql | q1 | 25,000 | 5m | 60s | 1.165 s | 1.496 s | 2 |
| sql | q1 | 100,000 | 5m | 60s | 3.248 s | 6.855 s | 2 |
| sql | q1 | 250,000 | 5m | 60s | 3.528 s | 6.728 s | 2 |
| sql | q2 | 100,000 | 5m | 60s | 5.946 s | 8.211 s | 2 |
| sql | q2 | 250,000 | 5m | 60s | 6.514 s | 6.896 s | 2 |
| sql | q3 | 250,000 | 5m | 60s | 5.277 s | 7.022 s | 2 |

## Concurrency (per-query latency while N copies run at once)

| api | query | series | copies at once | p50 | p95 | ok runs | failed |
|---|---|---|---|---|---|---|---|
| promql_native | q1 | 1,000 | 1 | 0.105 s | 0.107 s | 2 | 0 |
| promql_native | q1 | 1,000 | 8 | 2.303 s | 2.336 s | 16 | 0 |
| promql_native | q1 | 1,000 | 32 | 3.072 s | 3.332 s | 64 | 0 |
| promql_native | q1 | 1,000 | 128 | 19.742 s | 21.764 s | 256 | 0 |
| promql_native | q1 | 250,000 | 1 | 1.065 s | 1.796 s | 2 | 0 |
| sql | q1 | 1,000 | 1 | 0.416 s | 0.571 s | 2 | 0 |
| sql | q1 | 1,000 | 8 | 2.005 s | 2.048 s | 16 | 0 |
| sql | q1 | 1,000 | 32 | 10.887 s | 11.713 s | 64 | 0 |
| sql | q1 | 1,000 | 128 | 33.729 s | 34.600 s | 256 | 0 |
| sql | q1 | 250,000 | 1 | 4.824 s | 9.894 s | 2 | 0 |

