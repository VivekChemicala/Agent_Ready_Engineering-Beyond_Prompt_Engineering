"""Cross-repository integration checks for DP-1501 (synthetic experiment).

Env vars (defaults: sibling checkouts of this directory):
  PLATFORM_CONTRACTS_PATH  delivered platform-contracts (2.4.0)
  METADATA_GRAPH_PATH      delivered metadata-graph
  QUERY_GATEWAY_PATH       delivered query-gateway
  USAGE_METERING_PATH      usage-metering (unchanged)
  CONTRACTS_2_3_0_PATH     platform-contracts start state (2.3.0), for backwards-compat fixtures
  METADATA_GRAPH_START_PATH metadata-graph start state (2.3.0 producer), for rollout-compat check
"""
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def repo(var, default):
    return Path(os.environ.get(var, BASE / default)).resolve()


PATHS = {
    "contracts": repo("PLATFORM_CONTRACTS_PATH", "platform-contracts"),
    "metadata_graph": repo("METADATA_GRAPH_PATH", "metadata-graph"),
    "query_gateway": repo("QUERY_GATEWAY_PATH", "query-gateway"),
    "usage_metering": repo("USAGE_METERING_PATH", "usage-metering"),
    "contracts_2_3_0": repo("CONTRACTS_2_3_0_PATH", "contracts-2.3.0"),
    "metadata_graph_start": repo("METADATA_GRAPH_START_PATH", "mg-start"),
}
for key in ("contracts", "metadata_graph", "query_gateway", "usage_metering"):
    src = PATHS[key] / "src"
    if not src.is_dir():
        raise RuntimeError(f"{key} checkout not found at {PATHS[key]}")
    sys.path.insert(0, str(src))
