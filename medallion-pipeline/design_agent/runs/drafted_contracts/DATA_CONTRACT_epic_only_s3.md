# DATA_CONTRACT.md
## Synthetic Merchant Transaction Medallion Pipeline Data Contract

### Overview

This document outlines the data contract for the `medallion-pipeline`, a batch Databricks pipeline that processes merchant transaction data from Unity Catalog Volume. The pipeline ingests JSONL files, validates and deduplicates records, and generates Silver and Gold tables.

### Input Data Rules

* **File Pattern**: Input files must match the pattern `partition-<N>.jsonl`, where `<N>` is a non-negative integer. Files not matching this pattern are ignored.
* **File Format**: Input files are JSONL (JSON Lines) format, where each line is a valid JSON object.
* **Record Fields**: Valid records must contain the following fields:
	+ `transaction_id`
	+ `merchant_id`
	+ `customer_id`
	+ `amount` (numeric)
	+ `currency` (string)
	+ `event_time` (ISO-8601 UTC timestamp)
* **Currency Validation**: The `currency` field must be one of the approved currencies: `USD`, `EUR`, `GBP`, `JPY`.

### Validation and Deduplication

* **Validation Precedence**: Records are validated in the following order:
	1. JSON parsing (malformed JSON)
	2. Schema validation (field presence and type checking)
	3. Business rule validation (currency, customer ID)
* **Quarantine Reason-Codes**: Records that fail validation are quarantined with one of the following reason-codes:
	+ `MALFORMED_JSON`
	+ `SCHEMA_VIOLATION`
	+ `INVALID_CURRENCY`
	+ `NULL_CUSTOMER_ID`
	+ `DUPLICATE_TRANSACTION`
* **Deduplication**: Records are deduplicated based on the `transaction_id` field. Duplicate records are quarantined with the reason-code `DUPLICATE_TRANSACTION`.

### Output Schemas

#### Silver Tables

* **valid_transactions**: Contains validated and deduplicated records with the following schema:
	+ `transaction_id`
	+ `merchant_id`
	+ `customer_id`
	+ `amount`
	+ `currency`
	+ `event_time`
* **rejected_transactions**: Contains quarantined records with the following schema:
	+ `transaction_id`
	+ `merchant_id`
	+ `customer_id`
	+ `amount`
	+ `currency`
	+ `event_time`
	+ `quarantine_reason`

#### Gold Tables

* **daily_merchant_summary**: Contains aggregated merchant data with the following schema:
	+ `run_id`
	+ `merchant_id`
	+ `currency`
	+ `event_date`
	+ `transaction_count`
	+ `total_amount`
	+ `avg_amount`
	+ `unique_customers`
* **run_metrics**: Contains pipeline run metrics with the following schema:
	+ `run_id`
	+ `input_records`
	+ `valid_records`
	+ `rejected_records`
	+ `reconciliation_passed` (boolean)

### Reconciliation and Idempotency

* **Reconciliation**: The pipeline performs reconciliation checks to ensure data consistency. The `reconciliation_passed` column in the `run_metrics` table indicates whether the reconciliation check passed.
* **Idempotency**: The pipeline is designed to be idempotent, meaning that running the pipeline multiple times with the same input data will produce the same output.

### Testing and Validation

Downstream engineering and automated QA agents can use this data contract to write deterministic unit and contract tests. Tests should cover the following scenarios:

* Input file pattern matching and ignoring non-matching files
* JSON parsing and schema validation
* Business rule validation (currency, customer ID)
* Deduplication and quarantine reason-codes
* Output schema validation for Silver and Gold tables
* Reconciliation and idempotency checks

By following this data contract, downstream consumers can ensure that their tests are aligned with the pipeline's expected behavior and output.