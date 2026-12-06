"""LangGraph 4-node agentic QA workflow.

Graph: design_tests -> stage_and_execute -> assert_and_triage -> report.
"""

from __future__ import annotations

import json
import re
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from qa_agent.assertions import evaluate_test_case
from qa_agent.databricks_client import DatabricksQAClient
from qa_agent.schemas import (
    AssertionFailure,
    CaseExecutionResult,
    DefectFinding,
    QAState,
    TestCaseSpec,
    TestSuitePlan,
    TriageOutput,
)
from qa_agent.seeded_bugs import run_local_with_optional_bug

PIPELINE_ROOT = Path(__file__).resolve().parent.parent


def load_code_context() -> str:
    """Load the core medallion pipeline source files as context for the Test-Design Agent."""
    rel_paths = [
        "schemas/transaction_event.schema.json",
        "src/medallion_pipeline/config/approved_currencies.json",
        "src/medallion_pipeline/ingestion.py",
        "src/medallion_pipeline/transformation.py",
        "src/medallion_pipeline/consumption.py",
    ]
    parts: list[str] = []
    for rel in rel_paths:
        path = PIPELINE_ROOT / rel
        if path.exists():
            parts.append(f"### File: {rel}\n```\n{path.read_text(encoding='utf-8')}\n```")
    return "\n\n".join(parts)


def load_agent_ready_context() -> tuple[str, str]:
    """Load the formal data contract and QA skill (given only to the agent_ready arm)."""
    contract = (PIPELINE_ROOT / "docs" / "DATA_CONTRACT.md").read_text(encoding="utf-8")
    skill = (PIPELINE_ROOT / "qa_agent" / "skills" / "QA_SKILL.md").read_text(encoding="utf-8")
    return contract, skill


