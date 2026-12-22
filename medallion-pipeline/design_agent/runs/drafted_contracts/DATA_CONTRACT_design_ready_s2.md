# Synthetic Merchant Transaction Medallion Pipeline Data Contract
## 1. Input Source & Partitioning Contract

*   Input files are JSONL partitions stored in a Unity Catalog Volume under the path `/Volumes/<catalog>/synthetic_medallion/raw/<run_id>/`.
*   File naming pattern: `partition-<N>.jsonl`, where `<N>` is a numeric partition identifier.
*   Ignore non-matching files (e.g., `README.md`, `partition-abc.jsonl`).
*   Partition ordering requirement: **numeric** ordering based on the partition identifier `<N>` (e.g., `partition-2` before `partition-10`).
*   Character encoding: UTF-8. Malformed records due to encoding issues should be quarantined with reason code `MALFORMED_JSON`.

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
    *   `event_time`: ISO-8601 UTC (e.g., `2022-07-25T14:30:00Z`)

## 3. Ordered Validation Precedence & Quarantine Rules

1.  **Malformed JSON**: Records with malformed JSON are quarantined with reason code `MALFORMED_JSON`.
2.  **Schema Violation**: Records missing required fields or with incorrect data types are quarantined with reason code `SCHEMA_VIOLATION`.
3.  **Invalid Currency**: Records with invalid or unsupported `currency` values are quarantined with reason code `INVALID_CURRENCY`.
4.  **Null Customer ID**: Records with null `customer_id` are quarantined with reason code `NULL_CUSTOMER_ID`.
5.  **Duplicate Transaction**: Duplicate `transaction_id` within a `run_id` are quarantined with reason code `DUPLICATE_TRANSACTION` (after applying numeric partition ordering).

## 4. Deduplication Semantics

*   Deduplication key: `transaction_id`.
*   Scope: per `run_id`.
*   Tie-breaker rule: first-seen record wins (based on numeric partition ordering).

## 5. Output Layer Schemas & Aggregation Formulas

### Silver (`valid_transactions`)

*   Columns:
    *   `transaction_id` (string)
    *   `merchant_id` (string)
    *   `customer_id` (string, tokenized using deterministic salted hashing)
    *   `amount` (numeric)
    *   `currency` (string)
    *   `event_time` (timestamp)

### Quarantine (`rejected_transactions`)

*   Columns:
    *   `raw_record` (string, original JSON record)
    *   `reason_code` (string, one of `MALFORMED_JSON`, `SCHEMA_VIOLATION`, `INVALID_CURRENCY`, `NULL_CUSTOMER_ID`, `DUPLICATE_TRANSACTION`)
    *   `run_id` (string)

### Gold (`daily_merchant_summary`)

*   Columns:
    *   `run_id` (string)
    *   `merchant_id` (string)
    *   `currency` (string)
    *   `event_date` (date)
    *   `transaction_count` (integer)
    *   `total_amount` (numeric)
    *   `avg_amount` (numeric)
    *   `unique_customers` (integer, distinct count of tokenized `customer_id`)
*   Aggregation formulas:
    *   `transaction_count`: count of valid transactions
    *   `total_amount`: sum of `amount`
    *   `avg_amount`: `total_amount` / `transaction_count`
    *   `unique_customers`: distinct count of tokenized `customer_id`

### Gold (`run_metrics`)

*   Columns:
    *   `run_id` (string)
    *   `input_records` (integer)
    *   `valid_records` (integer)
    *   `rejected_records` (integer)
    *   `reconciliation_passed` (boolean)

## 6. Reconciliation & Idempotency Invariants

*   Exact record-count reconciliation equation: `input_records == valid_records + rejected_records`.
*   Idempotency mechanism: `run_id`-scoped Delta `replaceWhere` semantics ensure that re-running the same `run_id` is strictly idempotent and never mutates historical rows belonging to a prior `run_id`.