#!/usr/bin/env bash
# The quick self-check: 250k series, 10 minutes, everything wired the way the
# big tiers are. If this passes, the code paths work; the numbers it produces
# are about a laptop, not about GreptimeDB's ceiling.
set -euo pipefail
cd "$(dirname "$0")/.."
WARMUP="${WARMUP:-90}" exec ./scripts/run_suite.sh bench/configs/smoke.json
