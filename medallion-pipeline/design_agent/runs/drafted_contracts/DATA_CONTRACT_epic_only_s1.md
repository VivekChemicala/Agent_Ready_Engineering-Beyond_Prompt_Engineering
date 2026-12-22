# DATA_CONTRACT.md
## Synthetic Merchant Transaction Medallion Pipeline Data Contract

### Overview

This document outlines the data contract for the `medallion-pipeline`, a batch Databricks pipeline that processes merchant transaction data from Unity Catalog Volume. The pipeline ingests JSONL files, validates and deduplicates records, and generates Silver and Gold tables.

### Input Data Rules

* **File Pattern**: Input files must match the pattern `partition-<N>.jsonl`, where `<N>` is a non-negative integer. Files not matching this pattern will be ignored.
* **File Format**: Input files are expected to be in JSONL format, with one JSON object per line.
* **Record Fields**: Valid records must contain the following fields:
	+ `transaction_id`
	+ `merchant_id`
	+ `customer_id`
	+ `amount`
	+ `currency`
	+ `event_time` (ISO-8601 UTC)
* **Field Types**:
	+ `transaction_id`: string
	+ `merchant_id`: string
	+ `customer_id`: string
	+ `amount`: decimal(20, 2)
	+ `currency`: string (one of `USD`, `EUR`, `GBP`, `JPY`)
	+ `event_time`: timestamp (ISO-8601 UTC)

### Validation and Deduplication

* **Validation Precedence**: Records will be validated in the following order:
	1. JSON parsing and schema validation
	2. Currency validation (`currency` field)
	3. `customer_id` validation (not null)
* **Quarantine Reasons**: Records that fail validation will be quarantined with one of the following reason codes:
	+ `MALFORMED_JSON`
	+ `SCHEMA_VIOLATION`
	+ `INVALID_CURRENCY`
	+ `NULL_CUSTOMER_ID`
	+ `DUPLICATE_TRANSACTION`
* **Deduplication**: Records will be deduplicated based on the `transaction_id` field. Duplicate records will be quarantined with the reason code `DUPLICATE_TRANSACTION`.

### Output Schemas

#### Silver Tables

* **valid_transactions**:
	+ `transaction_id`
	+ `merchant_id`
	+ `customer_id`
	+ `amount`
	+ `currency`
	+ `event_time`
* **rejected_transactions**:
	+ `transaction_id`
	+ `merchant_id`
	+ `customer_id`
	+ `amount`
	+ `currency`
	+ `event_time`
	+ `quarantine_reason`

#### Gold Tables

* **daily_merchant_summary**:
	+ `run_id`
	+ `merchant_id`
	+ `currency`
	+ `event_date`
	+ `transaction_count`
	+ `total_amount`
	+ `avg_amount`
	+ `unique_customers`
* **run_metrics**:
	+ `run_id`
	+ `input_records`
	+ `valid_records`
	+ `rejected_records`
	+ `reconciliation_passed`

### Reconciliation and Idempotency

* **Reconciliation**: The pipeline will perform a reconciliation check to ensure that the number of input records matches the sum of valid and rejected records. The result of this check will be stored in the `reconciliation_passed` column of the `run_metrics` table.
* **Idempotency**: The pipeline is designed to be idempotent, meaning that running the pipeline multiple times with the same input data will produce the same output.

### Contract Tests

Downstream engineering and automated QA agents can use this data contract to write deterministic unit and contract tests. Tests should cover the following scenarios:

* Input file pattern matching and ignoring non-matching files
* JSONL parsing and schema validation
* Currency validation and quarantine reason codes
* Deduplication and quarantine reason codes
* Output schema validation for Silver and Gold tables
* Reconciliation check and idempotency

By following this data contract, downstream consumers can ensure that their code and tests are aligned with the expectations of the `medallion-pipeline`.