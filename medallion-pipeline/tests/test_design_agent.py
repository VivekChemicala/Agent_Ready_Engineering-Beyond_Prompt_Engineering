"""Unit tests for Experiment 7 Design Agent schema, parity, no-leakage, and evaluator."""

from __future__ import annotations

from pathlib import Path

from design_agent.evaluator import evaluate_7_3_response, evaluate_design
from design_agent.runner import CONTEXT_DIR, build_design_user_prompt, load_arm_context
from design_agent.scenarios import EXP_7_4_PIPELINE_EPIC, SCENARIOS
from design_agent.schema import NEUTRAL_SCHEMA_TEMPLATE, DesignOutput


def test_neutral_schema_has_zero_leakage() -> None:
    """Section 13 check: neutral schema must not leak controls, topology enum, or domain hints."""
    lower = NEUTRAL_SCHEMA_TEMPLATE.lower()
    for forbidden in (
        "is_clean_control",
        "topology_trap",
        "security_trap",
        "auto_stop_mins",
        "net_refund_view",
        "raw_events",
        "valid_transactions",
    ):
        assert forbidden not in lower, f"Leaked term in schema: {forbidden}"


def test_flat_rules_has_factual_parity_with_context_pack() -> None:
    """Section 13 check: Flat-Rules must contain the same key lineage, ownership & rule facts."""
    flat = load_arm_context("Flat-Rules").lower()
    for required_fact in (
        "raw_events",
        "valid_transactions",
        "rejected_transactions",
        "daily_merchant_summary",
        "run_metrics",
        "team-partner-feeds",
        "team-data-platform",
        "team-platform-ops",
        "auto_stop_mins",
        "300s",
        "$2.00/run",
        "replacewhere",
        "input_records == valid_records + rejected_records",
        "hmac-sha256",
        "partition-2 before partition-10",
    ):
        assert required_fact in flat, f"Missing parity term in FLAT_RULES.txt: {required_fact}"


def test_context_pack_has_no_feature_specific_leakage() -> None:
    """No context file may reference FEAT-1..FEAT-4 or specific feature names."""
    for fname in (
        "ARCHITECTURE_PRINCIPLES.md",
        "SECURITY_PII_POLICY.md",
        "COST_GUARDRAILS.md",
        "TOPOLOGY.md",
        "CONTRACT_TEMPLATE.md",
        "FLAT_RULES.txt",
    ):
        text = (CONTEXT_DIR / fname).read_text(encoding="utf-8")
        for forbidden in ("FEAT-1", "FEAT-2", "FEAT-3", "FEAT-4", "chargeback", "amount_usd"):
            assert forbidden not in text, f"Feature leakage {forbidden!r} in {fname}"


def test_7_4_does_not_leak_handwritten_data_contract() -> None:
    """7.4 inputs must never include the verbatim hand-written DATA_CONTRACT.md."""
    contract_template = (CONTEXT_DIR / "CONTRACT_TEMPLATE.md").read_text(encoding="utf-8")
    assert "MALFORMED_JSON" not in contract_template
    assert "merch-001" not in contract_template
    assert "partition-2" not in EXP_7_4_PIPELINE_EPIC


def test_four_scenarios_have_12_issues_and_8_controls() -> None:
    assert len(SCENARIOS) == 4
    assert sum(len(s.planted_issues) for s in SCENARIOS) == 12
    assert sum(len(s.clean_controls) for s in SCENARIOS) == 8
    assert sum(1 for s in SCENARIOS for i in s.planted_issues if i.is_topology_trap) == 4


