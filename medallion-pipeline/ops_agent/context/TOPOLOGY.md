# Medallion Pipeline Operational Topology

## End-to-End Lineage
```text
upstream-merchant-feeds (merch-001, merch-002, merch-003)
        |
        v  (JSONL partitions: partition-<N>.jsonl)
Unity Catalog Volume (/Volumes/<catalog>/synthetic_medallion/raw/<run_id>/)
        |
        v
[Task 1: ingestion]       -> <catalog>.ingestion.raw_events
        |
        v
[Task 2: transformation]  -> <catalog>.transformation.valid_transactions
                          -> <catalog>.quarantine.rejected_transactions
        |
        v
[Task 3: consumption]     -> <catalog>.consumption.daily_merchant_summary
                          -> <catalog>.consumption.run_metrics
        |
        v
downstream-bi-dashboards (Serverless SQL Warehouse queries filtered by run_id)
```

## Component Ownership & Blast Radius
| Component | Owner | Responsible For | Blast Radius When Broken |
|---|---|---|---|
| `upstream` (`upstream-merchant-feeds`) | Partner Data Producers (`team-partner-feeds`) | Delivering valid JSONL partitions conforming to `DATA_CONTRACT.md` | Missing merchant rows or high quarantine rates |
| `ingestion` (`src/medallion_pipeline/ingestion.py`) | Data Platform (`team-data-platform`) | Numeric partition discovery (`partition-2` before `partition-10`), UTF-8-safe reads, Volume I/O | Job failures, wrong partition ordering, downstream dedup drift |
| `transformation` (`src/medallion_pipeline/transformation.py`) | Data Platform (`team-data-platform`) | Ordered validation, exact reason codes, transaction deduplication | Incorrect Silver rows, wrong quarantine reason codes |
| `consumption` (`src/medallion_pipeline/consumption.py`) | Data Platform (`team-data-platform`) | Daily merchant Gold aggregates (`total_amount`, `avg_amount`, `unique_customers`) and reconciliation | Wrong Gold KPIs or reconciliation failure |
| `config/infra` (`databricks.yml`, `resources/medallion_job.yml`, SQL Warehouse) | Platform Ops (`team-platform-ops`) | Serverless job sizing/batching, SQL warehouse `auto_stop` (must remain `5m`), query `run_id` filters, UC Volume quotas | SLA duration breaches, DBU cost spikes, transient HTTP 429 throttling |
