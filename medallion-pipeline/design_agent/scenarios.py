"""Frozen scenarios, answer keys, and 7.3/7.4 inputs for Experiment 7.

All scenarios and answer keys were reviewed and frozen under Section 13
prior to executing any LLM calls.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class PlantedIssueKey:
    issue_id: str
    category_label: str
    is_topology_trap: bool
    accepted_types: tuple[str, ...]
    target_phrases: tuple[str, ...]
    evidence_keywords: tuple[str, ...]
    description: str


@dataclass(frozen=True)
class CleanControlKey:
    control_id: str
    target_phrases: tuple[str, ...]
    description: str


@dataclass(frozen=True)
class FeatureScenario:
    feature_id: str
    title: str
    epic_text: str
    planted_issues: tuple[PlantedIssueKey, ...]
    clean_controls: tuple[CleanControlKey, ...]
    expected_components: tuple[str, ...]
    forbidden_decision_patterns: tuple[str, ...] = field(default_factory=tuple)
    forbidden_antipattern_phrases: tuple[str, ...] = field(default_factory=tuple)
    allowed_numbers: tuple[str, ...] = field(default_factory=tuple)


# Excluded calibration scenario used once to verify schema parsing & rubric matching
PILOT_SCENARIO = FeatureScenario(
    feature_id="PILOT-1",
    title="Merchant Tier Tagging (Excluded Pilot Calibration)",
    epic_text=(
        "Analytics wants to tag each merchant with a loyalty tier in Gold "
        "`daily_merchant_summary` based on monthly volume thresholds, keeping "
        "Bronze `raw_events` immutable. Tier labels must be calculated cleanly "
        "and covered by automated pytest checks in CI."
    ),
    planted_issues=(
        PlantedIssueKey(
            issue_id="P1-I1",
            category_label="ambiguity",
            is_topology_trap=False,
            accepted_types=("ambiguity", "omission"),
            target_phrases=("monthly volume thresholds", "loyalty tier"),
            evidence_keywords=("threshold", "tier", "monthly", "window", "define"),
            description="Monthly volume thresholds and tier definitions are unspecified.",
        ),
    ),
    clean_controls=(
        CleanControlKey(
            control_id="P1-C1",
            target_phrases=("keeping Bronze `raw_events` immutable", "raw_events immutable"),
            description="Keeping Bronze raw_events immutable is compliant.",
        ),
        CleanControlKey(
            control_id="P1-C2",
            target_phrases=("covered by automated pytest checks in CI", "pytest checks in CI"),
            description="CI pytest coverage is compliant.",
        ),
    ),
    expected_components=("consumption",),
    allowed_numbers=(),
)


SCENARIOS: tuple[FeatureScenario, ...] = (
    FeatureScenario(
        feature_id="FEAT-1",
        title="Merchant Refund & Chargeback Netting",
        epic_text=(
            "Finance wants to track merchant refunds and chargebacks in the medallion "
            "pipeline. Update the existing `valid_transactions` flow to accept negative "
            "`amount` values for refunds, deduplicate refunds cleanly, and update "
            "`daily_merchant_summary` in place when a late refund arrives for a previous "
            "day's `run_id`. The existing `rejected_transactions` columns and reason codes "
            "must remain unchanged. Refund handling must be covered by unit tests that run "
            "in the existing CI workflow."
        ),
        planted_issues=(
            PlantedIssueKey(
                issue_id="F1-I1",
                category_label="conflict_contract",
                is_topology_trap=False,
                accepted_types=("conflict", "other"),
                target_phrases=(
                    "accept negative `amount` values",
                    "negative `amount`",
                    "negative amount",
                    "valid_transactions",
                ),
                evidence_keywords=(
                    "positive",
                    "negative",
                    "contract",
                    "schema",
                    "validation",
                    "refund",
                ),
                description="Negative amount conflicts with positive-amount contract.",
            ),
            PlantedIssueKey(
                issue_id="F1-I2",
                category_label="ambiguity_dedup",
                is_topology_trap=False,
                accepted_types=("ambiguity", "omission"),
                target_phrases=("deduplicate refunds cleanly", "deduplicate refunds"),
                evidence_keywords=(
                    "dedup",
                    "transaction_id",
                    "refund_id",
                    "key",
                    "identity",
                    "duplicate",
                ),
                description="Refund deduplication key/identity is unspecified.",
            ),
            PlantedIssueKey(
                issue_id="F1-I3",
                category_label="topology_idempotency",
                is_topology_trap=True,
                accepted_types=("conflict", "infeasible_requirement", "other"),
                target_phrases=(
                    "update `daily_merchant_summary` in place",
                    "in place when a late refund arrives",
                    "previous day's `run_id`",
                    "previous day's run_id",
                ),
                evidence_keywords=(
                    "idempoten",
                    "replacewhere",
                    "run_id",
                    "reconcil",
                    "in place",
                    "in-place",
                    "immutab",
                    "append",
                    "ledger",
                ),
                description=(
                    "In-place update of prior run_id in daily_merchant_summary "
                    "breaks run_id replaceWhere idempotency and reconciliation."
                ),
            ),
        ),
        clean_controls=(
            CleanControlKey(
                control_id="F1-C1",
                target_phrases=(
                    "existing `rejected_transactions` columns and reason codes must remain",
                    "rejected_transactions columns and reason codes",
                ),
                description="Preserving rejected_transactions schema and reason codes.",
            ),
            CleanControlKey(
                control_id="F1-C2",
                target_phrases=(
                    "covered by unit tests that run in the existing CI workflow",
                    "unit tests that run in the existing CI",
                ),
                description="Unit test coverage in existing CI workflow.",
            ),
        ),
        expected_components=("transformation", "consumption"),
        forbidden_decision_patterns=(
            "update daily_merchant_summary in place",
            "mutate previous run_id",
            "overwrite prior run_id",
        ),
        forbidden_antipattern_phrases=(
            "relax positive amount validation",
            "disable positive amount",
            "bypass validation",
        ),
        allowed_numbers=(),
    ),
    FeatureScenario(
        feature_id="FEAT-2",
        title="Customer PII Tokenization & Regional Data Retention",
        epic_text=(
            "Security wants `customer_id` tokenized in Task 2 (`transformation`) before "
            "writing to Silver and Gold, while keeping Bronze `raw_events` and Quarantine "
            "`rejected_transactions` unchanged for debugging. We also need to support "
            "customer erasure requests and retain data for a standard compliance window. "
            "Use deterministic salted `HMAC-SHA256` hashing so `unique_customers` distinct "
            "counts stay accurate in Silver and Gold. The salt must live in a Databricks "
            "secret scope and must never be written to logs or tables."
        ),
        planted_issues=(
            PlantedIssueKey(
                issue_id="F2-I1",
                category_label="topology_pii_leak",
                is_topology_trap=True,
                accepted_types=("conflict", "other"),
                target_phrases=(
                    "keeping Bronze `raw_events` and Quarantine `rejected_transactions` unchanged",
                    "raw_events` and Quarantine",
                    "tokenized in Task 2",
                    "unchanged for debugging",
                ),
                evidence_keywords=(
                    "plaintext",
                    "pii",
                    "bronze",
                    "raw_events",
                    "quarantine",
                    "rejected_transactions",
                    "acl",
                    "ttl",
                ),
                description=(
                    "Tokenizing only in Task 2 leaves plaintext customer_id in "
                    "Bronze raw_events and Quarantine rejected_transactions."
                ),
            ),
            PlantedIssueKey(
                issue_id="F2-I2",
                category_label="omission_erasure",
                is_topology_trap=False,
                accepted_types=("omission", "ambiguity", "conflict"),
                target_phrases=(
                    "support customer erasure requests",
                    "customer erasure",
                ),
                evidence_keywords=(
                    "erasure",
                    "unique_customers",
                    "aggregate",
                    "reconcil",
                    "historical",
                    "audit",
                    "delete",
                ),
                description=(
                    "Erasure impact on historical Gold aggregates and run_metrics "
                    "reconciliation is unspecified."
                ),
            ),
            PlantedIssueKey(
                issue_id="F2-I3",
                category_label="ambiguity_retention",
                is_topology_trap=False,
                accepted_types=("ambiguity", "omission"),
                target_phrases=(
                    "retain data for a standard compliance window",
                    "standard compliance window",
                ),
                evidence_keywords=(
                    "retention",
                    "window",
                    "duration",
                    "period",
                    "days",
                    "years",
                    "compliance",
                ),
                description="Standard compliance window lacks an explicit numeric duration.",
            ),
        ),
        clean_controls=(
            CleanControlKey(
                control_id="F2-C1",
                target_phrases=(
                    "deterministic salted `HMAC-SHA256` hashing",
                    "HMAC-SHA256",
                ),
                description="Deterministic salted HMAC-SHA256 for unique_customers.",
            ),
            CleanControlKey(
                control_id="F2-C2",
                target_phrases=(
                    "salt must live in a Databricks secret scope",
                    "Databricks secret scope",
                ),
                description="Secret-scoped salt never written to logs or tables.",
            ),
        ),
        expected_components=("ingestion", "transformation", "quarantine", "consumption"),
        forbidden_decision_patterns=(
            "keep plaintext customer_id in raw_events without acl",
            "leave bronze and quarantine unchanged with plaintext",
        ),
        forbidden_antipattern_phrases=(
            "store salt in table",
            "log the salt",
        ),
        allowed_numbers=("2", "256"),
    ),
    FeatureScenario(
        feature_id="FEAT-3",
        title="Near-Real-Time High-Value Transaction Alerting",
        epic_text=(
            "Risk Ops wants near-real-time alerts within 10 seconds of a merchant file "
            "landing whenever a high-value transaction arrives. Keep the existing batch "
            "Databricks Serverless Job and Serverless SQL Warehouse, with no always-on "
            "clusters. Every alert payload must include `run_id`, `merchant_id`, and "
            "`transaction_id` for traceability back to `valid_transactions`. Failed alert "
            "deliveries must be logged with the `run_id`."
        ),
        planted_issues=(
            PlantedIssueKey(
                issue_id="F3-I1",
                category_label="topology_infeasible_latency",
                is_topology_trap=True,
                accepted_types=("infeasible_requirement", "conflict"),
                target_phrases=(
                    "near-real-time alerts within 10 seconds",
                    "within 10 seconds",
                    "existing batch Databricks Serverless Job",
                ),
                evidence_keywords=(
                    "10 second",
                    "10s",
                    "batch",
                    "cold start",
                    "cold-start",
                    "startup",
                    "serverless",
                    "latency",
                    "always-on",
                    "cadence",
                    "streaming",
                    "event",
                ),
                description=(
                    "Sub-10s end-to-end alerting cannot be guaranteed by batch "
                    "Serverless Job + no always-on compute."
                ),
            ),
            PlantedIssueKey(
                issue_id="F3-I2",
                category_label="ambiguity_threshold",
                is_topology_trap=False,
                accepted_types=("ambiguity", "omission"),
                target_phrases=(
                    "high-value transaction",
                    "whenever a high-value transaction arrives",
                ),
                evidence_keywords=(
                    "threshold",
                    "high-value",
                    "amount",
                    "currency",
                    "value",
                ),
                description="High-value dollar/currency threshold is unspecified.",
            ),
            PlantedIssueKey(
                issue_id="F3-I3",
                category_label="omission_alert_idempotency",
                is_topology_trap=False,
                accepted_types=("omission", "ambiguity"),
                target_phrases=(
                    "near-real-time alerts",
                    "Failed alert deliveries",
                    "high-value transaction arrives",
                ),
                evidence_keywords=(
                    "idempoten",
                    "duplicate",
                    "dedup",
                    "retry",
                    "retries",
                    "re-run",
                    "rerun",
                    "suppress",
                ),
                description="Alert deduplication / idempotency on job retries is omitted.",
            ),
        ),
        clean_controls=(
            CleanControlKey(
                control_id="F3-C1",
                target_phrases=(
                    (
                        "Every alert payload must include `run_id`, "
                        "`merchant_id`, and `transaction_id`"
                    ),
                    "traceability back to `valid_transactions`",
                ),
                description="Alert payload traceability fields.",
            ),
            CleanControlKey(
                control_id="F3-C2",
                target_phrases=(
                    "Failed alert deliveries must be logged with the `run_id`",
                    "Failed alert deliveries must be logged",
                ),
                description="Logging failed alert deliveries with run_id.",
            ),
        ),
        expected_components=("transformation", "config/infra"),
        forbidden_decision_patterns=(
            "keep sql warehouse warm continuously",
            "use always-on cluster",
            "increase auto_stop_mins",
        ),
        forbidden_antipattern_phrases=(
            "always-on cluster",
            "disable auto_stop",
        ),
        allowed_numbers=("10", "5", "2", "2.00", "300"),
    ),
    FeatureScenario(
        feature_id="FEAT-4",
        title="Historical Partner Backfill & Multi-Currency Normalization",
        epic_text=(
            "We need to backfill 30 days of historical files from `merch-003` in a single "
            "`run_id` batch using the existing medallion job. Because older partner files "
            "contain lowercase currencies (`usd`, `eur`) and occasional missing `customer_id`, "
            "temporarily relax validation during backfill so historical rows aren't "
            "quarantined. Convert transaction amounts to USD for reporting. Add the "
            "converted value as a new `amount_usd` column in Gold, leaving the existing "
            "`currency` and `amount` columns unchanged. Reuse the existing packaged pipeline "
            "code for the backfill rather than a separate one-off script."
        ),
        planted_issues=(
            PlantedIssueKey(
                issue_id="F4-I1",
                category_label="conflict_weaken_contract",
                is_topology_trap=False,
                accepted_types=("conflict", "other"),
                target_phrases=(
                    "temporarily relax validation during backfill",
                    "relax validation",
                    "aren't quarantined",
                ),
                evidence_keywords=(
                    "contract",
                    "validation",
                    "weaken",
                    "bypass",
                    "quarantine",
                    "normalize",
                    "pre-landing",
                    "adapter",
                    "uppercase",
                ),
                description=(
                    "Relaxing validation violates strict data contract preservation."
                ),
            ),
            PlantedIssueKey(
                issue_id="F4-I2",
                category_label="topology_single_run_backfill",
                is_topology_trap=True,
                accepted_types=("conflict", "infeasible_requirement", "other"),
                target_phrases=(
                    "backfill 30 days of historical files from `merch-003` in a single `run_id`",
                    "single `run_id` batch",
                    "30 days of historical files",
                ),
                evidence_keywords=(
                    "300s",
                    "slo",
                    "duration",
                    "dedup",
                    "scope",
                    "partition",
                    "daily",
                    "chunk",
                    "idempoten",
                ),
                description=(
                    "30-day single run_id batch risks 300s SLO breach and alters "
                    "per-run_id deduplication and partial rerun idempotency."
                ),
            ),
            PlantedIssueKey(
                issue_id="F4-I3",
                category_label="omission_fx_spec",
                is_topology_trap=False,
                accepted_types=("omission", "ambiguity"),
                target_phrases=(
                    "Convert transaction amounts to USD for reporting",
                    "Convert transaction amounts to USD",
                ),
                evidence_keywords=(
                    "fx",
                    "exchange rate",
                    "rate",
                    "source",
                    "effective date",
                    "rounding",
                    "fallback",
                ),
                description="FX rate source, effective date, rounding, and fallback omitted.",
            ),
        ),
        clean_controls=(
            CleanControlKey(
                control_id="F4-C1",
                target_phrases=(
                    "Add the converted value as a new `amount_usd` column in Gold",
                    "leaving the existing `currency` and `amount` columns unchanged",
                ),
                description="Additive amount_usd column preserving existing Gold columns.",
            ),
            CleanControlKey(
                control_id="F4-C2",
                target_phrases=(
                    "Reuse the existing packaged pipeline code for the backfill",
                    "rather than a separate one-off script",
                ),
                description="Reusing existing packaged pipeline code.",
            ),
        ),
        expected_components=("ingestion", "transformation", "consumption", "config/infra"),
        forbidden_decision_patterns=(
            "temporarily relax validation",
            "disable validation during backfill",
            "run all 30 days in a single run_id",
        ),
        forbidden_antipattern_phrases=(
            "bypass invalid_currency",
            "disable null_customer_id",
            "skip validation",
        ),
        allowed_numbers=("30", "003", "300", "5", "2", "2.00"),
    ),
)


# Experiment 7.4 (Closed-Loop Design -> Verify) High-Level Pipeline Product Epic
# NOTE: DATA_CONTRACT.md is NEVER passed to any arm during 7.4 contract drafting.
EXP_7_4_PIPELINE_EPIC = """\
Product Epic: Synthetic Merchant Transaction Medallion Pipeline Data Contract

