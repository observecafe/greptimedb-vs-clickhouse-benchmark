#!/usr/bin/env bash
# One-command benchmark run: schema -> ingest -> queries (during ingest) -> verify -> report.
#
#   ./scripts/run_suite.sh bench/configs/smoke.json
#
# Queries run *while ingest is at full rate*, which is the whole point: a
# backend that is only fast on a quiet database is not a metrics backend.
set -euo pipefail
cd "$(dirname "$0")/.."

CONFIG="${1:-bench/configs/smoke.json}"
WARMUP="${WARMUP:-60}"
RUN_NAME="$(python3 -c "import json,sys;print(json.load(open('$CONFIG'))['name'])")"
OUT="results/${RUN_NAME}-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
cp "$CONFIG" "$OUT/config.json"

echo "== run: $RUN_NAME"
echo "== out: $OUT"

# A run that appends to an existing data directory measures a mixture of two
# runs and silently doubles the row count. Refuse unless the caller says so.
DATA_DIR="docker/data"
if [[ -d "$DATA_DIR" ]] && [[ -n "$(ls -A "$DATA_DIR" 2>/dev/null || true)" ]]; then
  if [[ "${ALLOW_DIRTY:-0}" != "1" ]]; then
    echo "!! $DATA_DIR is not empty: this run would append to an earlier dataset." >&2
    echo "   run ./scripts/reset.sh first, or set ALLOW_DIRTY=1 to append on purpose." >&2
    exit 1
  fi
  echo "!! appending to existing $DATA_DIR (ALLOW_DIRTY=1)"
fi

./scripts/up.sh
python3 bench/create_schema.py --config "$CONFIG" | tee "$OUT/schema.txt"

python3 -u bench/run_ingest.py --config "$CONFIG" --out "$OUT" &
INGEST_PID=$!
trap 'kill $INGEST_PID 2>/dev/null || true' INT TERM

# run_ingest writes ingest_meta.json before the first sample; wait for it
# instead of racing it, otherwise the query phase starts without a start time.
for _ in $(seq 1 60); do
  [[ -f "$OUT/ingest_meta.json" ]] && break
  sleep 1
done
START_EPOCH="$(python3 -c "import json;print(json.load(open('$OUT/ingest_meta.json'))['started_at'])")"
echo "== warm-up ${WARMUP}s before querying"
sleep "$WARMUP"

python3 -u bench/run_queries.py --config "$CONFIG" --out "$OUT" --ingest-start-epoch "$START_EPOCH"

echo "== waiting for ingest to finish"
wait "$INGEST_PID" || echo "!! ingest exited non-zero, continuing to verification"

python3 bench/verify.py --config "$CONFIG" --out "$OUT"
python3 bench/report.py --out "$OUT"

echo "== done: $OUT"
