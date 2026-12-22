# Security and Synthetic PII Policy

## 1. PII Classification
- `customer_id` is classified as synthetic PII across the medallion pipeline.
- Secrets (such as hashing salts, API tokens, or encryption keys) must live in a Databricks secret scope and must never be hardcoded, logged, or persisted in Delta tables.

## 2. Cross-Layer PII Boundary
- Plaintext PII must **not** persist unmasked in analytics, staging, Bronze (`raw_events`), or Quarantine (`rejected_transactions`) tables without explicit access control lists (ACLs) and a short, documented time-to-live (TTL) purge policy.
- Tokenizing or masking PII only in a downstream transformation step leaves plaintext PII exposed in upstream raw or debug/quarantine tables.

## 3. Approved Tokenization Patterns
- Deterministic salted hashing (such as `HMAC-SHA256` with a secret-scoped salt) is approved when downstream analytics require accurate distinct counts (e.g., `unique_customers`) without exposing raw identifiers.

## 4. Erasure and Retention Governance
- Customer erasure (right-to-be-forgotten) workflows must explicitly define how historical Gold aggregates (`daily_merchant_summary.unique_customers`) and `run_metrics` reconciliation (`input_records == valid_records + rejected_records`) remain auditable without silently corrupting historical counts.
- Numeric data retention periods are business/compliance decisions and must be explicitly supplied or approved by Risk/Compliance rather than assumed by engineering.
