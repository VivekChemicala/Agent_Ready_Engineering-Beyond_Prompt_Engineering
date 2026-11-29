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
