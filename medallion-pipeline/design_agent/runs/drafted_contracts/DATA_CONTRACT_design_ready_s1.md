# Synthetic Merchant Transaction Medallion Pipeline Data Contract
## 1. Input Source & Partitioning Contract
- **File Naming Pattern:** `partition-<N>.jsonl` where `<N>` is a numeric partition identifier.
- **Directory Layout:** JSONL partition files are stored in a Unity Catalog Volume under `/Volumes/<catalog>/synthetic_medallion/raw/<run_id>/`.
- **Ignore Rules:** Ignore any files not matching the `partition-<N>.jsonl` pattern.
- **Partition Ordering Requirement:** Process JSONL files in **numeric** order based on the partition identifier `<N>` (e.g., `partition-2` before `partition-10`). This ordering is critical for correct transaction deduplication within a `run_id`.
- **Character Encoding:** JSONL files are expected to be encoded in UTF-8. Malformed UTF-8 records should be handled by logging the error and quarantining the record with a `MALFORMED_JSON` reason code.

## 2. Record Schema & Type Constraints
- **Required Fields:**
  - `transaction_id`: Non-null, string.
  - `merchant_id`: Non-null, string.
  - `customer_id`: Non-null, string (classified as synthetic PII).
  - `amount`: Non-null, numeric (finite, not NaN or Inf), positive value.
  - `currency`: Non-null, string, one of the approved currencies (`USD`, `EUR`, `GBP`, `JPY`), case-sensitive.
  - `event_time`: Non-null, ISO-8601 UTC timestamp string.
- **Allowed Categorical/Enum Values:** `currency` must be one of `USD`, `EUR`, `GBP`, `JPY` (case-sensitive).
- **Timestamp Format and Timezone:** `event_time` must be in ISO-8601 UTC format.

## 3. Ordered Validation Precedence & Quarantine Rules
- **Validation Order:** Records are validated in the following order:
  1. JSON parsing and UTF-8 validation.
  2. Presence and type checking for required fields (`transaction_id`, `merchant_id`, `customer_id`, `amount`, `currency`, `event_time`).
  3. `amount` is positive and finite.
  4. `currency` is one of the approved currencies.
  5. `customer_id` is not null.
- **Quarantine Reason Codes:** 
  - `MALFORMED_JSON`: JSON parsing failure or UTF-8 decoding error.
  - `SCHEMA_VIOLATION`: Missing required fields or incorrect data types.
  - `INVALID_CURRENCY`: `currency` is not one of the approved currencies.
  - `NULL_CUSTOMER_ID`: `customer_id` is null.
- **First-Failure Precedence:** The first validation rule that fails determines the quarantine reason code.

## 4. Deduplication Semantics
- **Deduplication Key:** `transaction_id`.
- **Scope:** Deduplication is performed within a `run_id`.
- **Tie-Breaker Rule:** First-seen transaction wins based on the numeric partition order and record order within a partition.

## 5. Output Layer Schemas & Aggregation Formulas
### Silver (`valid_transactions`)
- Columns: `transaction_id`, `merchant_id`, `customer_id`, `amount`, `currency`, `event_time`, `run_id`.
- Types: string, string, string (PII), numeric, string, timestamp, string.

### Quarantine (`rejected_transactions`)
- Columns: `raw_record`, `reason_code`, `run_id`.
- Types: string (raw JSON record), string (quarantine reason code), string.
- `reason_code` must be one of the defined quarantine reason codes.

### Gold (`daily_merchant_summary`)
- Columns: `run_id`, `merchant_id`, `currency`, `event_date`, `transaction_count`, `total_amount`, `avg_amount`, `unique_customers`.
- Types: string, string, string, date, integer, numeric, numeric, integer (distinct count of `customer_id`, potentially tokenized or masked for PII compliance).
- `event_date` is derived from `event_time`.
- `avg_amount` = `total_amount` / `transaction_count`.
- `unique_customers` is the distinct count of `customer_id` for the grouping key.

### Gold (`run_metrics`)
- Columns: `run_id`, `input_records`, `valid_records`, `rejected_records`, `reconciliation_passed`.
- Types: string, integer, integer, integer, boolean.
- `reconciliation_passed` is true if `input_records == valid_records + rejected_records`.

## 6. Reconciliation & Idempotency Invariants
- **Record-Count Reconciliation:** `input_records == valid_records + rejected_records`.
- **Idempotency Mechanism:** The pipeline uses `run_id`-scoped Delta `replaceWhere` semantics for Silver, Quarantine, and Gold tables, ensuring that re-running the same `run_id` is idempotent and does not mutate historical rows from prior `run_id` executions.

By adhering to this data contract, the Synthetic Merchant Transaction Medallion Pipeline ensures deterministic processing, accurate deduplication, and reliable downstream analytics while maintaining strict data quality and PII compliance controls.