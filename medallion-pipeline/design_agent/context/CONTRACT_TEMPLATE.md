# Data Contract Template (Domain-Neutral)

Use this structure when authoring a formal data contract for any batch data pipeline:

## 1. Input Source & Partitioning Contract
- File naming pattern, directory layout, and ignore rules (what files are skipped).
- Partition ordering requirement (explicitly specify lexicographic vs. numeric ordering and why order matters).
- Character encoding and malformed-record handling.

## 2. Record Schema & Type Constraints
- Required fields, exact data types, nullability, and numeric/type edge cases (e.g., finite numbers, excluding booleans/NaN/Inf where numeric is required, positive/range bounds).
- Allowed categorical/enum values and case-sensitivity rules.
- Timestamp format and timezone expectations.

## 3. Ordered Validation Precedence & Quarantine Rules
- Exact evaluation order when a single record violates multiple rules (first-failure precedence).
- Mapping from each validation failure to its exact quarantine reason code and preserved raw payload.

## 4. Deduplication Semantics
- Deduplication key(s), scope (per batch/run vs. global), and tie-breaker rule (first-seen vs. latest-seen, tying back to partition order).

## 5. Output Layer Schemas & Aggregation Formulas
- Valid output table columns and types.
- Quarantine output table columns and types.
- Downstream aggregate table grouping keys, rounding/precision rules, and distinct-count definitions.

## 6. Reconciliation & Idempotency Invariants
- Exact record-count reconciliation equation across input, valid, and quarantine outputs.
- Idempotency mechanism on rerun of the same batch identifier (e.g., scoped partition/predicate overwrite) and retry isolation.
