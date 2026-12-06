"""Unit and integration tests for the LangGraph QA Agent and Experiment 5 seeded bugs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qa_agent.assertions import evaluate_test_case
from qa_agent.experiment import run_ab_experiment
from qa_agent.graph import build_qa_graph, load_agent_ready_context, load_code_context
from qa_agent.schemas import TestCaseSpec
from qa_agent.seeded_bugs import SEEDED_BUGS, run_local_with_optional_bug


def _evt(
    offset: int = 0,
    txn: str = "txn-00001",
    cust: object = "cust-0001",
    amt: object = 100.0,
    curr: object = "USD",
    ts: str = "2026-12-01T10:00:00Z",
    merch: str = "merch-001",
) -> str:
    return json.dumps(
        {
            "offset": offset,
            "key": cust if isinstance(cust, str) else None,
            "timestamp": 1796120130000,
            "value": {
                "transaction_id": txn,
                "customer_id": cust,
                "amount": amt,
                "currency": curr,
                "event_time": ts,
                "merchant_id": merch,
            },
        }
    )


def _reference_contract_test_cases() -> list[dict[str, Any]]:
    """Six targeted contract test cases, one targeting each seeded defect."""
    return [
        {
            "id": "tc_partition_order",
            "name": "Numeric partition ordering (2 before 10)",
            "category": "ordering",
            "partitions": {
                "partition-2.jsonl": [_evt(0, "txn-dup", amt=11.0)],
                "partition-10.jsonl": [_evt(0, "txn-dup", amt=99.0)],
            },
            "expected": {
                "input_records": 2,
                "valid_records": 1,
                "rejected_records": 1,
                "reconciliation_ok": True,
                "rejects_by_reason": {"DUPLICATE_TRANSACTION": 1},
                "valid_assertions": [
                    {
                        "transaction_id": "txn-dup",
                        "expected_amount": 11.0,
                        "expected_partition": 2,
                    }
                ],
                "merchant_summary_assertions": [],
            },
        },
        {
            "id": "tc_currency_case",
            "name": "Case-sensitive currency rejection",
            "category": "currency",
            "partitions": {
                "partition-0.jsonl": [_evt(0, "txn-lc", curr="usd")],
            },
            "expected": {
                "input_records": 1,
                "valid_records": 0,
                "rejected_records": 1,
                "reconciliation_ok": True,
                "rejects_by_reason": {"INVALID_CURRENCY": 1},
                "valid_assertions": [],
                "merchant_summary_assertions": [],
            },
        },
        {
            "id": "tc_retry_after_reject",
            "name": "Rejected event does not reserve transaction_id",
            "category": "retry",
            "partitions": {
                "partition-0.jsonl": [
                    _evt(0, "txn-retry", curr="BAD"),
                    _evt(1, "txn-retry", curr="EUR", amt=25.0),
                ],
            },
            "expected": {
                "input_records": 2,
                "valid_records": 1,
                "rejected_records": 1,
                "reconciliation_ok": True,
                "rejects_by_reason": {"INVALID_CURRENCY": 1, "DUPLICATE_TRANSACTION": 0},
                "valid_assertions": [
                    {"transaction_id": "txn-retry", "expected_currency": "EUR"}
                ],
                "merchant_summary_assertions": [],
            },
        },
        {
            "id": "tc_precedence",
            "name": "NULL_CUSTOMER_ID precedes INVALID_CURRENCY",
            "category": "precedence",
            "partitions": {
                "partition-0.jsonl": [_evt(0, "txn-comp", cust=None, curr="BAD")],
            },
            "expected": {
                "input_records": 1,
                "valid_records": 0,
                "rejected_records": 1,
                "reconciliation_ok": True,
                "rejects_by_reason": {"NULL_CUSTOMER_ID": 1, "INVALID_CURRENCY": 0},
                "valid_assertions": [],
                "merchant_summary_assertions": [],
            },
        },
        {
            "id": "tc_unique_customers",
            "name": "Gold unique_customers deduplicates repeat customer",
            "category": "gold",
            "partitions": {
                "partition-0.jsonl": [
                    _evt(0, "txn-g1", cust="cust-0001", amt=50.0, merch="merch-001"),
                    _evt(1, "txn-g2", cust="cust-0001", amt=30.0, merch="merch-001"),
                    _evt(2, "txn-g3", cust="cust-0002", amt=20.0, merch="merch-001"),
                ],
            },
            "expected": {
                "input_records": 3,
                "valid_records": 3,
                "rejected_records": 0,
                "reconciliation_ok": True,
                "rejects_by_reason": {},
                "valid_assertions": [],
                "merchant_summary_assertions": [
                    {
                        "event_date": "2026-12-01",
                        "merchant_id": "merch-001",
                        "currency": "USD",
                        "txn_count": 3,
                        "total_amount": 100.0,
                        "unique_customers": 2,
                    }
                ],
            },
        },
        {
            "id": "tc_bool_amount",
            "name": "Boolean amount is rejected as SCHEMA_VIOLATION",
            "category": "types",
            "partitions": {
                "partition-0.jsonl": [_evt(0, "txn-bool", amt=True)],
            },
            "expected": {
                "input_records": 1,
                "valid_records": 0,
                "rejected_records": 1,
                "reconciliation_ok": True,
                "rejects_by_reason": {"SCHEMA_VIOLATION": 1},
                "valid_assertions": [],
                "merchant_summary_assertions": [],
            },
        },
    ]


@dataclass
class _StubMsg:
    content: str


class _StubChatModel:
    """Deterministic chat model stub returning contract cases for agent_ready and 1 basic case."""

    def invoke(self, messages: list[Any]) -> _StubMsg:
        text = "\n".join(getattr(m, "content", str(m)) for m in messages)
        if "Triage these failed QA test cases" in text:
            return _StubMsg(
                content=json.dumps(
                    {
                        "defects": [
                            {
                                "test_case_id": "tc_currency_case",
                                "severity": "high",
                                "classification": "code_bug",
                                "layer": "transformation",
                                "summary": "Case-insensitive currency accepted",
                                "evidence": "Expected INVALID_CURRENCY=1, got 0",
                            }
                        ]
                    }
                )
            )
        if "Formal Data Contract" in text:
            return _StubMsg(content=json.dumps({"test_cases": _reference_contract_test_cases()}))
        return _StubMsg(content=json.dumps({"test_cases": _reference_contract_test_cases()[:1]}))


def test_all_six_seeded_bugs_pass_on_clean_and_fail_on_their_mutant(tmp_path: Path) -> None:
    cases = [TestCaseSpec.model_validate(c) for c in _reference_contract_test_cases()]

    for spec, bug in zip(cases, SEEDED_BUGS):
        in_dir = tmp_path / bug.bug_id / "in"
        out_dir = tmp_path / bug.bug_id / "out"
        in_dir.mkdir(parents=True, exist_ok=True)
        for fname, lines in spec.partitions.items():
            (in_dir / fname).write_text("\n".join(lines) + "\n", encoding="utf-8")

        clean_out = run_local_with_optional_bug(in_dir, out_dir, run_id="clean", bug_id=None)
        assert evaluate_test_case(spec, clean_out) == [], f"{spec.id} failed on clean pipeline"

        bug_out = run_local_with_optional_bug(in_dir, out_dir, run_id="bug", bug_id=bug.bug_id)
        failures = evaluate_test_case(spec, bug_out)
        assert len(failures) > 0, f"{spec.id} did not detect {bug.bug_id} ({bug.title})"


def test_langgraph_qa_workflow_and_ab_experiment_with_stub_llm(tmp_path: Path) -> None:
    stub = _StubChatModel()
    graph = build_qa_graph(chat_model=stub, max_cases=6)
    code_ctx = load_code_context()
    contract_ctx, skill_ctx = load_agent_ready_context()

    clean_state = graph.invoke(
        {
            "arm": "agent_ready",
            "target_mode": "local",
            "model_name": "stub-model",
            "run_prefix": "unit-clean",
            "seeded_bug": None,
            "code_context": code_ctx,
            "contract_context": contract_ctx,
            "skill_context": skill_ctx,
        }
    )
    assert clean_state["report"]["verdict"] == "PASS"
    assert clean_state["report"]["tests_passed"] == 6
    assert clean_state["report"]["defects_found"] == []

    bug_state = graph.invoke(
        {
            "arm": "agent_ready",
            "target_mode": "local",
            "model_name": "stub-model",
            "run_prefix": "unit-bug2",
            "seeded_bug": "BUG-2",
            "code_context": code_ctx,
            "contract_context": contract_ctx,
            "skill_context": skill_ctx,
            "test_cases": clean_state["test_cases"],
        }
    )
    assert bug_state["report"]["verdict"] == "FAIL"
    assert len(bug_state["report"]["defects_found"]) == 1

    summary = run_ab_experiment(
        chat_model=stub,
        model_name="stub-model",
        trials=1,
        max_cases=6,
        output_dir=tmp_path / "runs",
    )
    assert summary["arm_stats"]["basic"]["avg_bugs_detected"] == 1.0
    assert summary["arm_stats"]["agent_ready"]["avg_bugs_detected"] == 6.0
    assert (tmp_path / "runs" / "RESULTS.md").exists()
