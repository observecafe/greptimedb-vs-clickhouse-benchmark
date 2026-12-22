#!/usr/bin/env bash
# 单后端（GreptimeDB）快速入口，等价于 run_suite_promql.sh 只跑 greptime。
# 保留这个文件名是为了不打断老的肌肉记忆。
exec "$(dirname "$0")/run_suite_promql.sh" "${1:-bench/configs/promql-smoke.json}" "${2:-greptime}"
