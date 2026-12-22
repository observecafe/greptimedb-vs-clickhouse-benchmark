#!/usr/bin/env bash
# PromQL 对照跑：GreptimeDB 与 ClickHouse 各跑一遍完全相同的流程。
#
#   ./scripts/run_suite_promql.sh bench/configs/promql-smoke.json
#   ./scripts/run_suite_promql.sh bench/configs/promql-1m.json clickhouse   # 只跑一个后端
#
# 每个后端的顺序都是：起库 -> 建表 -> 灌数（同时跑查询）-> verify -> report。
# 两个后端串行执行，各自的数据目录互不影响；同一 (query, scope, range) 的
# 两行结果唯一差异就是 backend 列。
#
# 可选环境变量：
#   WARMUP=300      查询前先让写入跑多久（默认 300s）
#   DURATION=600    覆盖写入时长，方便先跑短测
#   ALLOW_DIRTY=1   允许往非空数据目录里追加（默认拒绝）
set -euo pipefail
cd "$(dirname "$0")/.."

CONFIG="${1:-bench/configs/promql-smoke.json}"
BACKENDS="${2:-greptime,clickhouse}"
WARMUP="${WARMUP:-300}"
# 让 up 脚本（docker compose）看到同一份数据目录变量，否则"检查的目录"和
# "实际挂载的目录"会分叉。
[[ -n "${DATA_DIR:-}" ]] && export DATA_DIR
[[ -n "${CLICKHOUSE_DATA_DIR:-}" ]] && export CLICKHOUSE_DATA_DIR

RUN_NAME="$(python3 -c "import json,sys;print(json.load(open('$CONFIG'))['name'])")"

for B in ${BACKENDS//,/ }; do
  case "$B" in
    # 数据目录跟随 up 脚本的变量，别让"检查的目录"和"实际挂载的目录"分叉。
    greptime)   UP=./scripts/up.sh;    VERIFY=bench/verify.py
                DATA_DIR_PATH="docker/$(basename "${DATA_DIR:-./data}")" ;;
    clickhouse) UP=./scripts/up-ch.sh; VERIFY=bench/verify_ch.py
                DATA_DIR_PATH="${CLICKHOUSE_DATA_DIR:-docker/data-clickhouse}"
                DATA_DIR_PATH="${DATA_DIR_PATH#./}" ;;
    *) echo "!! unknown backend: $B" >&2; exit 2 ;;
  esac

  OUT="results/${B}-${RUN_NAME}-$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$OUT"
  cp "$CONFIG" "$OUT/config.json"
  echo "== run: $RUN_NAME ($B)"
  echo "== out: $OUT"

  # 追加到已有数据目录等于把两次跑测混在一起，行数会悄悄翻倍。默认拒绝。
  if [[ -d "$DATA_DIR_PATH" ]] && [[ -n "$(ls -A "$DATA_DIR_PATH" 2>/dev/null || true)" ]]; then
    if [[ "${ALLOW_DIRTY:-0}" != "1" ]]; then
      echo "!! ${DATA_DIR_PATH} 非空：这次跑会追加到上一次的数据集上。" >&2
      echo "   rm -rf ${DATA_DIR_PATH} 之后重跑，或设 ALLOW_DIRTY=1 故意追加。" >&2
      exit 1
    fi
    echo "!! 追加到已有 ${DATA_DIR_PATH}（ALLOW_DIRTY=1）"
  fi

  "$UP"
  if [[ "$B" == "greptime" ]]; then
    python3 bench/create_schema.py --config "$CONFIG" | tee "$OUT/schema.txt"
  else
    python3 bench/create_schema_ch.py --config "$CONFIG" | tee "$OUT/schema.txt"
  fi

  INGEST_ARGS=()
  if [[ -n "${DURATION:-}" ]]; then
    INGEST_ARGS+=(--duration-override "$DURATION")
  fi
  python3 -u bench/run_ingest.py --config "$CONFIG" --out "$OUT" --backend "$B" \
    ${INGEST_ARGS[@]+"${INGEST_ARGS[@]}"} &
  INGEST_PID=$!
  trap 'kill $INGEST_PID 2>/dev/null || true' INT TERM

  # run_ingest 在第一笔样本之前就写好 ingest_meta.json；等它而不是抢它。
  for _ in $(seq 1 60); do
    [[ -f "$OUT/ingest_meta.json" ]] && break
    sleep 1
  done
  START_EPOCH="$(python3 -c "import json;print(json.load(open('$OUT/ingest_meta.json'))['started_at'])")"
  echo "== warm-up ${WARMUP}s before querying"
  sleep "$WARMUP"

  python3 -u bench/run_queries.py --config "$CONFIG" --out "$OUT" \
    --backend "$B" --ingest-start-epoch "$START_EPOCH"

  echo "== waiting for ingest to finish"
  wait "$INGEST_PID" || echo "!! ingest exited non-zero, continuing to verification"

  python3 "$VERIFY" --config "$CONFIG" --out "$OUT"
  python3 bench/report.py --out "$OUT"

  echo "== done: $OUT"
done
