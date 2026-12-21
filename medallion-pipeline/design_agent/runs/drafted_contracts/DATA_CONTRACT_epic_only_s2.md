# DATA_CONTRACT.md
## Synthetic Merchant Transaction Medallion Pipeline Data Contract

### Overview
This document outlines the data contract for the `medallion-pipeline`, a batch Databricks pipeline that processes merchant transaction data from Unity Catalog Volume.

### Input Data

#### File Pattern
The pipeline ingests JSONL files from a Unity Catalog Volume with the following pattern:
- `partition-<N>.jsonl` where `<N>` is a non-negative integer.

Files not matching this pattern are ignored.

#### Record Schema
Each JSONL record must contain the following fields:
- `transaction_id`: unique identifier for the transaction (string)
- `merchant_id`: identifier for the merchant (string)
- `customer_id`: identifier for the customer (string, non-null)
- `amount`: transaction amount (numeric)
- `currency`: transaction currency (string, one of `USD`, `EUR`, `GBP`, `JPY`)
- `event_time`: timestamp of the transaction in ISO-8601 UTC format (string)

### Validation Rules

1. **JSON Validation**: Records must be valid JSON. Failure results in `MALFORMED_JSON` quarantine reason.
2. **Schema Validation**: Records must contain all required fields with correct data types. Failure results in `SCHEMA_VIOLATION` quarantine reason.
3. **Currency Validation**: `currency` field must be one of the approved currencies (`USD`, `EUR`, `GBP`, `JPY`). Failure results in `INVALID_CURRENCY` quarantine reason.
4. **Customer ID Validation**: `customer_id` field must be non-null. Failure results in `NULL_CUSTOMER_ID` quarantine reason.

### Deduplication
Records are deduplicated based on `transaction_id`. Duplicate records are quarantined with `DUPLICATE_TRANSACTION` reason.

### Validation Precedence
Validation checks are applied in the following order:
1. JSON Validation
2. Schema Validation
3. Currency Validation
4. Customer ID Validation
5. Deduplication

### Output Schemas

#### Silver: `valid_transactions`
- `transaction_id`
- `merchant_id`
- `customer_id`
- `amount`
- `currency`
- `event_time`

#### Quarantine: `rejected_transactions`
- `transaction_id`
- `merchant_id`
- `customer_id`
- `amount`
- `currency`
- `event_time`
- `quarantine_reason` (one of `MALFORMED_JSON`, `SCHEMA_VIOLATION`, `INVALID_CURRENCY`, `NULL_CUSTOMER_ID`, `DUPLICATE_TRANSACTION`)

#### Gold: `daily_merchant_summary`
- `run_id`
- `merchant_id`
- `currency`
- `event_date` (date extracted from `event_time`)
- `transaction_count`
- `total_amount`
- `avg_amount`
- `unique_customers`

#### Gold: `run_metrics`
- `run_id`
- `input_records`
- `valid_records`
- `rejected_records`
- `reconciliation_passed` (boolean indicating whether input records match the sum of valid and rejected records)

### Reconciliation
The pipeline performs a reconciliation check to ensure that the sum of `valid_records` and `rejected_records` equals `input_records`. The result is stored in `reconciliation_passed` in the `run_metrics` table.

### Idempotency
The pipeline is designed to be idempotent. For a given `run_id`, the output should be deterministic and consistent across multiple runs, assuming the input data remains the same.

### Contract Tests
Downstream engineering and automated QA agents can write deterministic unit/contract tests based on this specification to validate the pipeline's output. Tests should cover various scenarios, including:
- Valid records with different currencies and merchant/customer IDs
- Invalid records with different quarantine reasons
- Deduplication logic
- Reconciliation check
- Idempotency across multiple runs with the same input data

By following this data contract, the `medallion-pipeline` ensures data quality, consistency, and reliability for downstream applications.