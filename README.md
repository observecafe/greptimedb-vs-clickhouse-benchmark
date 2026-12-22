# greptimedb-high-cardinality-bench

单机 GreptimeDB 的高基数指标 benchmark。工作负载模型对齐 PhoenixAI 的
[25M active series 实验](https://www.phoenixdata.ai/blog/25-million-active-metric-series-phoenixai)：
250 pods × 100 counter 指标 × 1000 series/pod，15 秒 scrape 间隔，即 167 万 samples/s。
在这套模型上测 GreptimeDB standalone 的四件事：

1. 能稳定承载多少活跃序列 / samples/s；
2. 满速写入时查询多久返回（1k → 250k series，SQL 与 PromQL 两条路径）；
3. 并发 1/8/32/128 路时延迟如何退化；
4. 每样本存储成本，以及这笔成本里有多少是每序列的固定开销。

仓库里的数字分两类，别混着看：

- **smoke 档**（本仓库 `results/`，250k 序列 × 10 分钟 × 本机容器）：可复现的**基线**，用途是证明整条链路可用、给出数量级；
- **容量档**（`bench/configs/tier-2.5m.json`、`full-25m.json`）：需要在你自己的目标硬件上跑，本仓库只提供跑法与口径。

---

## 三条设计决定

**1. metric engine 就是那篇文章的 "metric-first + promoted labels"。**
文章靠"每 metric 一张表 + 按 metric 排序 + 把过滤标签提升成样本列"把查询从 6.60 s 压到 0.042 s。
GreptimeDB 的 metric engine 是同一种布局：一个物理表 + 每 metric 一个逻辑表，所有标签都是物理表上的 tag 列。
因此这个 benchmark 测的不是"能不能加速"，而是**加速之后单机的绝对值落在哪个区间**。详见 `docs/benchmark-design.md` §4。

**2. 双写入路径 + 双查询 API。**
- 路径 A：自研生成器 → Prometheus remote write（protobuf + snappy）→ metric engine。测引擎上限。
- 路径 B：生成器 `/metrics` → OTel Collector（prometheus receiver）→ OTLP/HTTP gzip。复刻文章的完整链路。
- 查询同时用 SQL 与 PromQL 实现同一语义：文章只有 SQL，而 GreptimeDB 用户的真实入口是 PromQL，两条路径的延迟差异是选型必须知道的。

**3. 阶梯加压 + 拐点判据，而不是照搬集群参数。**
单机照搬文章的 5+3 节点配置只会得到"第一个小时就被写拒绝"这一种结果。
本方案按 25 万 → 250 万 → 2500 万序列分档，用三条判据定位拐点（提交速率掉出目标 95%、查询 p95 > 5 s、写拒绝 > 0.1%）。

---

## 快速开始

依赖：Docker（compose v2）、Go ≥ 1.24、Python ≥ 3.9（**无需第三方包**）。

```bash
./scripts/build.sh                        # 构建 bin/datagen
./scripts/reset.sh                        # 清空数据目录并启动 GreptimeDB
WARMUP=90 ./scripts/run_suite.sh bench/configs/smoke.json
```

一次完整跑包含：建表 → 灌数 → 灌数同时跑查询 → 完整性校验 → 生成报告。
产物落在 `results/<config>-<时间戳>/`：

| 文件 | 内容 |
|---|---|
| `queries.csv` | 每一次计时明细（api / query / scope / lookback / step / phase / concurrency / copy / latency / status） |
| `ingest_samples.jsonl` | 生成器每 5 秒的提交速率与失败计数 |
| `ingest.log` | 生成器原始日志 |
| `system.csv` | 容器 CPU%、内存、数据目录字节 |
| `verify.json` | 完整性、bytes/sample、bytes/series |
| `report.md` | 汇总表（`bench/report.py` 生成，可反复重生成） |

### 跑更大规模

```bash
# 单机主力档：250 万序列，166.7k samples/s，建议 16C/64G + NVMe
./scripts/reset.sh && WARMUP=300 ./scripts/run_suite.sh bench/configs/tier-2.5m.json

# 与文章同规模：2500 万序列，1.667M samples/s，需 ≥32C/128G 与足够磁盘
./scripts/reset.sh && ./scripts/run_suite.sh bench/configs/full-25m.json

# 文章同构链路（OTel Collector → OTLP）
./scripts/up.sh --with-otel
./bin/datagen -mode expose -pods 250 -series-per-pod 1000 -metrics 1 -listen :9100
```

---

## 仓库结构

```
datagen/          Go 生成器：确定性序列空间，remote_write / expose 两种模式
bench/
  bench_core.py     GreptimeDB HTTP 客户端（SQL/PromQL）、百分位统计
  create_schema.py  预建 metric engine 物理表（索引/编码/TTL 只能建表时设置）
  queries.py        Q1/Q2/Q3 × 5 个 scope，SQL 与 PromQL 双实现
  run_queries.py    查询矩阵与并发档位，逐次记录延迟
  run_ingest.py     驱动生成器 + 采样容器 CPU/内存/磁盘
  verify.py         完整性校验、bytes/sample
  report.py         CSV → markdown 汇总
  configs/          smoke / tier-2.5m / full-25m
docker/           compose、standalone.toml、otel-collector-config.yaml
scripts/          build / up / down / reset / run_suite / smoke
docs/             benchmark-design.md（完整方案与口径）
results/          跑测产物
```

---

## smoke 档实测结果

`results/smoke-20261220-195626/`（原始 CSV + `report.md`），环境：MacBook Pro（Apple Silicon）、Docker Desktop 10 核 / 8 GB、GreptimeDB v1.3.3 单容器、生成器在宿主机、250,000 序列 × 15 s × 600 s。

**写入**

| 指标 | 值 |
|---|---|
| 目标速率 | 16,667 samples/s |
| 60 s 滚动提交速率（median） | **16,667 samples/s** |
| 同一速率 p05 / p95 | 15,385 / 19,231 samples/s |
| 提交样本总数 / 失败请求 | 10,000,000 / **0** |
| 数据库 `count(*)` | 10,000,000（**完整性 100.00%**） |
| 实际达成速率 | 16,610 samples/s |
| 容器 CPU（mean / p95，单核=100%） | 154% / 1003% |

注意这一档是**被生成器限速**的：它证明"25 万序列、15 s 抓取、1× 实时速率下不丢样本、不写拒"，不证明上限。上限要看 Tier 2/3。

**存储**

| 指标 | 值 |
|---|---|
| SST 数据 | 0.20 GB |
| WAL（临时，受 purge 控制） | 1.21 GB |
| 整个数据目录 | 1.41 GB |
| bytes/sample（仅 SST） | **19.6 B** |
| bytes/sample（SST + WAL） | 141.3 B |
| bytes/series（仅 SST） | 783 B |

**查询（单查询，中位数；6h 窗口被 clamp 到 91 s 真实数据）**

| api | 查询 | 序列数 | p50 |
|---|---|---|---|
| promql | Q1 按 service 求和 | 1,000 | 0.14 s |
| promql | Q1 | 250,000 | **0.54 s** |
| sql | Q1 | 1,000 | 0.33 s |
| sql | Q1 | 250,000 | **0.88 s** |
| promql | Q2 Top10 pods | 250,000 | 0.53 s |
| sql | Q2 Top10 pods | 250,000 | 0.92 s |
| promql | Q3 error ratio | 250,000 | 0.61 s |
| sql | Q3 error ratio | 250,000 | 0.92 s |

三件事值得记下来：

1. **PromQL 在每个 scope 都比等价的 SQL 快**（250k 全扫：0.54 s vs 0.88 s，约 1.6×）。文章只报了 SQL；GreptimeDB 用户的实际入口是 PromQL，这条差异是选型信息。
2. **Q3 不需要 join series 表**。文章因为错误率标签没被 promote，得起 join；metric engine 里 20 个标签全是物理表 tag 列，Q3 与 Q1 同一个量级（0.61 s vs 0.54 s）。
3. **序列数从 1k 涨到 250k，延迟只涨约 4×**（0.14 → 0.54 s）。这正说明 metric-first 布局起作用：扫描量随序列数线性增长，但常数项很小。

**并发（同一查询被 N 份同时打）**

| api | 序列数 | 并发 | p50 | 失败 |
|---|---|---|---|---|
| promql | 1,000 | 1 | 0.31 s | 0 |
| promql | 1,000 | 8 | 0.61 s | 0 |
| promql | 1,000 | 32 | 1.95 s | 0 |
| promql | 1,000 | 128 | 4.69 s | 203 / 384 被拒 |
| sql | 1,000 | 128 | 5.88 s | 72 / 384 被拒 |
| promql | 250,000 | 4 | 2.16 s | 0 |

128 并发下的拒绝不是超时，而是**查询内存上限**（`Exceeded memory limit: ... 1.9GiB`）：引擎宁可让部分请求失败，也不让整个进程 OOM。所以在 10 核 / 8 GB 这个配置上，"128 路并发 × 1k 序列"已经越过容量上界；8 路、32 路仍在 2 s 内。

---

## 关于这些数字的口径（读结果前务必看）

1. **6h 查询在短跑里会被 clamp。** 数据只有 10 分钟时，"6 小时区间"实际是 10 分钟，`queries.csv` 的 `lookback_s` 是真实值；报告里 lookback 一列就是这个真实值。不要把它当成 6h 结果引用。
2. **bytes/sample 分两个数。** `SST only` 是数据长期占用；`SST + WAL` 包含预写日志，WAL 由 purge 策略决定、不随数据量增长，不能当存储成本读。短跑里每序列只有几十个点，**per-series 固定开销主导**（见 `bytes/series`），长时间跑会显著下降。
3. **容器 + macOS 虚拟磁盘**的绝对 I/O 性能不代表 Linux 裸机；同一套代码在 x86 服务器上的数字会不同，方向不会。
4. **合成数据是均匀的**（斜率均匀、标签取值均匀），真实 k8s 有长尾和热点 pod，实际能力低于本结果。
5. **不测故障**：节点/磁盘故障、重启恢复不在范围内。
6. **SST 字节数在 10 分钟跑测里有 ±20% 抖动**：两次相同的跑测分别得到 16.9 B 与 19.6 B/sample，因为合并（compaction）在测量时还没收敛。这个数要按量级读，不要按小数第二位读。
7. **128 并发的失败率在两次跑测间是 35%–46%**，取决于当时内存里有多少 page cache 与 compaction 任务在跑。它是"边缘区"而不是精确阈值。

---

## 与文章的对照（不要直接排名）

| | PhoenixAI 文章 | 本仓库 |
|---|---|---|
| 节点 | 5 compute（80 vCPU）+ 3 frontend + 4 collector | 1 个容器（4–6 vCPU） |
| 存储 | S3 共享存储，单副本跨 3 AZ | 本地虚拟磁盘 |
| 规模 | 2500 万序列，24 小时 | 25 万序列，10 分钟（smoke） |
| 查询 API | SQL | SQL + PromQL |
| 表布局 | metric-first + promoted labels | metric engine（物理表 + 逻辑表，标签即 tag 列） |

两边的硬件差一个数量级，直接比"谁的 samples/s 高"没有意义。有用的对比是三条：**表布局带来的查询加速倍率**、**每样本存储字节**、**并发退化曲线形状**。

---

## 跨引擎对比：GreptimeDB vs ClickHouse（PromQL + 参数调优）

仓库里另有一组"同数据、同查询"的对照实验：两边各灌 100 万活跃序列 / 20 秒抓取 / 1800 秒
（GreptimeDB 8979 万样本、ClickHouse 8924 万，差 0.56%），用逐字相同的 PromQL 通过各自的
Prometheus HTTP API 执行，先在 ClickHouse 26.12（TimeSeries 引擎）上取基准，再对
GreptimeDB 1.4.0-beta.2 做四轮服务端参数调优。

- 报告：[`reports/greptimedb-vs-clickhouse-1m/tuning-greptimedb-vs-clickhouse.html`](reports/greptimedb-vs-clickhouse-1m/tuning-greptimedb-vs-clickhouse.html)（同目录下有 PDF）
- 配置：[`bench/configs/tune-1m.json`](bench/configs/tune-1m.json)、`docker/standalone-1.4.toml`（基线）、`docker/standalone-tune-r1…r4.toml`
- 原始结果：`results/tune-q-ch`、`results/tune-q-g-r0 … r4`（每轮 `queries.csv` + `metrics-cache.txt`）、`results/tune-1m-g-20261223-0125`、`results/tune-1m-ch2-0542`

结论摘要：单查询层面四轮调优最多收回 6–7%（25 万序列 q1：701 → 654 ms，ClickHouse 423 ms）；
并发才是参数的用武之地——`sst_meta_cache_size` 提到 2 GB 后，128 路并发从 47.5 秒 / 2.7 qps
改善到 20.6 秒 / 6.2 qps（ClickHouse 6.7 秒 / 19.0 qps）。

---

## License

MIT
