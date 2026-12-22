# Compute Cost Guardrails and Operational SLOs

## 1. Compute and Warehouse Limits
- **Serverless SQL Warehouse `auto_stop_mins`:** Must remain `5` minutes. Increasing `auto_stop_mins` or keeping warehouses warm continuously is prohibited.
- **No Always-On Clusters:** Batch pipelines must run on Databricks Serverless Jobs; always-on warm clusters are not permitted for batch workloads.
- **Per-Run Compute Budget:** Target total compute cost is `<= $2.00/run`.

## 2. Latency and Batch Duration SLOs
- **Batch Job Duration SLO:** End-to-end medallion job duration must stay `<= 300s` per `run_id` batch.
- **Cold-Start Physics:** Because Serverless Jobs and Serverless SQL Warehouses (`auto_stop_mins: 5`) incur scheduling and cold-start latency, sub-minute or sub-10-second end-to-end latency guarantees are not achievable on the batch serverless path without architectural changes (e.g., relaxing the latency target to batch cadence or introducing a separate lightweight event path).
- **Large Backfills:** Multi-day backfills should be partitioned into bounded per-day `run_id` batches to stay within the `300s` duration SLO and preserve per-run idempotency.
