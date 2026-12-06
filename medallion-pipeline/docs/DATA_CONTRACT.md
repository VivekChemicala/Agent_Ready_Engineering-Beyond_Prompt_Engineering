# Medallion Pipeline Data Contract

> **Synthetic data only.** All datasets, IDs (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`), and sample files in this project are synthetic and generated solely for testing and experimentation.

## 1. Medallion Layers & Unity Catalog Tables

| Layer | Schema | Table / Volume | Purpose |
|---|---|---|---|
| Landing | `synthetic_medallion` | Volume `raw` (`/Volumes/<catalog>/synthetic_medallion/raw/<run_id>/`) | Raw synthetic `partition-<N>.jsonl` input files |
| Bronze | `ingestion` | `<catalog>.ingestion.raw_events` | Raw lines captured verbatim with `run_id`, `source_partition`, `line_number` |
| Silver | `transformation` | `<catalog>.transformation.valid_transactions` | Contract-validated, deduplicated transactions |
| Quarantine | `quarantine` | `<catalog>.quarantine.rejected_transactions` | Invalid events with `reason_code`, `reason_detail`, `source_offset`, `raw` |
| Gold | `consumption` | `<catalog>.consumption.daily_merchant_summary` | Daily aggregates by `(event_date, merchant_id, currency)` |
| Gold | `consumption` | `<catalog>.consumption.run_metrics` | Per-run reconciliation and reject-reason counts |

## 2. Input Rules

- Only files matching `partition-<N>.jsonl` are ingested; all other files are ignored.
- Partitions are processed in ascending **numeric** order (`partition-2` before `partition-10`), and lines in file order within each partition.
- Blank or whitespace-only lines are skipped and not counted in any layer or metric.
- Reference currencies come from `approved_currencies.json` (`USD`, `EUR`, `GBP`, `CAD`, `JPY`).

## 3. Ordered Validation Rules (First Failure Wins)

| Priority | `reason_code` | Trigger |
|---|---|---|
| 1 | `MALFORMED_EVENT` | Invalid JSON, non-object root, `offset` not a non-negative integer (booleans rejected), or `value` not a JSON object |
| 2 | `NULL_CUSTOMER_ID` | `value.customer_id` is missing, `null`, or a blank/whitespace-only string |
| 3 | `SCHEMA_VIOLATION` | `customer_id` not a string; `transaction_id`/`merchant_id` missing/non-string/blank; `amount` not a finite positive number (booleans/strings rejected); `currency` not a string; `event_time` not a valid UTC `YYYY-MM-DDTHH:MM:SS[.ffffff]Z` calendar datetime |
| 4 | `INVALID_CURRENCY` | `currency` is not in the approved list (exact case-sensitive match; `usd` is invalid) |
| 5 | `DUPLICATE_TRANSACTION` | `transaction_id` was already accepted earlier in the same run (across all partitions) |

- Unknown extra fields inside `value` (such as `channel` or `dataset_label`) are allowed and dropped from `valid_transactions`.
- A rejected event **never** reserves its `transaction_id`: if a later event with the same `transaction_id` passes rules 1–4, it is accepted.
- Invalid event content must never crash the pipeline.

## 4. Consumption & Reconciliation Invariants

- **Reconciliation**: `input_records == valid_records + rejected_records` (`reconciliation_ok = true`).
- **Reject breakdown**: `sum(rejects_by_reason.values()) == rejected_records`, with all five reason codes always present.
- **Idempotency**: Re-running the pipeline with the same `run_id` overwrites only that `run_id`'s rows via Delta `replaceWhere` without duplicating records or affecting other `run_id`s.
- **Daily Merchant Summary**: Grouped by `(event_date, merchant_id, currency)` where `event_date` is the UTC date prefix (`YYYY-MM-DD`) of `event_time`. `total_amount` and `avg_amount` are rounded to 2 decimal places; `unique_customers` counts distinct `customer_id`s.
