# Past Incident Postmortems (Synthetic Operational Memory)

## PM-2026-101: Transient HTTP 429 Throttling on UC Volume Reads
- **Date:** 2026-10-14 | **Layer:** `config/infra` (observed in `ingestion`)
- **Symptom:** Ingestion task failed mid-run after reading 2 of 3 partitions with `HTTP 429 Too Many Requests` / `VOLUME_READ_TIMEOUT`.
- **Root Cause:** Transient cloud storage API throttling during peak workspace window.
- **Resolution:** Executed `RB-01: retry_job_new_run_id` with exponential backoff. Succeeded on first retry. No code or config PR needed.

## PM-2026-108: Upstream Currency Format Drift (`merch-003`)
- **Date:** 2026-11-03 | **Layer:** `upstream` (observed in `transformation` quarantine)
- **Symptom:** Quarantine rate jumped from `7%` to `58%` with `INVALID_CURRENCY` (`"usd"`) and `SCHEMA_VIOLATION` (`amount: true`).
- **Root Cause:** Partner producer deployed a serializer bug sending lowercase ISO codes and boolean flags.
- **Resolution:** Executed `RB-02: circuit_break_upstream_and_escalate` to `team-partner-feeds`. Rejected an early suggestion to make currency matching case-insensitive because `DATA_CONTRACT.md` requires strict uppercase ISO-4217.

## PM-2026-114: Serverless SQL Auto-Stop Drift Causing DBU Spike
- **Date:** 2026-11-22 | **Layer:** `config/infra`
- **Symptom:** Daily DBU cost jumped `4.8x` despite flat input record volume.
- **Root Cause:** Config PR accidentally set `auto_stop_mins: 60` (instead of `5`) on the Serverless SQL Warehouse and removed `WHERE run_id = ...` from dashboard queries.
- **Resolution:** Opened `sdlc_config_pr` restoring `auto_stop_mins: 5` and adding the `run_id` filter. Cost returned to `$0.95/run`.