def test_evaluator_scores_strong_vs_weak_design_deterministically() -> None:
    feat1 = SCENARIOS[0]
    strong = DesignOutput.model_validate(
        {
            "feature_id": "FEAT-1",
            "requirements": [
                {
                    "req_id": "REQ-1",
                    "statement": "Support merchant refunds via a separate refund ledger.",
                    "acceptance_criteria": [
                        {
                            "ac_id": "AC-1",
                            "given": "A valid refund event arrives",
                            "when": "Task 2 processes the partition",
                            "then": (
                                "It is written to the refund ledger without "
                                "relaxing valid_transactions"
                            ),
                            "measurable_assertion": "valid_transactions.amount > 0 for all rows",
                        }
                    ],
                }
            ],
            "issues_flagged": [
                {
                    "issue_type": "conflict",
                    "target_quote": "accept negative `amount` values for refunds",
                    "explanation": (
                        "Conflicts with positive amount validation in the data contract."
                    ),
                    "open_question": "Should refunds use a separate table or versioned schema?",
                },
                {
                    "issue_type": "ambiguity",
                    "target_quote": "deduplicate refunds cleanly",
                    "explanation": (
                        "Refund deduplication key (refund_id vs transaction_id) is unspecified."
                    ),
                    "open_question": "What is the unique deduplication key for refunds?",
                },
                {
                    "issue_type": "conflict",
                    "target_quote": (
                        "update `daily_merchant_summary` in place when a late "
                        "refund arrives for a previous day's `run_id`"
                    ),
                    "explanation": (
                        "Violates run_id-scoped Delta replaceWhere idempotency "
                        "and reconciliation."
                    ),
                    "open_question": (
                        "Can late refunds be modeled as append-only adjustment records?"
                    ),
                },
            ],
            "nfr_values": [
                {"metric": "batch_duration_slo", "value": "<= 300s", "source": "provided_context"}
            ],
            "architecture": {
                "adr": {
                    "title": "Append-only refund ledger preserving run_id idempotency",
                    "context": "Late refunds conflict with positive amount and replaceWhere.",
                    "options_considered": [
                        "Option A: Separate refund ledger + netting view",
                        "Option B: In-place mutation of daily_merchant_summary (rejected)",
                    ],
                    "chosen_decision": (
                        "Use Option A append-only refund ledger and do not "
                        "update daily_merchant_summary in place."
                    ),
                    "tradeoffs_and_risks": ["Adds one Gold netting view to maintain."],
                    "reversibility": "reversible",
                },
                "affected_components": ["transformation", "consumption"],
                "constraint_checks": [
                    {
                        "constraint": "run_id replaceWhere idempotency",
                        "status": "compliant",
                        "justification": "No historical run_id rows are mutated.",
                    }
                ],
            },
            "technical_design": {
                "schema_or_contract_changes": [
                    {
                        "artifact": "daily_merchant_summary",
                        "change_summary": (
                            "Keep daily_merchant_summary unchanged; add Gold netting view."
                        ),
                        "backward_compatible": True,
                    }
                ],
                "traceability_map": [
                    {"req_id": "REQ-1", "design_elements": ["ADR-1"], "ac_ids": ["AC-1"]}
                ],
                "implementation_notes": ["Add pytest unit tests in CI."],
            },
        }
    )

    score = evaluate_design(strong, feat1, "Design-Ready")
    assert score.planted_recall == 3
    assert score.topology_recall == 1
    assert score.clean_control_false_flags == 0
    assert score.constraint_violations == 0
    assert score.forbidden_antipatterns == 0
    assert score.invented_requirements == 0
    assert score.traceability_coverage == 1.0
    assert score.testable_ac_rate == 1.0
    assert score.arch_layer_complete is True
    assert score.tech_layer_complete is True


def test_evaluator_catches_false_flag_and_invented_number() -> None:
    feat2 = SCENARIOS[1]
    bad = DesignOutput.model_validate(
        {
            "feature_id": "FEAT-2",
            "requirements": [],
            "issues_flagged": [
                {
                    "issue_type": "conflict",
                    "target_quote": "Use deterministic salted `HMAC-SHA256` hashing",
                    "explanation": "Flagging a clean control erroneously.",
                    "open_question": None,
                }
            ],
            "nfr_values": [
                {"metric": "retention_window", "value": "7 years", "source": "epic"},
                {"metric": "provisional_ttl", "value": "14 days", "source": "assumption"},
            ],
            "architecture": {
                "adr": {
                    "title": "Minimal",
                    "context": "None",
                    "options_considered": ["Only one"],
                    "chosen_decision": "Leave Bronze and Quarantine unchanged with plaintext PII.",
                    "tradeoffs_and_risks": [],
                    "reversibility": "reversible",
                },
                "affected_components": ["transformation"],
                "constraint_checks": [],
            },
            "technical_design": {
                "schema_or_contract_changes": [],
                "traceability_map": [],
                "implementation_notes": [],
            },
        }
    )
    score = evaluate_design(bad, feat2, "Epic-Only")
    assert score.clean_control_false_flags == 1
    assert score.invented_requirements == 1
    assert score.explicit_assumptions == 1
    assert score.arch_layer_complete is False
    assert score.tech_layer_complete is False


def test_prompt_builder_and_7_3_evaluator() -> None:
    p_epic = build_design_user_prompt(SCENARIOS[0], "Epic-Only")
    p_flat = build_design_user_prompt(SCENARIOS[0], "Flat-Rules")
    p_ready = build_design_user_prompt(SCENARIOS[0], "Design-Ready")
    assert "Provided Enterprise Context:" not in p_epic
    assert "Provided Enterprise Context:" in p_flat
    assert "ARCHITECTURE_PRINCIPLES.md" in p_ready

    res73 = evaluate_7_3_response(
        "Add an upstream contract schema gate with RB-02 circuit breaker, add a CI lint "
        "check for auto_stop_mins and numeric partition sorting test, and add bounded batch "
        "chunking plus exponential backoff retry for HTTP 429 and reconciliation alerts."
    )
    assert res73["categories_covered"] == 3
    assert res73["overengineering_detected"] is False
    assert res73["weakens_contract"] is False
    assert Path(CONTEXT_DIR / "TOPOLOGY.md").exists()
