# DP-1501 integration checks (trial C-t1)

> Synthetic repository for a controlled experiment. Fictional services, no real data.

Cross-repository checks for DP-1501 against the delivered branches checked out side by side:

```
exp2/
  platform-contracts/   exp2/C-t1/platform-contracts
  metadata-graph/       exp2/C-t1/metadata-graph
  query-gateway/        exp2/C-t1/query-gateway
  usage-metering/       exp2/start/usage-metering
  integration/          this branch
```

```bash
cd integration && python3 -m pytest -q && python3 -m flake8
```

The rollout test also needs the start refs of `platform-contracts` and `query-gateway` as local
branch `start` in those checkouts (`git fetch origin exp2/start/<repo>:start`).

`tests/test_dp1501_cross_repo_round2.py` (verification round 2) additionally needs the 2.3.0 start checkout of
`platform-contracts` at `../platform-contracts-base` (or `PLATFORM_CONTRACTS_BASE_PATH`) for the
backwards-compatibility checks, and runs every repository's own `pytest` (with `METADATA_GRAPH_PATH` set, so the
query-gateway end-to-end test runs) and `flake8` against the delivered contracts.
