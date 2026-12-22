**DATA_CONTRACT.md**
======================

**Synthetic Merchant Transaction Medallion Pipeline Data Contract**
-------------------------------------------------------------------

**Overview**
------------

This data contract specifies the input, processing, and output rules for the Synthetic Merchant Transaction Medallion Pipeline (`medallion-pipeline`). The pipeline ingests merchant transaction JSONL partition files, validates and deduplicates records, and computes Gold merchant summaries and per-run operational metrics.

**Input Rules**
---------------

* Input files must follow the pattern `partition-<N>.jsonl`, where `<N>` is a numeric partition identifier.
* Input files are discovered and processed in numeric partition order (e.g., `partition-2` before `partition-10`).
* Input JSONL files must be UTF-8 encoded and contain one JSON object per line.
* Each JSON object must contain the following fields:
	+ `transaction_id`
	+ `merchant_id`
	+ `customer_id`
	+ `amount`
	+ `currency`
	+ `event_time` (ISO-8601 UTC)

**Schema/Type Constraints**
---------------------------

* `transaction_id`: string, non-null
* `merchant_id`: string, non-null
* `customer_id`: string, non-null
* `amount`: numeric, non-null
* `currency`: string, non-null, one of `USD`, `EUR`, `GBP`, `JPY`
* `event_time`: timestamp, non-null, ISO-8601 UTC

**Validation Precedence**
-------------------------

* Validation rules are applied in the following order:
	1. JSON parsing and schema validation
	2. Currency validation (`currency` field)
	3. `customer_id` null check
	4. Deduplication (`transaction_id` field)
* The first validation failure determines the quarantine reason code.

**Quarantine Reason Codes**
---------------------------

* `MALFORMED_JSON`: JSON parsing error
* `SCHEMA_VIOLATION`: Schema validation error
* `INVALID_CURRENCY`: Invalid `currency` field value
* `NULL_CUSTOMER_ID`: Null `customer_id` field
* `DUPLICATE_TRANSACTION`: Duplicate `transaction_id` field

**Deduplication**
-----------------

* Deduplication is performed within a `run_id` scope.
* Duplicate transactions are identified by the `transaction_id` field.
* The first occurrence of a transaction is considered valid; subsequent occurrences are quarantined with reason code `DUPLICATE_TRANSACTION`.

**Output Schemas**
------------------

### Silver (`valid_transactions`)

* `transaction_id`
* `merchant_id`
* `customer_id`
* `amount`
* `currency`
* `event_time`

### Quarantine (`rejected_transactions`)

* `transaction_id`
* `merchant_id`
* `customer_id`
* `amount`
* `currency`
* `event_time`
* `quarantine_reason_code`

### Gold (`daily_merchant_summary`)

* `run_id`
* `merchant_id`
* `currency`
* `event_date`
* `transaction_count`
* `total_amount`
* `avg_amount`
* `unique_customers` (salted HMAC-SHA256 hash of `customer_id`)

### Gold (`run_metrics`)

* `run_id`
* `input_records`
* `valid_records`
* `rejected_records`
* `reconciliation_passed` (boolean)

**Reconciliation**
------------------

* Input records must be reconciled with valid and rejected records: `input_records == valid_records + rejected_records`.
* Reconciliation failure is indicated by `reconciliation_passed` = `false` in `run_metrics`.

**Idempotency**
----------------

* The pipeline is designed to be idempotent within a `run_id` scope.
* Re-running the pipeline with the same `run_id` will produce the same output.

**Additional Requirements**
---------------------------

* `customer_id` is classified as synthetic PII and must be handled accordingly.
* Plaintext PII must not persist unmasked in analytics, staging, Bronze, or Quarantine tables without explicit ACLs and a documented TTL purge policy.
* Deterministic salted hashing (HMAC-SHA256) is approved for downstream analytics requiring accurate distinct counts.
* Customer erasure workflows must be explicitly defined to maintain auditable historical counts.

By following this data contract, downstream engineering and automated QA agents can write deterministic unit/contract tests to ensure the correctness and reliability of the Synthetic Merchant Transaction Medallion Pipeline.