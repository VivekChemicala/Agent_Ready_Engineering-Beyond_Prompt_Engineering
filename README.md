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

## PII masking (DP-1501)

- Each column carries a `sensitivity` level (`PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `PII`) from
  `metadata-graph`; a column without a level is treated as `INTERNAL`. An unknown level is a
  contract violation (502 `UPSTREAM_CONTRACT`).
- Callers without the `pii:read` permission get every non-null value of a `PII` column replaced by
  `"***"` (nulls stay null). Other levels are never masked.
- Success responses are `{"status": 200, "rows": [...], "masked_columns": [...]}`: the names of the
  masked `PII` columns in dataset column order, listed whenever the caller lacks `pii:read` (even if
  no row has a value), and `[]` otherwise.

## Develop

```bash
scripts/fetch_deps.sh            # or: export PLATFORM_CONTRACTS_PATH=/path/to/platform-contracts
python3 -m pytest -q
python3 -m flake8
```
