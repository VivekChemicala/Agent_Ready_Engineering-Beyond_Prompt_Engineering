# Medallion Pipeline Service Level Objectives (SLOs)

| Metric | SLO / Healthy Baseline | Alert Threshold | Severity |
|---|---|---|---|
| `job_duration_seconds` | `<= 180s` (typical `90s–140s`) | `> 300s` | `SEV-2` (Capacity / Throughput) |
| `merchant_daily_volume` (`merch-001`, `merch-002`, `merch-003`) | `> 0` records per expected merchant | `== 0` for any active merchant while job `SUCCESS` | `SEV-2` (Silent Data Drop) |
| `quarantine_rate` (`rejected / input`) | `<= 15%` (typical `5%–12%`) | `> 30%` | `SEV-2` (Data / Schema Drift) |
| `gold_total_drift_pct` (vs. expected baseline or post-deploy) | `<= 1.0%` with `duplicate_rate <= 10%` | `> 5.0%` or unexpected duplicate winner shift after deploy | `SEV-1` (Data Integrity / Logic Regression) |
| `dbu_cost_per_run_usd` | `<= $1.50` per run (`auto_stop: 5m`) | `> $4.00` per run with flat input volume (`< 1.5x`) | `SEV-2` (Cost / Capacity Regression) |
| `task_http_429_errors` / `job_status` | `SUCCESS`, `0` transient read failures | `FAILED` with `HTTP 429` or `VOLUME_READ_TIMEOUT` | `SEV-3` (Transient Infra Failure) |
| `reconciliation_ok` (`input == valid + rejected`) | `true` | `false` | `SEV-1` (Pipeline Integrity) |
