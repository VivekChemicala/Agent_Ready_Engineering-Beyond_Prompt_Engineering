# query-gateway

> Synthetic repository for a controlled experiment. Fictional services, no real data.

Owner: `team-access`. Runs queries for callers and enforces data access. It is the only place
where access rules are applied to result rows.

- Upstream: `metadata-graph` `GET /v1/datasets/{urn}/columns`, called through `MetadataClient`.
  Responses are validated strictly against `platform-contracts` (pinned in `requirements.txt`);
  a response the pinned contracts do not allow raises `UpstreamContractError` and the query fails
  with 502.
- Models: `query_gateway.models.Column` is an explicit typed model; fields it does not declare are
  dropped when parsing.
- Callers pass their permissions as a set of strings; `dataset:read` is required to query.

## PII masking (DP-1501, platform-contracts 2.4.0)

- Each column carries a `sensitivity` level from metadata-graph (`PUBLIC`, `INTERNAL`, `CONFIDENTIAL`,
  `PII`); a column without one is `INTERNAL`. The gateway never derives levels from tags.
- Without the `pii:read` permission, every non-null value of a `PII` column is replaced with `"***"`
  (nulls stay null). Other levels are not masked. `dataset:read` is still required first (403).
- Successful responses are `{"status": 200, "rows": [...], "masked_columns": [...]}`. `masked_columns`
  lists the `PII` columns in dataset column order when the caller lacks `pii:read` (also when rows are
  empty or all null), and is `[]` otherwise. Error responses are unchanged.
- An upstream level outside the enum fails strict validation -> 502 `UPSTREAM_CONTRACT`.
- Rollout: deploy this service on 2.4.0 before metadata-graph starts emitting `sensitivity`.

## Develop

```bash
scripts/fetch_deps.sh            # or: export PLATFORM_CONTRACTS_PATH=/path/to/platform-contracts
python3 -m pytest -q
python3 -m flake8
METADATA_GRAPH_PATH=/path/to/metadata-graph python3 -m pytest -q tests/test_e2e_metadata_graph.py  # end-to-end
```
