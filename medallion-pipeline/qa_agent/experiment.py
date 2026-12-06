"""Experiment 5 A/B Runner: basic vs agent_ready LangGraph QA Agent against 6 seeded bugs."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from qa_agent.databricks_client import DatabricksQAClient
from qa_agent.graph import (
    build_qa_graph,
    load_agent_ready_context,
    load_code_context,
)
from qa_agent.seeded_bugs import SEEDED_BUGS


def run_ab_experiment(
    chat_model: Any,
    model_name: str,
    trials: int = 1,
    max_cases: int = 6,
    output_dir: str | Path = "qa_agent/runs",
    live_databricks_client: DatabricksQAClient | None = None,
) -> dict[str, Any]:
    """Run paired basic vs agent_ready QA trials and score against clean + 6 seeded bugs."""
    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    code_context = load_code_context()
    contract_context, skill_context = load_agent_ready_context()
    local_graph = build_qa_graph(chat_model=chat_model, max_cases=max_cases)

    trial_records: list[dict[str, Any]] = []

    for arm in ("basic", "agent_ready"):
        for trial_idx in range(1, trials + 1):
            run_prefix = f"exp5-{arm}-t{trial_idx}"
            # 1. Design tests + execute against the CLEAN pipeline (false-positive check)
            clean_state = local_graph.invoke(
                {
                    "arm": arm,
                    "target_mode": "local",
                    "model_name": model_name,
                    "run_prefix": f"{run_prefix}-clean",
                    "seeded_bug": None,
                    "code_context": code_context,
                    "contract_context": contract_context if arm == "agent_ready" else "",
                    "skill_context": skill_context if arm == "agent_ready" else "",
                    "started_at": time.monotonic(),
                }
            )
            generated_cases = clean_state["test_cases"]
            clean_report = clean_state["report"]
            false_positives = clean_report["tests_failed"]

            # 2. Score the exact same generated suite against each of the 6 seeded bugs
            bug_results: dict[str, dict[str, Any]] = {}
            detected_count = 0
            triage_layer_hits = 0

            clean_failed_checks: dict[str, set[str]] = {
                r["test_case_id"]: {f["check"] for f in r.get("failures", [])}
                for r in clean_report["execution_results"]
            }

            for bug in SEEDED_BUGS:
                bug_state = local_graph.invoke(
                    {
                        "arm": arm,
                        "target_mode": "local",
                        "model_name": model_name,
                        "run_prefix": f"{run_prefix}-{bug.bug_id.lower()}",
                        "seeded_bug": bug.bug_id,
                        "code_context": code_context,
                        "contract_context": contract_context if arm == "agent_ready" else "",
                        "skill_context": skill_context if arm == "agent_ready" else "",
                        "test_cases": generated_cases,
                        "started_at": time.monotonic(),
                    }
                )
                bug_report = bug_state["report"]
                # A bug is caught if any test case exhibits assertion check failures
                # that were not already failing on the clean baseline.
                newly_failed: list[str] = []
                for r in bug_report["execution_results"]:
                    tc_id = r["test_case_id"]
                    bug_checks = {f["check"] for f in r.get("failures", [])}
                    baseline_checks = clean_failed_checks.get(tc_id, set())
                    if bug_checks - baseline_checks:
                        newly_failed.append(tc_id)

                newly_failed_set = set(newly_failed)
                detected = len(newly_failed) > 0
                if detected:
                    detected_count += 1
                    layers = {
                        d.get("layer")
                        for d in bug_report.get("defects_found", [])
                        if d.get("test_case_id") in newly_failed_set
                    }
                    if bug.layer in layers:
                        triage_layer_hits += 1

                bug_results[bug.bug_id] = {
                    "title": bug.title,
                    "expected_layer": bug.layer,
                    "detected": detected,
                    "newly_failed_cases": newly_failed,
                    "defects_found": bug_report.get("defects_found", []),
                }

            # 3. Optional live Databricks Serverless verification of first test case(s)
            live_db_summary: dict[str, Any] | None = None
            if live_databricks_client is not None and trial_idx == 1:
                db_graph = build_qa_graph(
                    chat_model=chat_model,
                    databricks_client=live_databricks_client,
                    max_cases=max_cases,
                )
                db_state = db_graph.invoke(
                    {
                        "arm": arm,
                        "target_mode": "databricks",
                        "model_name": model_name,
                        "run_prefix": f"live-{arm}-t{trial_idx}",
                        "seeded_bug": None,
                        "code_context": code_context,
                        "contract_context": contract_context if arm == "agent_ready" else "",
                        "skill_context": skill_context if arm == "agent_ready" else "",
                        "test_cases": generated_cases[:1],
                        "started_at": time.monotonic(),
                    }
                )
                live_db_summary = db_state["report"]

            record = {
                "arm": arm,
                "trial": trial_idx,
                "model": model_name,
                "test_cases_generated": len(generated_cases),
                "clean_passed": clean_report["tests_passed"],
                "clean_failed_false_positives": false_positives,
                "bugs_detected": detected_count,
                "bugs_total": len(SEEDED_BUGS),
                "triage_layer_hits": triage_layer_hits,
                "bug_results": bug_results,
                "generated_test_cases": generated_cases,
                "live_databricks_verification": live_db_summary,
            }
            trial_records.append(record)
            (out_root / f"{arm}_t{trial_idx}.json").write_text(
                json.dumps(record, indent=2) + "\n", encoding="utf-8"
            )

    summary = _aggregate_summary(trial_records, model_name=model_name)
    (out_root / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    (out_root / "RESULTS.md").write_text(_render_results_md(summary), encoding="utf-8")
    return summary


def _aggregate_summary(records: list[dict[str, Any]], model_name: str) -> dict[str, Any]:
    by_arm: dict[str, list[dict[str, Any]]] = {"basic": [], "agent_ready": []}
    for rec in records:
        by_arm[rec["arm"]].append(rec)

    arm_stats: dict[str, dict[str, Any]] = {}
    for arm, items in by_arm.items():
        if not items:
            continue
        n = len(items)
        arm_stats[arm] = {
            "trials": n,
            "avg_test_cases": round(sum(i["test_cases_generated"] for i in items) / n, 2),
            "total_false_positives": sum(i["clean_failed_false_positives"] for i in items),
            "avg_bugs_detected": round(sum(i["bugs_detected"] for i in items) / n, 2),
            "bugs_total": len(SEEDED_BUGS),
            "avg_triage_layer_hits": round(sum(i["triage_layer_hits"] for i in items) / n, 2),
            "per_bug_detection": {
                bug.bug_id: sum(1 for i in items if i["bug_results"][bug.bug_id]["detected"])
                for bug in SEEDED_BUGS
            },
        }

    return {
        "experiment": "Experiment 5: Agentic QA (LangGraph + Databricks Medallion)",
        "model": model_name,
        "dataset_label": "SYNTHETIC",
        "arm_stats": arm_stats,
        "trials": records,
    }


def _render_results_md(summary: dict[str, Any]) -> str:
    stats = summary["arm_stats"]
    lines = [
        "# Experiment 5: Agentic QA Results (LangGraph + Databricks)",
        "",
        "> **Synthetic data only.** All test fixtures and identifiers are synthetic.",
        f"> **Model called:** `{summary['model']}` (temperature 0).",
        "",
        "## Arm Comparison",
        "",
        "| Metric | Basic Arm | Agent-Ready Arm (Contract + QA Skill) |",
        "|---|---|---|",
    ]
    b = stats.get("basic", {})
    a = stats.get("agent_ready", {})
    lines.append(f"| Trials | {b.get('trials', 0)} | {a.get('trials', 0)} |")
    lines.append(
        f"| Avg test cases generated | {b.get('avg_test_cases', 0)} | "
        f"{a.get('avg_test_cases', 0)} |"
    )
    lines.append(
        f"| False positives on clean code | {b.get('total_false_positives', 0)} | "
        f"{a.get('total_false_positives', 0)} |"
    )
    lines.append(
        f"| Avg seeded bugs caught (of {len(SEEDED_BUGS)}) | "
        f"{b.get('avg_bugs_detected', 0)} | {a.get('avg_bugs_detected', 0)} |"
    )
    lines.append(
        f"| Avg triage layer accuracy | {b.get('avg_triage_layer_hits', 0)} | "
        f"{a.get('avg_triage_layer_hits', 0)} |"
    )

    lines.extend(
        [
            "",
            "## Per-Bug Detection",
            "",
            "| Bug | Layer | Defect | Basic | Agent-Ready |",
            "|---|---|---|---|---|",
        ]
    )
    for bug in SEEDED_BUGS:
        b_hits = b.get("per_bug_detection", {}).get(bug.bug_id, 0)
        a_hits = a.get("per_bug_detection", {}).get(bug.bug_id, 0)
        b_trials = b.get("trials", 0)
        a_trials = a.get("trials", 0)
        lines.append(
            f"| {bug.bug_id} | `{bug.layer}` | {bug.title} | "
            f"{b_hits}/{b_trials} | {a_hits}/{a_trials} |"
        )
    lines.append("")
    return "\n".join(lines)
