**DATA_CONTRACT.md**
======================

**Synthetic Merchant Transaction Medallion Pipeline Data Contract**
----------------------------------------------------------------

**Overview**
------------

This document defines the data contract for the Synthetic Merchant Transaction Medallion Pipeline (`medallion-pipeline`). The pipeline ingests merchant transaction JSONL partition files from a Unity Catalog Volume, validates and deduplicates records, and computes Gold merchant summaries and per-run operational metrics.

**Input File Rules**
--------------------

* Input files must follow the pattern `partition-<N>.jsonl`, where `<N>` is a numeric partition identifier.
* Non-matching files are ignored.
* Input files are processed in numeric partition order (e.g., `partition-2` before `partition-10`).

**Schema/Type Constraints**
---------------------------

* Valid record fields:
	+ `transaction_id`: string
	+ `merchant_id`: string
	+ `customer_id`: string (synthetic PII)
	+ `amount`: numeric
	+ `currency`: string (ISO 4217 currency code)
	+ `event_time`: timestamp (ISO-8601 UTC)
* Approved currencies: `USD`, `EUR`, `GBP`, `JPY`

**Validation Precedence**
-------------------------

* Records are validated in the following order:
	1. Malformed JSON detection (`MALFORMED_JSON`)
	2. Schema validation (`SCHEMA_VIOLATION`)
	3. Currency validation (`INVALID_CURRENCY`)
	4. Customer ID validation (`NULL_CUSTOMER_ID`)
	5. Transaction deduplication (`DUPLICATE_TRANSACTION`)

**Deduplication**
-----------------

* Transaction deduplication is performed within a `run_id` scope.
* Deduplication is order-dependent within a `run_id`.

**Output Schemas**
------------------

### Silver (`valid_transactions`)

* `transaction_id`: string
* `merchant_id`: string
* `customer_id`: string (synthetic PII)
* `amount`: numeric
* `currency`: string (ISO 4217 currency code)
* `event_time`: timestamp (ISO-8601 UTC)

### Quarantine (`rejected_transactions`)

* `transaction_id`: string
* `merchant_id`: string
* `customer_id`: string (synthetic PII)
* `amount`: numeric
* `currency`: string (ISO 4217 currency code)
* `event_time`: timestamp (ISO-8601 UTC)
* `reason_code`: string (one of `MALFORMED_JSON`, `SCHEMA_VIOLATION`, `INVALID_CURRENCY`, `NULL_CUSTOMER_ID`, `DUPLICATE_TRANSACTION`)

### Gold (`daily_merchant_summary`)

* `run_id`: string
* `merchant_id`: string
* `currency`: string (ISO 4217 currency code)
* `event_date`: date
* `transaction_count`: integer
* `total_amount`: numeric
* `avg_amount`: numeric
* `unique_customers`: integer (deterministic salted hashing of `customer_id`)

### Gold (`run_metrics`)

* `run_id`: string
* `input_records`: integer
* `valid_records`: integer
* `rejected_records`: integer
* `reconciliation_passed`: boolean

**Reconciliation**
------------------

* Exact record reconciliation: `input_records` == `valid_records` + `rejected_records`

**Idempotency**
----------------

* Every pipeline execution is scoped by a unique `run_id`.
* Table writes use `run_id`-scoped Delta `replaceWhere` semantics, ensuring idempotency and non-mutation of historical rows belonging to a prior `run_id`.

**PII Handling**
----------------

* `customer_id` is classified as synthetic PII across the medallion pipeline.
* Deterministic salted hashing (e.g., HMAC-SHA256 with a secret-scoped salt) is approved for downstream analytics requiring accurate distinct counts.

**Customer Erasure**
---------------------

* Customer erasure workflows must explicitly define how historical Gold aggregates and run metrics reconciliation remain auditable without silently corrupting historical counts.

**SLA and Cost Constraints**
-----------------------------

* End-to-end medallion job duration SLO: <= 300s per `run_id` batch
* Target total compute cost: <= $2.00/run

By following this data contract, downstream engineering and automated QA agents can write deterministic unit/contract tests to ensure the correctness and reliability of the Synthetic Merchant Transaction Medallion Pipeline.