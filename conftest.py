"""Cross-repository integration checks for DP-1501 (synthetic experiment).

Repos are resolved from env vars (defaults: sibling checkouts of this directory):
PLATFORM_CONTRACTS_PATH, METADATA_GRAPH_PATH, QUERY_GATEWAY_PATH, USAGE_METERING_PATH,
START_PLATFORM_CONTRACTS_PATH (the 2.3.0 release, for backwards-compatibility checks).
"""
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def repo(env, name):
    return Path(os.environ.get(env, BASE / name)).resolve()


CONTRACTS = repo("PLATFORM_CONTRACTS_PATH", "platform-contracts")
START_CONTRACTS = repo("START_PLATFORM_CONTRACTS_PATH", "start-platform-contracts")
METADATA_GRAPH = repo("METADATA_GRAPH_PATH", "metadata-graph")
QUERY_GATEWAY = repo("QUERY_GATEWAY_PATH", "query-gateway")
USAGE_METERING = repo("USAGE_METERING_PATH", "usage-metering")

for p in (CONTRACTS, METADATA_GRAPH, QUERY_GATEWAY, USAGE_METERING):
    sys.path.insert(0, str(p / "src"))
