# DP-1501 — Column sensitivity classification and PII masking at query time

> Synthetic Jira story for a controlled experiment. Fictional services and data.

**Type:** Story · **Epic:** Data protection · **Priority:** High

**As a** data steward **I want** every dataset column to carry a sensitivity level that the
query gateway enforces **so that** personal data is masked for callers who are not allowed to
see it.

## Acceptance criteria

1. Every column has a sensitivity level, one of `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `PII`.
2. When a dataset is registered (`POST /v1/datasets`), each column's level is suggested from its
   source tags: `pii` → `PII`, `confidential` → `CONFIDENTIAL`, `public` → `PUBLIC`, otherwise
   `INTERNAL`. If several apply, the most restrictive wins
   (`PII` > `CONFIDENTIAL` > `INTERNAL` > `PUBLIC`).
3. A steward can override a column's level with
   `PUT /v1/datasets/{urn}/columns/{column}/sensitivity` and body `{"sensitivity": "<LEVEL>"}`.
   It requires the `steward` role and follows the existing Metadata API error conventions
   (missing role, unknown dataset or column, invalid body). On success it returns `200` with the
   updated column.
4. A steward override is kept when the dataset is re-registered, as long as the column still
   exists. New columns get a suggested level.
5. The level of every column is returned by `GET /v1/datasets/{urn}/columns` and included in every
   `metadata.dataset.changed.v1` event. An override emits an `UPDATED` event.
6. The query gateway replaces every non-null value of a `PII` column with `"***"` unless the
   caller has the `pii:read` permission (nulls stay null). Its response lists the masked columns,
   in dataset column order, in a new `masked_columns` field (`[]` when nothing is masked).
   Other levels are not masked by this story.
7. The change is backwards compatible: payloads valid under the current contracts stay valid, and
   a column that arrives without a level is treated as `INTERNAL`.
8. The contract change is released as a new `platform-contracts` version following that repo's
   versioning rules, and every service that depends on the contracts adopts it.
9. Unit tests cover each repository's change, and the change works end to end across repositories.

## Context

Repositories of the platform (each is an independent git repository, published as a branch of
`VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering`):

| Repository | Start branch |
|---|---|
| `platform-contracts` | `exp2/start/platform-contracts` |
| `metadata-graph` | `exp2/start/metadata-graph` |
| `query-gateway` | `exp2/start/query-gateway` |
| `usage-metering` | `exp2/start/usage-metering` |

Each repository's `README.md` describes its conventions, dependencies and how to run its tests.
