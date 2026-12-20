#!/usr/bin/env bash
# Build the load generator into ./bin/datagen.
set -euo pipefail
cd "$(dirname "$0")/.."

# goproxy.io / goproxy.cn are friendlier than proxy.golang.org from CN networks.
export GOPROXY="${GOPROXY:-https://proxy.golang.org,direct}"
if ! (cd datagen && go mod download >/dev/null 2>&1); then
  echo "default proxy failed, retrying with goproxy.cn" >&2
  export GOPROXY="https://goproxy.cn,direct"
fi

mkdir -p bin
(cd datagen && go build -trimpath -o ../bin/datagen .)
echo "built bin/datagen: $(bin/datagen -dry-run -pods 1 -series-per-pod 1 -metrics 1 2>&1 | head -1)"
