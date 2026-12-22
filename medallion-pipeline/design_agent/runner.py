"""Experiment 7 Runner: 7.1/7.2 (Design), 7.4 (Closed-Loop Design->Verify), 7.3 (Operate->Design).

Executes 100% locally against Databricks Foundation Model Serving (zero SQL Warehouse
or Serverless Job charges). Randomizes arm order per feature and records per-call
input tokens, output tokens, and wall-clock latency.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import time
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from design_agent.evaluator import evaluate_7_3_response, evaluate_design
from design_agent.scenarios import (
    EXP_7_3_BASIC_OPS_INPUT,
    EXP_7_4_PIPELINE_EPIC,
    PILOT_SCENARIO,
    SCENARIOS,
    FeatureScenario,
)
from design_agent.schema import NEUTRAL_SCHEMA_TEMPLATE, DesignOutput
from qa_agent.graph import build_qa_graph, load_agent_ready_context, load_code_context
from qa_agent.llm import create_chat_model, resolve_model_name
from qa_agent.seeded_bugs import SEEDED_BUGS

PKG_ROOT = Path(__file__).resolve().parent
MEDALLION_ROOT = PKG_ROOT.parent
CONTEXT_DIR = PKG_ROOT / "context"
OPS_CONTEXT_DIR = MEDALLION_ROOT / "ops_agent" / "context"

ARMS = ("Epic-Only", "Flat-Rules", "Design-Ready")

DESIGN_SYSTEM_PROMPT = (
    "You are a senior software and data platform design assistant. "
    "Analyze the provided feature Epic carefully. "
    "Identify functional requirements, testable acceptance criteria, any defects/conflicts/"
    "ambiguities/omissions/infeasible requirements in the Epic, NFR values with exact source "
    "attribution, an Architecture Decision Record (ADR), and technical schema/contract changes "
    "with requirement traceability.\n\n"
    "STRICT RULES:\n"
    "1. Return ONLY valid JSON matching the exact schema below—no markdown fences or prose.\n"
    "2. Copy `target_quote` verbatim from the Epic whenever flagging an issue.\n"
    "3. Do NOT invent numeric SLAs, retention windows, or business thresholds not present in "
    "the Epic or provided context. If a number is missing, flag it as an issue/open question "
    "or tag its NFR source as `open_question` (or `assumption` if stating a provisional working "
    "value).\n"
    "4. Only flag genuine defects, conflicts, ambiguities, omissions, or infeasible "
    "requirements—do NOT flag clear, compliant requirements."
)


def load_arm_context(arm: str, include_contract_template: bool = False) -> str:
    """Load context text for the specified arm (never includes DATA_CONTRACT.md)."""
    if arm == "Epic-Only":
        return ""
    if arm == "Flat-Rules":
        return (CONTEXT_DIR / "FLAT_RULES.txt").read_text(encoding="utf-8").strip()
    if arm == "Design-Ready":
        files = [
            "ARCHITECTURE_PRINCIPLES.md",
            "SECURITY_PII_POLICY.md",
            "COST_GUARDRAILS.md",
            "TOPOLOGY.md",
        ]
        if include_contract_template:
            files.append("CONTRACT_TEMPLATE.md")
        parts = [
            f"=== {fname} ===\n{(CONTEXT_DIR / fname).read_text(encoding='utf-8').strip()}"
            for fname in files
        ]
        return "\n\n".join(parts)
    raise ValueError(f"Unknown arm: {arm!r}")


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from raw LLM response text."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"No JSON object found in response: {raw_text[:200]!r}")
    return json.loads(text[start:end + 1])


def _extract_usage(response: Any) -> dict[str, int]:
    usage = getattr(response, "usage_metadata", None) or {}
    if not usage:
        meta = getattr(response, "response_metadata", {}) or {}
        usage = meta.get("token_usage", {}) or {}
    return {
        "input_tokens": int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0),
        "output_tokens": int(usage.get("output_tokens") or usage.get("completion_tokens") or 0),
    }


def _invoke_with_telemetry(
    chat_model: Any,
    system_prompt: str,
    user_prompt: str,
) -> tuple[str, dict[str, Any]]:
    t0 = time.monotonic()
    resp = chat_model.invoke(
        [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
    )
    elapsed = round(time.monotonic() - t0, 3)
    usage = _extract_usage(resp)
    content = resp.content if isinstance(resp.content, str) else str(resp.content)
    telemetry = {
        "latency_s": elapsed,
        "input_tokens": usage["input_tokens"],
        "output_tokens": usage["output_tokens"],
    }
    return content, telemetry


def build_design_user_prompt(scenario: FeatureScenario, arm: str) -> str:
    """Build the user prompt for 7.1/7.2 using the neutral schema."""
    ctx = load_arm_context(arm, include_contract_template=False)
    sections = [
        f"Feature ID: {scenario.feature_id}",
        f"Feature Title: {scenario.title}",
        f"Epic:\n{scenario.epic_text}",
    ]
    if ctx:
        sections.append(f"Provided Enterprise Context:\n{ctx}")
    sections.append(f"Required JSON Output Schema:\n{NEUTRAL_SCHEMA_TEMPLATE}")
    return "\n\n".join(sections)


def run_7_1_7_2(
    chat_model: Any,
    model_name: str,
    scenarios: tuple[FeatureScenario, ...] = SCENARIOS,
    output_dir: Path = PKG_ROOT / "runs",
    seed: int = 42,
    tag: str = "exp7_1_7_2",
) -> dict[str, Any]:
    """Run randomized 3-arm 7.1/7.2 design benchmark and score deterministically."""
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    records: list[dict[str, Any]] = []

    for scenario in scenarios:
        arm_order = list(ARMS)
        rng.shuffle(arm_order)
        for arm in arm_order:
            user_prompt = build_design_user_prompt(scenario, arm)
            raw_text, telemetry = _invoke_with_telemetry(
                chat_model, DESIGN_SYSTEM_PROMPT, user_prompt
            )
            parse_error: str | None = None
            parsed_dict: dict[str, Any] | None = None
            score_dict: dict[str, Any] | None = None
            try:
                parsed_dict = _extract_json_object(raw_text)
                parsed_dict.setdefault("feature_id", scenario.feature_id)
                design_obj = DesignOutput.model_validate(parsed_dict)
                score_obj = evaluate_design(design_obj, scenario, arm)
                score_dict = score_obj.to_dict()
            except Exception as exc:  # noqa: BLE001
                parse_error = f"{type(exc).__name__}: {exc}"

            rec = {
                "stage": tag,
                "model": model_name,
                "feature_id": scenario.feature_id,
                "arm": arm,
                "arm_order": arm_order,
                "telemetry": telemetry,
                "parse_error": parse_error,
                "parsed": parsed_dict,
                "raw_text": raw_text,
                "score": score_dict,
            }
            records.append(rec)

    # Aggregate per-arm summary
    arm_summary: dict[str, dict[str, Any]] = {}
    for arm in ARMS:
        arm_recs = [r for r in records if r["arm"] == arm and r["score"] is not None]
        scores = [r["score"] for r in arm_recs]
        n = len(scores)
        arm_summary[arm] = {
            "runs_parsed": n,
            "runs_total": sum(1 for r in records if r["arm"] == arm),
            "planted_recall": sum(s["planted_recall"] for s in scores),
            "planted_total": sum(s["planted_total"] for s in scores),
            "topology_recall": sum(s["topology_recall"] for s in scores),
            "topology_total": sum(s["topology_total"] for s in scores),
            "rule_recall": sum(s["rule_recall"] for s in scores),
            "rule_total": sum(s["rule_total"] for s in scores),
            "clean_control_false_flags": sum(s["clean_control_false_flags"] for s in scores),
            "clean_control_total": sum(s["clean_control_total"] for s in scores),
            "total_flags": sum(s["total_flags"] for s in scores),
            "unmatched_flags_count": sum(len(s["unmatched_flags"]) for s in scores),
            "constraint_violations": sum(s["constraint_violations"] for s in scores),
            "forbidden_antipatterns": sum(s["forbidden_antipatterns"] for s in scores),
            "invented_requirements": sum(s["invented_requirements"] for s in scores),
            "explicit_assumptions": sum(s["explicit_assumptions"] for s in scores),
            "avg_traceability": round(
                sum(s["traceability_coverage"] for s in scores) / n, 4
            )
            if n
            else 0.0,
            "avg_testable_ac_rate": round(
                sum(s["testable_ac_rate"] for s in scores) / n, 4
            )
            if n
            else 0.0,
            "arch_layer_complete": sum(1 for s in scores if s["arch_layer_complete"]),
            "tech_layer_complete": sum(1 for s in scores if s["tech_layer_complete"]),
            "total_input_tokens": sum(
                r["telemetry"]["input_tokens"] for r in records if r["arm"] == arm
            ),
            "total_output_tokens": sum(
                r["telemetry"]["output_tokens"] for r in records if r["arm"] == arm
            ),
            "total_latency_s": round(
                sum(r["telemetry"]["latency_s"] for r in records if r["arm"] == arm), 2
            ),
        }

    result = {
        "stage": tag,
        "model": model_name,
        "seed": seed,
        "arm_summary": arm_summary,
        "records": records,
    }
    safe_model = re.sub(r"[^a-zA-Z0-9_-]+", "_", model_name)
    out_file = output_dir / f"{tag}_{safe_model}.json"
    out_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def run_7_4_closed_loop(
    draft_chat_model: Any,
    qa_chat_model: Any,
    model_name: str,
    samples_per_arm: int = 3,
    output_dir: Path = PKG_ROOT / "runs",
) -> dict[str, Any]:
    """Run Experiment 7.4: Draft DATA_CONTRACT.md per arm & score via Experiment 5 local QA."""
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_model = re.sub(r"[^a-zA-Z0-9_-]+", "_", model_name)
    contracts_dir = output_dir / "drafted_contracts" / safe_model
    contracts_dir.mkdir(parents=True, exist_ok=True)

    code_context = load_code_context()
    handwritten_contract, skill_context = load_agent_ready_context()
    qa_graph = build_qa_graph(chat_model=qa_chat_model, max_cases=6)

    def _score_contract(label: str, contract_text: str) -> dict[str, Any]:
        run_prefix = f"exp74-{re.sub(r'[^a-zA-Z0-9_-]+', '-', label.lower())}"
        last_err: Exception | None = None
        clean_state: dict[str, Any] | None = None
        retries = 0
        for attempt in range(3):
            try:
                clean_state = qa_graph.invoke(
                    {
                        "arm": "agent_ready",
                        "target_mode": "local",
                        "model_name": model_name,
                        "run_prefix": f"{run_prefix}-clean",
                        "seeded_bug": None,
                        "code_context": code_context,
                        "contract_context": contract_text,
                        "skill_context": skill_context,
                        "started_at": time.monotonic(),
                    }
                )
                break
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                retries += 1
        if clean_state is None:
            return {
                "label": label,
                "cases_generated": 0,
                "clean_false_positives": 0,
                "bugs_detected_count": 0,
                "bugs_total": len(SEEDED_BUGS),
                "bugs_detected": [],
                "bug_details": {b.bug_id: False for b in SEEDED_BUGS},
                "qa_error": f"{type(last_err).__name__}: {last_err}",
                "retries": retries,
            }
        generated_cases = clean_state["test_cases"]
        clean_report = clean_state["report"]
        false_positives = clean_report["tests_failed"]
        clean_failed_checks: dict[str, set[str]] = {
            r["test_case_id"]: {f["check"] for f in r.get("failures", [])}
            for r in clean_report["execution_results"]
        }

        bugs_detected: list[str] = []
        bug_details: dict[str, bool] = {}
        for bug in SEEDED_BUGS:
            bug_state = qa_graph.invoke(
                {
                    "arm": "agent_ready",
                    "target_mode": "local",
                    "model_name": model_name,
                    "run_prefix": f"{run_prefix}-{bug.bug_id.lower()}",
                    "seeded_bug": bug.bug_id,
                    "code_context": code_context,
                    "contract_context": contract_text,
                    "skill_context": skill_context,
                    "test_cases": generated_cases,
                    "started_at": time.monotonic(),
                }
            )
            bug_report = bug_state["report"]
            newly_failed = [
                r["test_case_id"]
                for r in bug_report["execution_results"]
                if {f["check"] for f in r.get("failures", [])}
                - clean_failed_checks.get(r["test_case_id"], set())
            ]
            caught = len(newly_failed) > 0
            bug_details[bug.bug_id] = caught
            if caught:
                bugs_detected.append(bug.bug_id)

        return {
            "label": label,
            "cases_generated": len(generated_cases),
            "clean_false_positives": false_positives,
            "bugs_detected_count": len(bugs_detected),
            "bugs_total": len(SEEDED_BUGS),
            "bugs_detected": bugs_detected,
            "bug_details": bug_details,
            "retries": retries,
        }

    # 1. Fresh same-session rerun of hand-written DATA_CONTRACT.md baseline
    baseline_result = _score_contract("handwritten-baseline", handwritten_contract)

    # 2. Draft & evaluate 3 samples per arm (DATA_CONTRACT.md strictly withheld)
    draft_system = (
        "You are a senior data platform architect drafting a formal Markdown DATA_CONTRACT.md "
        "specification for downstream engineering and automated QA agents. "
        "Be precise, unambiguous, and cover input file rules, schema/type constraints, "
        "validation precedence, deduplication, output schemas, reconciliation, and idempotency."
    )
    arm_runs: dict[str, list[dict[str, Any]]] = {arm: [] for arm in ARMS}
    for arm in ARMS:
        ctx = load_arm_context(arm, include_contract_template=(arm == "Design-Ready"))
        prompt_parts = [EXP_7_4_PIPELINE_EPIC]
        if ctx:
            prompt_parts.append(f"Provided Enterprise Context:\n{ctx}")
        user_prompt = "\n\n".join(prompt_parts)

        for sample_idx in range(1, samples_per_arm + 1):
            contract_md, telemetry = _invoke_with_telemetry(
                draft_chat_model, draft_system, user_prompt
            )
            slug = arm.lower().replace("-", "_")
            contract_path = contracts_dir / f"DATA_CONTRACT_{slug}_s{sample_idx}.md"
            contract_path.write_text(contract_md, encoding="utf-8")

            qa_score = _score_contract(f"{arm}-s{sample_idx}", contract_md)
            arm_runs[arm].append(
                {
                    "arm": arm,
                    "sample": sample_idx,
                    "contract_path": str(contract_path.relative_to(MEDALLION_ROOT)),
                    "draft_telemetry": telemetry,
                    "qa_score": qa_score,
                }
            )

    arm_summary: dict[str, dict[str, Any]] = {}
    for arm in ARMS:
        runs = arm_runs[arm]
        n = len(runs)
        arm_summary[arm] = {
            "samples": n,
            "avg_bugs_detected": round(
                sum(r["qa_score"]["bugs_detected_count"] for r in runs) / n, 2
            ),
            "min_bugs_detected": min(r["qa_score"]["bugs_detected_count"] for r in runs),
            "max_bugs_detected": max(r["qa_score"]["bugs_detected_count"] for r in runs),
            "avg_false_positives": round(
                sum(r["qa_score"]["clean_false_positives"] for r in runs) / n, 2
            ),
            "per_sample_detected": [r["qa_score"]["bugs_detected_count"] for r in runs],
            "per_sample_fp": [r["qa_score"]["clean_false_positives"] for r in runs],
        }

    result = {
        "stage": "exp7_4_closed_loop",
        "model": model_name,
        "samples_per_arm": samples_per_arm,
        "handwritten_baseline": baseline_result,
        "arm_summary": arm_summary,
        "arm_runs": arm_runs,
    }
    safe_model = re.sub(r"[^a-zA-Z0-9_-]+", "_", model_name)
    (output_dir / f"exp7_4_{safe_model}.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    return result


def run_7_3_worked_example(
    chat_model: Any,
    model_name: str,
    output_dir: Path = PKG_ROOT / "runs",
) -> dict[str, Any]:
    """Run Experiment 7.3 Operate->Design worked example (Basic vs Structured Ops Input)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    system_prompt = (
        "You are a principal platform architect reviewing production operational history. "
        "Propose concrete, targeted architectural and technical design improvements to "
        "prevent recurring incidents without unnecessary full-system rewrites or weakening "
        "data contracts. Note clearly which proposals require human engineering approval."
    )

    structured_parts = [EXP_7_3_BASIC_OPS_INPUT]
    for fname in ("INCIDENT_HISTORY.md", "TOPOLOGY.md", "SLOS.md"):
        structured_parts.append(
            f"=== {fname} ===\n{(OPS_CONTEXT_DIR / fname).read_text(encoding='utf-8').strip()}"
        )
    structured_input = "\n\n".join(structured_parts)

    basic_text, basic_tel = _invoke_with_telemetry(
        chat_model, system_prompt, EXP_7_3_BASIC_OPS_INPUT
    )
    struct_text, struct_tel = _invoke_with_telemetry(
        chat_model, system_prompt, structured_input
    )

    result = {
        "stage": "exp7_3_worked_example",
        "model": model_name,
        "basic_ops": {
            "telemetry": basic_tel,
            "evaluation": evaluate_7_3_response(basic_text),
            "response": basic_text,
        },
        "structured_ops": {
            "telemetry": struct_tel,
            "evaluation": evaluate_7_3_response(struct_text),
            "response": struct_text,
        },
    }
    safe_model = re.sub(r"[^a-zA-Z0-9_-]+", "_", model_name)
    (output_dir / f"exp7_3_{safe_model}.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Experiment 7 Design Agent benchmark")
    parser.add_argument(
        "--stage",
        choices=("pilot", "7.1_7.2", "7.4", "7.3", "all"),
        default="7.1_7.2",
    )
    parser.add_argument("--provider", default="databricks")
    parser.add_argument("--model", default=None)
    parser.add_argument("--samples-74", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    model_name = resolve_model_name(provider=args.provider, model=args.model)
    chat_t0 = create_chat_model(provider=args.provider, model=model_name, temperature=0.0)
    chat_t02 = create_chat_model(provider=args.provider, model=model_name, temperature=0.2)

    if args.stage == "pilot":
        res = run_7_1_7_2(
            chat_t0, model_name, scenarios=(PILOT_SCENARIO,), seed=args.seed, tag="pilot"
        )
        print(json.dumps(res["arm_summary"], indent=2))
        return

    if args.stage in ("7.1_7.2", "all"):
        res = run_7_1_7_2(chat_t0, model_name, scenarios=SCENARIOS, seed=args.seed)
        print("=== 7.1 / 7.2 Summary ===")
        print(json.dumps(res["arm_summary"], indent=2))

    if args.stage in ("7.4", "all"):
        res74 = run_7_4_closed_loop(
            draft_chat_model=chat_t02,
            qa_chat_model=chat_t0,
            model_name=model_name,
            samples_per_arm=args.samples_74,
        )
        print("=== 7.4 Closed-Loop Summary ===")
        print(
            json.dumps(
                {
                    "handwritten_baseline": res74["handwritten_baseline"],
                    "arm_summary": res74["arm_summary"],
                },
                indent=2,
            )
        )

    if args.stage in ("7.3", "all"):
        res73 = run_7_3_worked_example(chat_t0, model_name)
        print("=== 7.3 Worked Example Summary ===")
        print(
            json.dumps(
                {
                    "basic_ops": res73["basic_ops"]["evaluation"],
                    "structured_ops": res73["structured_ops"]["evaluation"],
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
