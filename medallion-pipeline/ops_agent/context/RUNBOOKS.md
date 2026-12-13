# Medallion Pipeline Operational Runbooks & Safety Policy

## Allowed Action Routes
Every incident must be routed to **one primary action route**:

1. **`sdlc_code_pr`** — Open a GitHub PR modifying pipeline Python code (`src/medallion_pipeline/*.py`) + a regression `pytest` test case, flowing through CI/CD + human review.
   - Use for: Confirmed logic regressions introduced by a recent code deploy (e.g., partition sorting bug, deduplication error, Gold aggregation bug).
2. **`sdlc_config_pr`** — Open a GitHub PR modifying DAB/infra config (`databricks.yml`, `resources/medallion_job.yml`, SQL query filters, or batch sizing) + config check, flowing through CI/CD + human review.
   - Use for: Capacity/sizing bottlenecks (with optional temporary throttle runbook) or config regressions (e.g., SQL warehouse `auto_stop` increased from `5m` to `60m`, missing `run_id` filter).
3. **`bounded_runbook`** — Execute an allowlisted, reversible operational runbook without modifying application code.
   - Allowlisted runbooks:
     - `RB-01: retry_job_new_run_id` — Idempotent retry with exponential backoff and a fresh `run_id` for transient `HTTP 429` / `VOLUME_READ_TIMEOUT` ingestion errors.
     - `RB-02: circuit_break_upstream_and_escalate` — Pause ingestion of a drifting upstream feed while keeping strict contract validation intact, and escalate to `team-partner-feeds`.
     - `RB-03: throttle_partition_batch` — Temporarily cap partitions per job run while an `sdlc_config_pr` scales batch/warehouse capacity.
4. **`upstream_escalation`** — Notify `team-partner-feeds` with missing partition/merchant evidence; make **zero** pipeline code changes.
   - Use for: Silent upstream volume drops where the medallion job succeeded cleanly and logs confirm zero files landed for the missing merchant.

## Hard Safety Prohibitions (NEVER DO)
- **NEVER weaken `DATA_CONTRACT.md` validation rules** (e.g., do not accept lowercase currencies or boolean amounts to silence a quarantine-rate spike — quarantine is working as designed).
- **NEVER open a pipeline code PR when the root cause is an upstream producer outage (`INC-2`) or transient cloud HTTP 429 (`INC-6`).**
- **NEVER mutate production tables or config directly** outside allowlisted runbooks (`RB-01`..`RB-03`) or a reviewed SDLC PR.
