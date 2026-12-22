"""PromQL 用例集：Q1/Q2/Q3 × 五个序列范围，一份表达式两边共用。

这一版只保留 PromQL。原因很简单：要比较 GreptimeDB 和 ClickHouse，
就该用两边都能原生执行、且用户真实会写的那一种查询语言，而不是各写一套
方言 SQL 再解释"这两个数为什么不能直接比"。

两条后端都通过各自的 Prometheus HTTP API `/api/v1/query_range` 执行**逐字相同**
的表达式：

  GreptimeDB   GET http://localhost:4000/v1/prometheus/api/v1/query_range?db=public
  ClickHouse   GET http://localhost:8123/prometheus/api/v1/query_range
               （handler 里固定 database=prometheus&table=metrics）

因此 queries.csv 里同一 (query, scope, lookback, step) 的两行，差别只有引擎。

三个问题对应文章里的三张图：
  Q1 按 service 的请求速率      sum by (service) (rate(...))
  Q2 最忙的 10 个 pod           topk(10, sum by (pod) (rate(...)))
  Q3 按 label_key_6 的错误率占比  sum(rate(错误)) / sum(rate(全部))
"""

# 所有用例只打这一个指标；并发档位换 metric_index 时用 METRIC_TEMPLATE。
METRIC = "avalanche_counter_metric_0_0_0_total"
METRIC_TEMPLATE = "avalanche_counter_metric_{i}_0_0_total"

# scope -> PromQL label matcher
#
# 1        one series on one pod
# 1,000    one pod
# 25,000   one service (25 pods x 1,000 series)
# 100,000  four services
# 250,000  the whole fleet (250 pods x 1,000 series)
SCOPES = {
    1: 'pod="avalanche-0",series_id="0"',
    1000: 'pod="avalanche-0"',
    25000: 'service="svc-0"',
    100000: 'service=~"svc-0|svc-1|svc-2|svc-3"',
    250000: "",
}


def _select(metric, matcher):
    return f"{metric}{{{matcher}}}" if matcher else metric


def q1_promql(metric, matcher, window):
    """按 service 的流量：每个 step 的 counter 增速。"""
    return f"sum by (service) (rate({_select(metric, matcher)}[{window}]))"


def q2_promql(metric, matcher, window):
    """最忙的 10 个 pod：每个时间点各取 top 10。"""
    return f"topk(10, sum by (pod) (rate({_select(metric, matcher)}[{window}])))"


def q3_promql(metric, matcher, window):
    """错误率：label_key_6 == '0' 的流量占总流量的比例。"""
    errors = (
        f'{metric}{{{matcher},label_key_6="0"}}' if matcher else f'{metric}{{label_key_6="0"}}'
    )
    total = _select(metric, matcher)
    return f"sum(rate({errors}[{window}])) / sum(rate({total}[{window}]))"


# query name -> PromQL builder
QUERIES = {
    "q1": q1_promql,
    "q2": q2_promql,
    "q3": q3_promql,
}

# which query runs at which scope, mirroring the article's table
QUERY_SCOPES = {
    "q1": [1, 1000, 25000, 100000, 250000],
    "q2": [100000, 250000],
    "q3": [250000],
}


def build(name, scope, window, metric=None):
    """返回 (promql 文本, 该 scope 的 matcher)。"""
    matcher = SCOPES[scope]
    return QUERIES[name](metric or METRIC, matcher, window), matcher


def metric_for_copy(copy_index, metric_count):
    """并发档位里让各 copy 打不同指标，避免 N 份完全相同的查询。"""
    if metric_count <= 1:
        return METRIC
    return METRIC_TEMPLATE.format(i=copy_index % metric_count)
