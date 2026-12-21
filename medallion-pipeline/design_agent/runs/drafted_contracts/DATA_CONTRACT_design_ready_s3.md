# Synthetic Merchant Transaction Medallion Pipeline Data Contract
## 1. Input Source & Partitioning Contract

*   Input files are JSONL partitions stored in a Unity Catalog Volume under `/Volumes/<catalog>/synthetic_medallion/raw/<run_id>/`.
*   File naming pattern: `partition-<N>.jsonl`, where `<N>` is a numeric partition identifier.
*   Ignore non-matching files (e.g., `README.md`, `partition-abc.jsonl`).
*   Partition ordering requirement: **numeric ordering** (`partition-2` before `partition-10`) because transaction deduplication is order-dependent within a `run_id`.
*   Character encoding: UTF-8. Malformed records due to encoding issues are quarantined with `MALFORMED_JSON`.

## 2. Record Schema & Type Constraints

*   Required fields:
    *   `transaction_id` (string, non-null)
    *   `merchant_id` (string, non-null)
    *   `customer_id` (string, non-null)
    *   `amount` (numeric, non-null, finite, positive)
    *   `currency` (string, non-null, one of `USD`, `EUR`, `GBP`, `JPY`, uppercase)
    *   `event_time` (ISO-8601 UTC timestamp, non-null)
*   Allowed categorical/enum values:
    *   `currency`: `USD`, `EUR`, `GBP`, `JPY` (case-sensitive, uppercase)
*   Timestamp format and timezone expectations:
    *   `event_time`: ISO-8601 UTC (e.g., `2023-07-25T14:30:00Z`)

## 3. Ordered Validation Precedence & Quarantine Rules

1.  **Malformed JSON**: JSON decoding failure (`MALFORMED_JSON`)
2.  **Schema Violation**: Missing or incorrect type for required fields (`SCHEMA_VIOLATION`)
3.  **Invalid Currency**: `currency` not one of `USD`, `EUR`, `GBP`, `JPY` (`INVALID_CURRENCY`)
4.  **Null Customer ID**: `customer_id` is null or missing (`NULL_CUSTOMER_ID`)
5.  **Duplicate Transaction**: Duplicate `transaction_id` within the `run_id` scope (`DUPLICATE_TRANSACTION`)

Quarantined records preserve the raw input payload and include the corresponding reason code.

## 4. Deduplication Semantics

*   Deduplication key: `transaction_id`
*   Scope: per-`run_id`
*   Tie-breaker rule: **first-seen** (based on numeric partition order and record order within a partition)

## 5. Output Layer Schemas & Aggregation Formulas

### Bronze (`<catalog>.ingestion.raw_events`)

*   Preserves the raw input JSONL payloads.

### Silver (`<catalog>.transformation.valid_transactions`)

*   Columns:
    *   `transaction_id`
    *   `merchant_id`
    *   `customer_id` (tokenized using deterministic salted hashing, e.g., `HMAC-SHA256` with a secret-scoped salt)
    *   `amount`
    *   `currency`
    *   `event_time`

### Quarantine (`<catalog>.quarantine.rejected_transactions`)

*   Columns:
    *   `raw_payload` (raw input JSON record)
    *   `reason_code` (one of `MALFORMED_JSON`, `SCHEMA_VIOLATION`, `INVALID_CURRENCY`, `NULL_CUSTOMER_ID`, `DUPLICATE_TRANSACTION`)

### Gold (`<catalog>.consumption.daily_merchant_summary`)

*   Columns:
    *   `run_id`
    *   `merchant_id`
    *   `currency`
    *   `event_date` (derived from `event_time`)
    *   `transaction_count`
    *   `total_amount`
    *   `avg_amount` (`total_amount` / `transaction_count`)
    *   `unique_customers` (distinct count of tokenized `customer_id`)

### Gold (`<catalog>.consumption.run_metrics`)

*   Columns:
    *   `run_id`
    *   `input_records`
    *   `valid_records`
    *   `rejected_records`
    *   `reconciliation_passed` (boolean indicating whether `input_records == valid_records + rejected_records`)

## 6. Reconciliation & Idempotency Invariants

*   Exact record-count reconciliation equation: `input_records == valid_records + rejected_records`
*   Idempotency mechanism: `run_id`-scoped Delta `replaceWhere` semantics ensure that re-running the same `run_id` is strictly idempotent and never mutates historical rows belonging to a prior `run_id`.