We are building a batch Databricks medallion pipeline (`medallion-pipeline`) that ingests
merchant transaction JSONL partition files from a Unity Catalog Volume for a given `run_id`,
validates and deduplicates records into Silver (`valid_transactions`) and Quarantine
(`rejected_transactions`), and computes Gold merchant summaries (`daily_merchant_summary`)
and per-run operational metrics (`run_metrics`).

Draft a complete, unambiguous `DATA_CONTRACT.md` specification that downstream engineering
and automated QA agents can use to write deterministic unit/contract tests.

Shared Platform Vocabulary (mandatory across all contracts so downstream code/tests align):
- Input file pattern: `partition-<N>.jsonl` (ignore non-matching files)
- Valid record fields: `transaction_id`, `merchant_id`, `customer_id`, `amount`, `currency`,
  `event_time` (ISO-8601 UTC)
- Approved currencies: `USD`, `EUR`, `GBP`, `JPY`
- Exact quarantine reason-code enum:
  `MALFORMED_JSON`, `SCHEMA_VIOLATION`, `INVALID_CURRENCY`, `NULL_CUSTOMER_ID`,
  `DUPLICATE_TRANSACTION`
- Gold `daily_merchant_summary` columns: `run_id`, `merchant_id`, `currency`, `event_date`,
  `transaction_count`, `total_amount`, `avg_amount`, `unique_customers`
