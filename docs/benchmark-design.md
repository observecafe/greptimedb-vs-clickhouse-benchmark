# 高基数指标 Benchmark 方案 · GreptimeDB 单机版

本文档定义一次可复现、可对标的 benchmark：用 PhoenixAI 那篇
[1.67 million samples per second on 5 nodes](https://www.phoenixdata.ai/blog/25-million-active-metric-series-phoenixai)
的工作负载模型，压测 **GreptimeDB 单机（standalone）**，产出写入速率、边灌边查延迟、并发退化、存储放大四组数字。

代码见本仓库 `datagen/`（生成器）、`bench/`（查询与统计）、`docker/`（被测环境）、`scripts/`（一键流程）。

---

## 1. 要回答的问题

单机 benchmark 最容易犯的错是"照搬集群参数、跑不动就说是硬件问题"。所以先把问题拆清楚：

| # | 问题 | 判据 |
|---|---|---|
| Q1 | 单机在固定 scrape 间隔下能稳定承载多少活跃序列 / 多少 samples/s | 提交速率连续 10 分钟掉出目标 5% 即为拐点 |
| Q2 | 满速写入时，查询多久返回 | 6h 区间、1k–250k series 的 p50/p95 |
| Q3 | 并发多少路后延迟塌方 | 1/8/32/128 路并发的 p50 与 CPU |
| Q4 | 每样本存储成本 | bytes/sample（目录字节 ÷ 样本数） |
| Q5 | metric-first 表布局能带来多少收益 | 同一份数据下 SQL/PromQL 在 1k vs 250k scope 的差别 |

问题 Q5 是这次对标的关键。文章最有价值的结论不是"1.67M/s"，而是**仅靠表布局把查询从 6.60s 降到 0.042s**。GreptimeDB 的 metric engine 在设计上就属于这一族（物理表 + 每 metric 逻辑表），本次 benchmark 要验证的不是"我们也能加速"，而是**加速后的绝对值在单机上落在什么区间**。

---

## 2. 与文章的逐项对照

| 项目 | PhoenixAI 文章 | 本方案 | 可比性 |
|---|---|---|---|
| 活跃序列 | 25,000,000 | 25 万 / 250 万 / 2500 万（阶梯） | 第三档完全一致 |
| 序列结构 | 250 pods × 100 counter × 1,000 series/pod | 同一结构，参数化 | 一致 |
| 标签 | 每序列 24 个，其中 20 个随序列变化 | 24 个：`pod`/`service`/`series_id`/`cluster` + `label_key_0..19` | 一致（口径见 §4.1） |
| 采集间隔 | 15 s | 15 s | 一致 |
| 目标写入 | 1.67 M samples/s | 同公式推导：`序列数 ÷ 15` | 一致 |
| 写入链路 | avalanche → OTel Collector（prometheus receiver）→ OTLP/HTTP gzip | 路径 A：自研生成器 → Prometheus remote write；路径 B：生成器 `/metrics` → OTel Collector → OTLP/HTTP gzip | B 与文章同构，A 为额外维度 |
| 排序/布局 | metric-first 排序 + promoted labels | metric engine：物理表 + 逻辑表，标签降为 tag 列 | 等价 |
| 查询 | 3 类查询 × 5 个 scope，SQL | 同 3 类 × 同 5 scope，**SQL + PromQL 双实现** | SQL 可比，PromQL 为增量 |
| 并发 | 1/8/32/128 | 同 | 一致 |
| 节点规模 | 5 compute（80 vCPU）+ 3 frontend（24 vCPU）+ 4 collector | 1 节点（容器，资源见 §3.2） | **不可比，需外推** |
| 存储介质 | S3（单副本，跨 3 AZ） | 本地 NVMe（Docker volume） | 不可比，口径需注明 |
| 时长 | 24 h | 冒烟 10 min；正式档 ≥ 1 h；完整对齐档 24 h | 视档位 |
| 成本 | 列表价折算 $15,684/月 | 不做（单机无意义），只报 bytes/sample | 不适用 |

**不要跨这两份结果直接排名。** 单机 1 个容器 vs 5+3 台 m6i，S3 vs 本地盘，这两个差异足以决定结论方向。本次方案的价值是给出**单机的绝对能力边界**，以及"要追平 1.67M/s 需要多少节点"的外推依据。

---

## 3. 单机适配：容量阶梯法

### 3.1 为什么不能直接照搬

文章每秒写入 167 万样本，需要 80 vCPU 的 compute 层专门做写入与合并。单机把这些都压在一台机器上，直接照搬只会得到"第一个小时就 compaction 落后、写请求被拒"这一种结果，信息量为零。

因此采用**阶梯加压 + 拐点定位**：

| 档位 | 配置 | 活跃序列 | 目标速率 | 建议硬件 | 目的 |
|---|---|---|---|---|---|
| Tier 0 `smoke` | `bench/configs/smoke.json` | 250,000 | 16.7 k/s | 10C / 8 GB（Docker Desktop，本机已验证） | 验证代码路径与全流程 |
| Tier 1 `tier-250k`（同 smoke 结构） | 同上，时长加长 | 250,000 | 16.7 k/s | 8C/32G | 稳态与延迟基线 |
| Tier 2 `tier-2.5m` | `bench/configs/tier-2.5m.json` | 2,500,000 | 166.7 k/s | 16C/64G，NVMe | 单机主力档，找拐点 |
| Tier 3 `full-25m` | `bench/configs/full-25m.json` | 25,000,000 | 1.667 M/s | ≥32C/128G，NVMe ≥2TB | 与文章同规模，单机上限探测 |

### 3.2 拐点判据（三选一即判定到达上限）

1. 提交速率（generator 侧 committed，60 s 滚动）连续 10 分钟低于目标 95%；
2. 查询 p95 超过 5 s（或超时失败）；
3. 写入被拒（HTTP 非 2xx）比例 > 0.1%。

三者任一出现时，记录当时的序列数、速率、CPU、磁盘，即为该硬件的单机容量。

### 3.3 访问方式与部署原则

- 被测库跑在容器里，**生成器与查询器跑在宿主机**：benchmark 工具不能和被测系统抢同一批 CPU，否则测到的是"工具 + 数据库"的混合上限。
- 容器资源上限用 compose 的 `cpus/mem_limit` 固定（见 `docker/docker-compose.yml`），结果里必须写清楚。
- 每档开始前 `scripts/reset.sh` 清空数据目录，避免上一档的 SST 影响 compaction 曲线。

---

## 4. 数据模型与表设计

### 4.1 序列空间（确定性映射）

全局序列索引 `i ∈ [0, N)`，`N = pods × series_per_pod × metrics`，按下式解码：

```
per_metric = pods × series_per_pod
m   = i / per_metric                 # metric 索引
r   = i % per_metric
pod = r / series_per_pod             # pod 索引
sid = r % series_per_pod             # 序列号
```

标签（每条序列 24 个）：

| 标签 | 取值 | 基数 |
|---|---|---|
| `pod` | `avalanche-{pod}` | 250 |
| `service` | `svc-{pod / 25}` | 10 |
| `series_id` | `{sid}` | 1,000 |
| `cluster` | `prod`（常量） | 1 |
| `label_key_0..19` | `(pod×7 + sid×13 + k×17) % 1000` | ≤1,000 |

`label_key_6` 特例：取值 `sid % 20`，即 `sid%20==0` 的序列（恰好 5%）`label_key_6="0"`，作为 Q3 的"错误请求"选择器——与文章用 `label_key_kkkkk_6="0"` 标错误序列的做法一致。

counter 值：`value = rate(m,pod,sid) × elapsed + (pod+sid)%7`，其中 `rate ∈ [1, 20.9]` 由索引确定性生成。单调递增、无重置、斜率均匀，`rate()` 计算不会出现外推误差。

**为什么用确定性生成器而不是 avalanche**：avalanche 只能按"metric 数 × series 数"生成，无法精确控制 250 pods × 1000 series/pod 的三层基数和"20 个标签随序列变化"，也无法在同一份代码里复用给 OTLP 路径。自研生成器约 400 行 Go，只依赖 snappy，换来的是可复算（任一分片可独立重建）与可对齐（两条写入路径同源同数据）。

### 4.2 GreptimeDB 的 metric-first 布局

文章的两个优化是"metric 优先排序"和"promoted labels"。映射到 GreptimeDB：

| 文章 | GreptimeDB | 说明 |
|---|---|---|
| 每个 metric 一张表，样本按 metric 排序 | **metric engine**：一个物理表 `greptime_physical_table` + 每 metric 一个逻辑表 | 逻辑表按 metric 隔离，扫描时按 `__table_id` 过滤，等价于 metric-first |
| series 表存一次标签，样本表被 join | 所有标签都是物理表的 **tag 列**（主键的一部分） | 无 series 表、无 join：Q3 的过滤直接是列谓词 |
| promoted labels 再消除 join | `index.type=inverted` 让 `pod/service/label_key_6` 走倒排索引 | 等价于"把过滤列放到样本行上" |

物理表 DDL（`bench/create_schema.py` 实际执行）：

```sql
CREATE TABLE IF NOT EXISTS greptime_physical_table (
  greptime_timestamp TIMESTAMP(3) NOT NULL,
  greptime_value DOUBLE NULL,
  TIME INDEX (greptime_timestamp)
)
ENGINE = metric
WITH (
  "physical_metric_table" = "",
  "index.type" = "inverted",
  "experimental_sst_float_field_encoding" = "byte_stream_split",
  ttl = "7d"
)
```

逐项理由：

- **预建而不是自动创建**：`index.type` 与浮点编码只能在建表时设置，自动创建的默认物理表没有任何索引。
- **`TIMESTAMP(3)`**：Prometheus 源时间戳是毫秒精度，OTLP 纳秒在本 benchmark 无意义，毫秒省 33% 时间列体积。
- **`inverted`**：三类查询全部带等值/正则标签过滤，倒排索引的收益远大于 skipping index。
- **`byte_stream_split`**：浮点字段按字节位分离后压缩，指标值这类高熵浮点是其主要受益场景（实验性选项，仅建表时可设）。
- **`ttl=7d`**：与文章的 7 天保留对齐；同时让长跑的磁盘增长可预测。

### 4.3 TTL 与保留

文章成本对比用 7 天 / 90 天两档保留。本方案只压 7 天 TTL，长保留的收益在单机上只体现为磁盘，不体现为吞吐，没有测的意义（在结论里注明）。

---

## 5. 写入路径

### 5.1 路径 A：Prometheus remote write（引擎上限）

```
datagen(remote_write) --protobuf+snappy--> POST /v1/prometheus/write?db=public&physical_table=greptime_physical_table
```

- 批大小默认 4 MiB（未压缩），一 tick 内按 batch 切分并顺序 flush；
- 多个 worker 各自持有独立缓冲区，按索引区间分片；
- 每个 series 固定映射到同一个 endpoint（`index % endpoints`），与文章"each series always goes to the same collector"一致；
- 失败请求单独计数，不重试（重试会把"写不进去"伪装成"写进去了"，破坏完整性口径）。

这条路径测的是 GreptimeDB 原生写入能力，是容量阶梯的主线。

### 5.2 路径 B：OTel Collector → OTLP/HTTP（文章同构）

```
datagen(expose) --> GET /metrics (Prometheus 文本) --> otelcol prometheus receiver
                --> OTLP/HTTP gzip --> /v1/otlp/v1/metrics (x-greptime-hints: physical_table=metrics_otlp)
```

- 生成器 `--mode expose` 流式输出 25M 行的文本 exposition，不缓冲整份响应；
- collector 用 `otel/opentelemetry-collector-contrib`，只保留 prometheus receiver + batch + otlphttp exporter；
- 写入独立物理表 `metrics_otlp`，避免两条路径的存储与索引互相污染。

制造这条路径的理由：它才是真实用户的链路（Prometheus 生态 → OTel Collector → 后端），路径 A 的数字再漂亮，也回答不了"加一个 collector 之后还剩多少"。同时它复刻了文章的完整链路，让"我们的 OTLP 摄入效率"与文章可直接对比。

启动：`./scripts/up.sh --with-otel`，然后 `bin/datagen -mode expose -listen :9100`。

### 5.3 生成器参数

| flag | 含义 | 默认 |
|---|---|---|
| `-pods` | pod 数 | 250 |
| `-series-per-pod` | 每 pod 每 metric 的序列数 | 1000 |
| `-metrics` | counter 指标数 | 100 |
| `-label-keys` | 高基数标签数 | 20 |
| `-interval` | scrape/flush 间隔 | 15s |
| `-workers` | 写入 worker 数 | CPU 核数 |
| `-batch-bytes` | 单批未压缩目标大小 | 4 MiB |
| `-remote-write-url` | 逗号分隔，多 endpoint 分片 | 本机 4000 端口 |
| `-duration` / `-stats-out` | 时长 / 5 秒一行 JSON 统计 | 10m / 空 |

统计口径：`attempted` 为已编码样本数，`committed_samples` 为收到 2xx 的样本数，`failed_requests` 为非 2xx 或传输失败批次数。

---

## 6. 查询集

三类查询都是"面板/告警会问的问题"，不是为 benchmark 造出来的：

| 查询 | 问题 | 语义 |
|---|---|---|
| Q1 | 每个 service 的请求量随时间变化 | 每序列在 step 内的 counter 增量 ÷ step，再按 service 求和 |
| Q2 | 当前最忙的 10 个 pod | 每 step 内按 pod 求和后 `row_number() <= 10`（PromQL 用 `topk(10, ...)`） |
| Q3 | 各 service 的错误率 | `label_key_6="0"` 的流量占该 step 总流量的比例 |

scope 与基数（与文章一致）：

| series | scope | 过滤条件 |
|---|---|---|
| 1 | 单 pod 单序列 | `pod='avalanche-0' AND series_id='0'` |
| 1,000 | 单 pod | `pod='avalanche-0'` |
| 25,000 | 单 service | `service='svc-0'` |
| 100,000 | 四个 service | `service IN ('svc-0'..'svc-3')` |
| 250,000 | 全量 | 无过滤 |

Q1 覆盖全部 5 个 scope；Q2 覆盖 100k/250k；Q3 只跑 250k——与文章的表格一致。

**为什么同时跑 SQL 与 PromQL**：文章只有 SQL，而 GreptimeDB 用户的真实入口是 PromQL。同一份数据、同一个语义，两条 API 的延迟差异是选型时必须知道的（PromQL 走的是另一套 planner 与函数实现）。这不是"多测一个"，而是避免给用户一个单引擎的假象。

`rate` 口径说明：SQL 侧用 `(max - min) / step`，即桶内增量均值，不做桶边界外推，假设 counter 不重置；PromQL 侧用原生 `rate(metric[step])`，边界处会外推。两者在均匀斜率下结果接近，但**不是同一个函数**，报告中 SQL 与 PromQL 的延迟可比，数值结果不可逐点对比。

---

## 7. 测量方法

### 7.1 单查询

- 每个 (api, query, scope, range) 先跑 1 次不计时（预热缓存与编译计划），再计时 N 次（`repeat`），报告 p50 与 p95。
- 全程开写入：查询与 ingest 并发进行，这是唯一有意义的测法。
- 两个时间区间：6h（step 300s）与 1h（step 60s），对应文章的两种面板粒度。
- **时间范围 clamp**：数据不足 6h 时自动收缩到实际已有数据（`--ingest-start-epoch` 推算），并在 CSV 里写实际 lookback。冒烟跑的 6h 行因此标注为"clamped"，不能当成 6h 结果引用。

### 7.2 并发

- 档位：1 / 8 / 32 / 128 路（1k series）与 1 / 4 路（250k series）。
- 副本去重：1k scope 下每个副本读不同 metric；更大 scope 下每个副本的时间窗错开一个 step。这样 128 个"并发"不是 128 次相同的请求被缓存吃掉。
- 每档跑 `rounds` 轮，记录每个副本的独立延迟，报告 p50/p95 与最大值。

### 7.3 完整性

`committed_samples`（生成器收到的 2xx 计数）必须能对上 `count(*)`：

- 短跑（≤2h）：直接 `count(*)` 全表；
- 长跑：取最近 10 分钟切片行数 × 时长比值外推，并在结果里标注 `count_method`。

完整性 < 99.9% 时结论无效，必须先查原因（通常是写拒绝或 TTL 生效）。

### 7.4 存储

`bytes/sample = 数据目录字节 ÷ 实测样本数`。

- 目录字节包含 WAL、manifest 与 SST，因此**会略高于**文章在 S3 上测得的 4.0 B/sample（那边是纯对象存储字节，且不含 WAL）。
- 报告同时列出各子目录字节（`data/`、`wal/` 等），便于判断差距来自 WAL 还是 SST。
- 容器在 macOS 上跑的是虚拟磁盘，同一份数据的字节数会与 Linux 裸盘有差异，这个差异在结论里明确写出。

### 7.5 机器负载

每 5 秒采样：容器 CPU%、容器内存、数据目录字节（`bench/run_ingest.py` → `system.csv`）。不采宿主全局 CPU，因为生成器本身占用宿主机 CPU，混在一起会误导。

---

## 8. 如何判读结果

| 指标 | 好的样子 | 危险信号 |
|---|---|---|
| committed rate 稳定性 | 60s 滚动 p05/p95 在目标 ±5% 内 | 每次 tick 后掉速 → 写放大或 flush 抖动 |
| bytes/sample | 1–10 B（本地盘，含 WAL） | > 20 B → 标签列膨胀或索引过度 |
| 1k vs 250k 延迟比 | < 10× | 接近 250× → 说明没有按 metric/标签剪枝，退化为全表扫 |
| 128 路并发 p50 | < 10× 单路 | 线性放大 → CPU 已饱和，扩容只能加节点 |
| Q3 相对 Q2 的额外开销 | < 2× | 明显更高 → 说明过滤列没走索引 |

---

## 9. 有效性边界（必须在结论里写清楚）

1. **合成数据**：序列斜率均匀、标签值分布均匀，真实 k8s 会有长尾与热点 pod，实际能力低于本结果。
2. **单机 ≠ 集群**：文章 5+3 节点的数字不能与本结果排名；本结果只能用于"需要多少节点追平"的外推。
3. **存储介质不同**：本地 NVMe vs S3，前者写入更快、后者天然多副本，bytes/sample 口径不同。
4. **时长短**：冒烟 10 分钟，compaction 尚未进入稳态；1 小时档开始有参考价值；24 小时档才与文章同量级。
5. **缓存偏热**：查询在数据刚写入后执行，命中内存/读缓存，代表"运行中系统"而非冷启动。
6. **容器化开销**：Docker Desktop（macOS）与 Linux 裸机存在 I/O 与 CPU 差异，绝对数值不能直接当作生产容量。
7. **未测故障**：节点/磁盘故障、重启恢复未纳入。

---

## 10. 扩展到集群

单机跑通后，把同一套 workload 指向集群只需三处改动：

1. `docker/docker-compose.yml` 换成 GreptimeDB 集群部署（metasrv + 多个 datanode + frontend），或使用官方 Helm chart；
2. 物理表加 `PARTITION ON COLUMNS (service)`——文章的分区维度是 service/pod，GreptimeDB 官方也建议按 `namespace` 类标签分区以打散 datanode 负载；
3. `bench/configs/*.json` 里把 `remote_write_url` 指向 frontend，其余（生成器、查询集、统计口径）完全不变——这正是把工作量参数化的目的。

---

## 11. 复现清单

```bash
# 0. 依赖：docker(compose v2)、go ≥1.24、python ≥3.9（无需第三方包）
./scripts/build.sh                         # 构建 bin/datagen

# 1. 冒烟（本机已验证，约 13 分钟）
./scripts/reset.sh
WARMUP=90 ./scripts/run_suite.sh bench/configs/smoke.json

# 2. 单机主力档（16C/64G 以上）
./scripts/reset.sh
WARMUP=300 ./scripts/run_suite.sh bench/configs/tier-2.5m.json

# 3. 与文章同规模（≥32C/128G，24 小时）
./scripts/reset.sh
nohup ./scripts/run_suite.sh bench/configs/full-25m.json > full-25m.log 2>&1 &

# 4. 文章同构链路（可选）
./scripts/up.sh --with-otel
./bin/datagen -mode expose -pods 250 -series-per-pod 1000 -metrics 1 -listen :9100
```

产物：`results/<config>-<时间戳>/`
- `queries.csv` 全部计时明细（api/query/scope/lookback/step/phase/concurrency/copy/run/latency/status）
- `ingest_samples.jsonl` 5 秒粒度的提交速率
- `system.csv` 容器 CPU/内存/磁盘
- `verify.json` 完整性、bytes/sample
- `report.md` 汇总表
