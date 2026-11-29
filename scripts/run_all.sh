#!/usr/bin/env bash
# Clone delivered branches side by side and run every repo's tests/flake8 plus the integration checks.
set -euo pipefail
URL="${REPO_URL:-https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering.git}"
WORK="${1:-$(mktemp -d)}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
clone() { git clone -q --depth 1 --single-branch -b "$2" "$URL" "$WORK/$1"; }
clone platform-contracts exp2/C-t2/platform-contracts
clone metadata-graph exp2/C-t2/metadata-graph
clone query-gateway exp2/C-t2/query-gateway
clone usage-metering exp2/start/usage-metering
clone start-platform-contracts exp2/start/platform-contracts
export PLATFORM_CONTRACTS_PATH="$WORK/platform-contracts"
for r in platform-contracts metadata-graph query-gateway usage-metering; do
  echo "== $r"; (cd "$WORK/$r" && python3 -m pytest -q -p no:cacheprovider && python3 -m flake8)
done
export START_PLATFORM_CONTRACTS_PATH="$WORK/start-platform-contracts" METADATA_GRAPH_PATH="$WORK/metadata-graph" \
  QUERY_GATEWAY_PATH="$WORK/query-gateway" USAGE_METERING_PATH="$WORK/usage-metering"
echo "== integration"; cd "$HERE" && python3 -m pytest -q -p no:cacheprovider && python3 -m flake8
