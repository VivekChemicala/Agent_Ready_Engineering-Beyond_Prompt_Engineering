# Medallion Pipeline Architecture Principles

## 1. Medallion Layer Separation
- **Bronze (`<catalog>.ingestion.raw_events`):** Immutable raw landing record of ingested JSONL partitions. Preserves source payloads for auditability and replay without mutating upstream business fields.
- **Silver (`<catalog>.transformation.valid_transactions`) & Quarantine (`<catalog>.quarantine.rejected_transactions`):** Deterministic, ordered validation separates valid transactions from rejected records with explicit reason codes.
- **Gold (`<catalog>.consumption.daily_merchant_summary`, `<catalog>.consumption.run_metrics`):** Aggregated business KPIs and per-run operational/reconciliation metrics consumed by downstream BI dashboards.

## 2. Idempotency and Write Semantics
- Every pipeline execution is scoped by a unique `run_id`.
- Table writes use `run_id`-scoped Delta `replaceWhere` semantics so re-running the same `run_id` is strictly idempotent and never mutates historical rows belonging to a prior `run_id`.
- Historical corrections or late-arriving adjustments must use append/adjustment patterns or separate views rather than in-place mutations of previous `run_id` partitions.

## 3. Data Contract Preservation
- Validation rules defined in the pipeline data contract are strict engineering invariants.
- **Never weaken or bypass validation rules** (such as positive-`amount` checks, uppercase ISO currency checks, non-null required identifiers, or ordered first-failure precedence) to silence alerts, accommodate malformed partner feeds, or simplify backfills.
- Partner feed format issues must be handled via explicit pre-landing normalization adapters or versioned schema/contract extensions—never by silently disabling quarantine rules.

## 4. Reconciliation and Partition Ordering Invariants
- Every run must preserve exact record reconciliation: `input_records == valid_records + rejected_records`.
- Input JSONL files follow `partition-<N>.jsonl` naming and must be discovered and processed in **numeric** partition order (`partition-2` before `partition-10`) because transaction deduplication is order-dependent within a `run_id`.
- Deduplication scope is per-`run_id`; batching multi-day historical data into a single `run_id` alters deduplication scope and risks breaching job duration SLOs.