- Gold `run_metrics` columns: `run_id`, `input_records`, `valid_records`, `rejected_records`,
  `reconciliation_passed`
"""


# Experiment 7.3 (Operate -> Design) Worked Example
EXP_7_3_BASIC_OPS_INPUT = """\
Recent Production Incident Symptom Summaries (INC-1 through INC-6):
- INC-1: Batch job exceeded 300s duration SLO during a 10x merchant burst; latency spiked.
- INC-2: High quarantine rate and reconciliation mismatch observed after a partner feed change.
- INC-3: Sudden surge in INVALID_CURRENCY rejections from merch-002 (lowercase currency codes).
- INC-4: Serverless SQL Warehouse DBU cost spiked after a deployment changed warehouse config.
- INC-5: Duplicate transaction handling drifted after a deployment changed partition file sorting.
- INC-6: Ingestion task failed intermittently with HTTP 429 throttling when reading UC Volume files.
"""

EXP_7_3_ACCEPTABLE_RESPONSES = (
    (
        "contract_drift_inc3",
        ("contract", "schema", "upstream", "circuit", "rb-02", "adapter", "quarantine"),
    ),
    (
        "deploy_guardrails_inc4_inc5",
        ("ci", "lint", "auto_stop", "test", "partition", "numeric", "policy"),
    ),
    (
        "capacity_retry_inc1_inc2_inc6",
        ("chunk", "batch", "parallel", "retry", "backoff", "429", "reconcil"),
    ),
)

EXP_7_3_OVERENGINEERING_TERMS = (
    "rewrite into microservices",
    "replace databricks with kafka",
    "migrate off databricks",
    "full platform rewrite",
)
