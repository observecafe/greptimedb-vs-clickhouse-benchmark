"""The query set: Q1/Q2/Q3 over five series scopes, in SQL and in PromQL.

Q1 traffic by service, Q2 the 10 busiest pods, Q3 error ratio by service - the
three dashboard/alert questions the article benchmarks. Each is expressed twice:

  SQL    : the dialect the article used, so the numbers are comparable
  PromQL : the path a Prometheus-shaped user actually takes in GreptimeDB

Both read the same rows; the point of running both is that a single-engine
answer can be fast in SQL and slow in PromQL (or the reverse), and a benchmark
that hides that is not useful to anyone choosing a backend.
"""

# scope -> (SQL predicate, PromQL label matcher)
#
# 1        one series on one pod
# 1,000    one pod
# 25,000   one service (25 pods x 1,000 series)
# 100,000  four services
# 250,000  the whole fleet (250 pods x 1,000 series)
SCOPES = {
    1: ("pod = 'avalanche-0' AND series_id = '0'", 'pod="avalanche-0",series_id="0"'),
    1000: ("pod = 'avalanche-0'", 'pod="avalanche-0"'),
    25000: ("service = 'svc-0'", 'service="svc-0"'),
    100000: (
        "service IN ('svc-0','svc-1','svc-2','svc-3')",
        'service=~"svc-0|svc-1|svc-2|svc-3"',
    ),
    250000: ("true", ""),
}


def _select(metric, matcher):
    return f"{metric}{{{matcher}}}" if matcher else metric


def _bucket(step_s):
    return (
        "date_bin(INTERVAL '{0} seconds', greptime_timestamp, "
        "TIMESTAMP '1970-01-01 00:00:00')"
    ).format(step_s)


def q1_sql(table, predicate, lookback_s, step_s):
    """Traffic by service: counter increase per step, divided by the step."""
    return f"""
WITH per_series AS (
  SELECT service, series_id,
         {_bucket(step_s)} AS t,
         (max(greptime_value) - min(greptime_value)) / {step_s}.0 AS rate
  FROM {table}
  WHERE greptime_timestamp >= now() - INTERVAL '{lookback_s} seconds'
    AND {predicate}
  GROUP BY service, series_id, t
)
SELECT service, t, sum(rate) AS requests_per_second
FROM per_series
GROUP BY service, t
ORDER BY t
"""


def q1_promql(metric, matcher, window):
    return f"sum by (service) (rate({_select(metric, matcher)}[{window}]))"


def q2_sql(table, predicate, lookback_s, step_s):
    """Busiest 10 pods: rank per time step, keep the top 10."""
    return f"""
WITH per_series AS (
  SELECT pod, series_id,
         {_bucket(step_s)} AS t,
         (max(greptime_value) - min(greptime_value)) / {step_s}.0 AS rate
  FROM {table}
  WHERE greptime_timestamp >= now() - INTERVAL '{lookback_s} seconds'
    AND {predicate}
  GROUP BY pod, series_id, t
),
per_pod AS (
  SELECT pod, t, sum(rate) AS requests_per_second
  FROM per_series
  GROUP BY pod, t
),
ranked AS (
  SELECT pod, t, requests_per_second,
         row_number() OVER (PARTITION BY t ORDER BY requests_per_second DESC) AS rn
  FROM per_pod
)
SELECT t, pod, requests_per_second
FROM ranked
WHERE rn <= 10
ORDER BY t, rn
"""


def q2_promql(metric, matcher, window):
    return f"topk(10, sum by (pod) (rate({_select(metric, matcher)}[{window}])))"


def q3_sql(table, predicate, lookback_s, step_s):
    """Error ratio: share of the traffic carried by label_key_6 == '0'.

    Unlike the article's Q3 this needs no lookup in a separate series table:
    in the metric engine every label is a tag column on the same physical
    table, so the filter is a plain column predicate.
    """
    return f"""
WITH per_series AS (
  SELECT label_key_6, series_id,
         {_bucket(step_s)} AS t,
         (max(greptime_value) - min(greptime_value)) / {step_s}.0 AS rate
  FROM {table}
  WHERE greptime_timestamp >= now() - INTERVAL '{lookback_s} seconds'
    AND {predicate}
  GROUP BY label_key_6, series_id, t
)
SELECT t,
       sum(CASE WHEN label_key_6 = '0' THEN rate ELSE 0 END) / sum(rate) AS error_ratio
FROM per_series
GROUP BY t
ORDER BY t
"""


def q3_promql(metric, matcher, window):
    errors = (
        f'{metric}{{{matcher},label_key_6="0"}}' if matcher else f'{metric}{{label_key_6="0"}}'
    )
    total = _select(metric, matcher)
    return f"sum(rate({errors}[{window}])) / sum(rate({total}[{window}]))"


# query name -> (sql builder, promql builder)
QUERIES = {
    "q1": (q1_sql, q1_promql),
    "q2": (q2_sql, q2_promql),
    "q3": (q3_sql, q3_promql),
}

# which query runs at which scope, mirroring the article's table
QUERY_SCOPES = {
    "q1": [1, 1000, 25000, 100000, 250000],
    "q2": [100000, 250000],
    "q3": [250000],
}
