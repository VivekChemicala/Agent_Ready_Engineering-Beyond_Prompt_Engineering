"""Puts the side-by-side checkouts on sys.path.

Layout (override with env vars): ../platform-contracts, ../metadata-graph, ../query-gateway, ../usage-metering.
"""
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
REPOS = {
    "platform-contracts": Path(os.environ.get("PLATFORM_CONTRACTS_PATH") or BASE / "platform-contracts"),
    "metadata-graph": Path(os.environ.get("METADATA_GRAPH_PATH") or BASE / "metadata-graph"),
    "query-gateway": Path(os.environ.get("QUERY_GATEWAY_PATH") or BASE / "query-gateway"),
    "usage-metering": Path(os.environ.get("USAGE_METERING_PATH") or BASE / "usage-metering"),
}
for repo in REPOS.values():
    sys.path.insert(0, str(repo / "src"))
