# Experiment 5: Agentic QA Results (LangGraph + Databricks)

> **Synthetic data only.** All test fixtures and identifiers are synthetic.
> **Model called:** `databricks-llama-4-maverick` (temperature 0).

## Arm Comparison

| Metric | Basic Arm | Agent-Ready Arm (Contract + QA Skill) |
|---|---|---|
| Trials | 1 | 1 |
| Avg test cases generated | 6.0 | 6.0 |
| False positives on clean code | 0 | 1 |
| Avg seeded bugs caught (of 6) | 0.0 | 5.0 |
| Avg triage layer accuracy | 0.0 | 4.0 |

## Per-Bug Detection

| Bug | Layer | Defect | Basic | Agent-Ready |
|---|---|---|---|---|
| BUG-1 | `ingestion` | lexicographic_partition_order | 0/1 | 1/1 |
| BUG-2 | `transformation` | case_insensitive_currency | 0/1 | 0/1 |
| BUG-3 | `transformation` | reject_reserves_txn_id | 0/1 | 1/1 |
| BUG-4 | `transformation` | wrong_rule_precedence | 0/1 | 1/1 |
| BUG-5 | `consumption` | missing_unique_customer_dedup | 0/1 | 1/1 |
| BUG-6 | `transformation` | boolean_amount_accepted | 0/1 | 1/1 |