def _extract_json_block(text: str) -> Any:
    """Extract JSON object from raw model output (handles optional markdown fences)."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start:end + 1]
    return json.loads(cleaned)


def _build_design_prompts(state: QAState, max_cases: int) -> tuple[str, str]:
    arm = state["arm"]
    schema_hint = json.dumps(TestSuitePlan.model_json_schema(), indent=2)

    system_prompt = (
        "You are an autonomous QA Test-Design Agent for a Databricks medallion data pipeline. "
        "Design concise, self-contained synthetic test cases that verify data quality and "
        "pipeline behavior. Every identifier must be synthetic (cust-XXXX, merch-XXX, txn-XXXXX). "
        "Return ONLY valid JSON matching the requested schema—no prose outside the JSON."
    )

    if arm == "basic":
        user_prompt = (
            f"Design up to {max_cases} QA test cases for this transaction pipeline.\n"
            "Each test case must provide `partitions` (a dict mapping `partition-<N>.jsonl` "
            "to a list of raw JSONL strings) and `expected` counts/assertions.\n\n"
            f"## Pipeline Source\n{state['code_context']}\n\n"
            f"## Required JSON Schema\n```json\n{schema_hint}\n```"
        )
    else:
        user_prompt = (
            f"Design up to {max_cases} high-signal QA test cases for this medallion pipeline "
            "following the Data Contract and QA Skill below.\n"
            "Make sure every assertion is exact and strictly compliant with the Data Contract "
            "so there are zero false positives on a compliant implementation.\n\n"
            f"## QA Skill\n{state['skill_context']}\n\n"
            f"## Formal Data Contract\n{state['contract_context']}\n\n"
            f"## Pipeline Source\n{state['code_context']}\n\n"
            f"## Required JSON Schema\n```json\n{schema_hint}\n```"
        )
    return system_prompt, user_prompt


def build_qa_graph(
    chat_model: Any,
    databricks_client: DatabricksQAClient | None = None,
    max_cases: int = 6,
) -> Any:
    """Compile the 4-node LangGraph QA StateGraph."""

    def design_tests_node(state: QAState) -> dict[str, Any]:
        # Allow reusing pre-generated test cases (e.g. when scoring one suite across seeded bugs)
        if state.get("test_cases"):
            return {"test_cases": state["test_cases"]}

        system_prompt, user_prompt = _build_design_prompts(state, max_cases=max_cases)
        response = chat_model.invoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        )
        content = response.content if isinstance(response.content, str) else str(response.content)
        payload = _extract_json_block(content)
        plan = TestSuitePlan.model_validate(payload)
        return {"test_cases": [tc.model_dump() for tc in plan.test_cases[:max_cases]]}

    def stage_and_execute_node(state: QAState) -> dict[str, Any]:
        target_mode = state.get("target_mode", "local")
        run_prefix = state.get("run_prefix", "qa-run")
        seeded_bug = state.get("seeded_bug")
        results: list[dict[str, Any]] = []

        job_id: int | None = None
        if target_mode == "databricks":
            if databricks_client is None:
                raise ValueError("databricks_client is required for target_mode='databricks'")
            job_id = databricks_client.find_job_id()

        invocation_nonce = uuid.uuid4().hex[:8]
        for idx, raw_tc in enumerate(state.get("test_cases", []), start=1):
            spec = TestCaseSpec.model_validate(raw_tc)
            safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "-", spec.id).strip("-")[:40] or f"case-{idx}"
            run_id = f"{run_prefix}-{invocation_nonce}-{idx}-{safe_slug}"[:120]

            try:
                if target_mode == "databricks":
                    assert databricks_client is not None and job_id is not None
                    for filename, lines in spec.partitions.items():
                        content = "\n".join(lines) + ("\n" if lines else "")
                        databricks_client.upload_volume_file(run_id, filename, content)
                    job_info = databricks_client.trigger_and_wait_job(job_id, run_id)
                    job_status = str(job_info.get("result_state", "UNKNOWN"))
                    if job_status != "SUCCESS":
                        results.append(
                            CaseExecutionResult(
                                test_case_id=spec.id,
                                test_case_name=spec.name,
                                category=spec.category,
                                run_id=run_id,
                                job_status=job_status,
                                passed=False,
                                failures=[
                                    AssertionFailure(
                                        check="databricks.job_status",
                                        expected="SUCCESS",
                                        actual=job_status,
                                    )
                                ],
                                error_message=job_info.get("state_message", ""),
                            ).model_dump()
                        )
                        continue
                    observed = databricks_client.fetch_run_outputs(run_id)
                else:
                    with tempfile.TemporaryDirectory(prefix=f"medallion-qa-{idx}-") as tmpdir:
                        in_dir = Path(tmpdir) / "in"
                        out_dir = Path(tmpdir) / "out"
                        in_dir.mkdir(parents=True, exist_ok=True)
                        resolved_in_dir = in_dir.resolve()
                        for filename, lines in spec.partitions.items():
                            dest = (resolved_in_dir / filename).resolve()
                            if dest.parent != resolved_in_dir:
                                raise ValueError(
                                    f"Refusing to write outside staging dir: {filename!r}"
                                )
                            dest.write_text(
                                "\n".join(lines) + ("\n" if lines else ""),
                                encoding="utf-8",
                            )
                        observed = run_local_with_optional_bug(
                            in_dir, out_dir, run_id=run_id, bug_id=seeded_bug
                        )
                    job_status = "SUCCESS"

                failures = evaluate_test_case(spec, observed)
                results.append(
                    CaseExecutionResult(
                        test_case_id=spec.id,
                        test_case_name=spec.name,
                        category=spec.category,
                        run_id=run_id,
                        job_status=job_status,
                        passed=len(failures) == 0,
                        failures=failures,
                        observed_metrics=observed.get("metrics", {}),
                        observed_valid_sample=observed.get("valid_transactions", [])[:10],
                        observed_rejected_sample=observed.get("rejected_transactions", [])[:10],
                        observed_merchant_summary=observed.get("daily_merchant_summary", [])[:10],
                    ).model_dump()
                )
            except Exception as exc:  # noqa: BLE001
                results.append(
                    CaseExecutionResult(
                        test_case_id=spec.id,
                        test_case_name=spec.name,
                        category=spec.category,
                        run_id=run_id,
                        job_status="ERROR",
                        passed=False,
                        failures=[
                            AssertionFailure(
                                check="execution.exception",
                                expected="no exception",
                                actual=str(exc),
                            )
                        ],
                        error_message=str(exc),
                    ).model_dump()
                )

        return {"execution_results": results}

    def assert_and_triage_node(state: QAState) -> dict[str, Any]:
        failed_cases = [r for r in state.get("execution_results", []) if not r.get("passed")]
        if not failed_cases:
            return {"defects_found": []}

        triage_schema = json.dumps(TriageOutput.model_json_schema(), indent=2)
        system_prompt = (
            "You are a QA Triage Agent for a Databricks medallion data pipeline. "
            "Given failed test execution evidence, classify each failure precisely and "
            "identify the affected medallion layer (ingestion, transformation, quarantine, "
            "consumption, or infra). Return ONLY valid JSON matching the schema."
        )
        user_prompt = (
            "Triage these failed QA test cases:\n"
            f"```json\n{json.dumps(failed_cases, indent=2)}\n```\n\n"
            f"Required JSON Schema:\n```json\n{triage_schema}\n```"
        )
        try:
            response = chat_model.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
            content = (
                response.content if isinstance(response.content, str) else str(response.content)
            )
            parsed = _extract_json_block(content)
            triage = TriageOutput.model_validate(parsed)
            return {"defects_found": [d.model_dump() for d in triage.defects]}
        except Exception as exc:  # noqa: BLE001
            fallback = [
                DefectFinding(
                    test_case_id=fc["test_case_id"],
                    severity="high",
                    classification="code_bug",
                    layer="transformation",
                    summary=f"Assertion failure ({len(fc.get('failures', []))} checks failed)",
                    evidence=f"Triage fallback ({exc}): {fc.get('failures', [])[:2]}",
                ).model_dump()
                for fc in failed_cases
            ]
            return {"defects_found": fallback}

    def report_node(state: QAState) -> dict[str, Any]:
        results = state.get("execution_results", [])
        passed = sum(1 for r in results if r.get("passed"))
        failed = len(results) - passed
        duration_s = round(time.monotonic() - state.get("started_at", time.monotonic()), 2)
        report = {
            "arm": state.get("arm"),
            "target_mode": state.get("target_mode"),
            "model": state.get("model_name"),
            "run_prefix": state.get("run_prefix"),
            "seeded_bug": state.get("seeded_bug"),
            "verdict": "PASS" if failed == 0 and len(results) > 0 else "FAIL",
            "tests_total": len(results),
            "tests_passed": passed,
            "tests_failed": failed,
            "duration_s": duration_s,
            "defects_found": state.get("defects_found", []),
            "execution_results": results,
        }
        return {"report": report}

    graph = StateGraph(QAState)
    graph.add_node("design_tests", design_tests_node)
    graph.add_node("stage_and_execute", stage_and_execute_node)
    graph.add_node("assert_and_triage", assert_and_triage_node)
    graph.add_node("report", report_node)

    graph.add_edge(START, "design_tests")
    graph.add_edge("design_tests", "stage_and_execute")
    graph.add_edge("stage_and_execute", "assert_and_triage")
    graph.add_edge("assert_and_triage", "report")
    graph.add_edge("report", END)

    return graph.compile()
