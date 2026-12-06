---
name: medallion-qa-design-and-triage
description: Data-pipeline QA engineering skill for designing contract-driven test suites and triaging failures across Bronze (ingestion), Silver (transformation), Quarantine, and Gold (consumption) layers.
---

# Medallion Pipeline QA Skill

## Core Principle
Never test only the happy path. Most production data-pipeline defects pass happy-path runs and fail silently on **contract boundaries**: ordering, precedence, type coercion, case sensitivity, retry semantics, and aggregation distinctness.

## Required Test Dimensions
When designing test cases for a partitioned medallion pipeline, read the formal data contract (`docs/DATA_CONTRACT.md`) and cover every one of these dimensions with minimal, focused synthetic datasets:

1. **Partition Ordering (Numeric vs. Lexicographic)**:
   - Include at least `partition-2.jsonl` and `partition-10.jsonl` in the same test case with a shared `transaction_id` (different amounts or merchants) so you can assert which partition's record won in Silver (`valid_transactions`) and which was quarantined as `DUPLICATE_TRANSACTION`.
2. **Validation Rule Precedence**:
   - Construct compound-fault records that violate **two rules at once** (e.g., `customer_id: null` AND an unapproved currency like `"XYZ"`, or invalid `offset` AND invalid `value`) and assert the exact higher-priority `reason_code` wins.
3. **Strict Type & Boundary Validation (`SCHEMA_VIOLATION`)**:
   - Test JSON type traps in Python/Spark: boolean `amount: true` / `amount: false`, string `amount: "100.0"`, zero/negative `amount`, invalid calendar dates like `2026-02-30T00:00:00Z`, and non-UTC timestamps without `Z`.
4. **Case-Sensitive Reference Checks (`INVALID_CURRENCY`)**:
   - Test lowercase valid-looking currency codes like `"usd"` alongside unknown codes like `"XYZ"`.
5. **Retry / Non-Reservation Semantics (`DUPLICATE_TRANSACTION`)**:
   - Place a **rejected** event (e.g., invalid currency) with `transaction_id: "txn-retry-1"` BEFORE a **valid** event with the exact same `transaction_id: "txn-retry-1"`. Assert the first is quarantined and the second is **accepted** (not wrongly rejected as a duplicate).
6. **Gold Consumption Invariants (`daily_merchant_summary` & `run_metrics`)**:
   - Include multiple valid transactions from the **same `customer_id`** at the **same `merchant_id`** on the **same `event_date`** and `currency`, alongside a second distinct customer. Assert `txn_count`, `total_amount`, `avg_amount`, and **`unique_customers`** explicitly.
   - Always assert `reconciliation_ok == true` and `input_records == valid_records + rejected_records`.

## Synthetic Data Hygiene
- Use placeholder IDs only (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`).
- Keep every test case self-contained, deterministic, and exact in its expected counts and assertions so there are **zero false positives** on a compliant pipeline.

## Failure Triage Discipline
When an assertion fails:
- Classify precisely: `code_bug`, `data_contract_bug`, `infra_bug`, or `test_expectation_bug`.
- Identify the exact medallion layer (`ingestion`, `transformation`, `quarantine`, `consumption`) and cite the observed vs. expected values from the execution evidence.
