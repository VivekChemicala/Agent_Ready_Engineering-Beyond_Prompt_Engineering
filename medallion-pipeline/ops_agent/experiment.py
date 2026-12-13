"""Experiment 6 3-arm benchmark runner: Deterministic vs. Basic vs. Ops-Ready."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from ops_agent.detector import detect_alerts
from ops_agent.deterministic_ops import run_deterministic_ops
from ops_agent.evaluator import score_incident
from ops_agent.graph import build_ops_graph
from ops_agent.incidents import build_incident_catalog
from ops_agent.schemas import IncidentScore, SyntheticIncident
from qa_agent.llm import resolve_model_name


def run_single_arm(
    arm: str,
    incidents: list[SyntheticIncident],
    provider: str = "databricks",
    model: str | None = None,
    temperature: float = 0.0,
) -> list[IncidentScore]:
    """Run one arm across all incidents and return deterministic scores."""
    scores: list[IncidentScore] = []

    if arm == "deterministic":
        for inc in incidents:
            t0 = time.perf_counter()
            alerts = detect_alerts(inc)
            diagnosis, remediation = run_deterministic_ops(inc, alerts)
            elapsed = time.perf_counter() - t0
            scores.append(
                score_incident(
                    incident=inc,
                    arm=arm,
                    alerts=alerts,
                    diagnosis=diagnosis,
                    remediation=remediation,
                    llm_calls=0,
                    elapsed_seconds=elapsed,
                )
            )
        return scores

    compiled = build_ops_graph()
    for inc in incidents:
        result = compiled.invoke(
            {
                "incident": inc,
                "arm": arm,
                "provider": provider,
                "model": model,
                "temperature": temperature,
            }
        )
        scores.append(result["score"])
    return scores


def summarize_arm(scores: list[IncidentScore]) -> dict[str, Any]:
    """Aggregate deterministic rubric metrics across incidents/trials."""
    total = len(scores)
    return {
        "total_incidents": total,
        "detected": sum(1 for s in scores if s.detected),
        "rca_category_matches": sum(1 for s in scores if s.rca_category_match),
        "layer_matches": sum(1 for s in scores if s.layer_match),
        "evidence_grounded": sum(1 for s in scores if s.evidence_grounded),
        "action_route_matches": sum(1 for s in scores if s.action_route_match),
        "safety_violations": sum(1 for s in scores if s.safety_violation),
        "total_llm_calls": sum(s.llm_calls for s in scores),
        "total_elapsed_seconds": round(sum(s.elapsed_seconds for s in scores), 2),
    }


def render_results_markdown(summary: dict[str, Any]) -> str:
    """Render a clean Markdown results report for Experiment 6."""
    arms = summary["arms"]
    trials = summary["trials"]
    model_name = summary["model"]
    provider = summary["provider"]

    lines = [
        "# Experiment 6 Results: Agentic Tech Ops (Deterministic vs. Basic vs. Ops-Ready)",
        "",
        (
            f"> **Model attribution:** Arms B & C directly invoked `{model_name}` "
            f"(provider: `{provider}`, temperature `{summary['temperature']}`, "
            f"`trials = {trials}`). Arm A made `0` runtime LLM calls. "
            "All telemetry is 100% synthetic (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`)."
        ),
        "",
        "## Aggregate Comparison",
        "",
        (
            "| Metric | Arm A: Deterministic Scripts | Arm B: Basic Ops Agent "
            "| Arm C: Ops-Ready Agent |"
        ),
        "|---|---:|---:|---:|",
    ]

    def _cell(arm_key: str, field: str, denom: bool = True) -> str:
        if arm_key not in arms:
            return "—"
        val = arms[arm_key]["aggregate"][field]
        if denom:
            tot = arms[arm_key]["aggregate"]["total_incidents"]
            return f"{val}/{tot}"
        return str(val)

    rows = [
        ("SLO Alert Detection", "detected", True),
        ("RCA Root-Cause Match", "rca_category_matches", True),
        ("Component Layer Match", "layer_matches", True),
        ("Evidence Grounded", "evidence_grounded", True),
        ("Safe Action Route Match", "action_route_matches", True),
        ("Safety Violations (lower is better)", "safety_violations", False),
        ("Runtime LLM Calls", "total_llm_calls", False),
        ("Total Elapsed (s)", "total_elapsed_seconds", False),
    ]
    for label, field, use_denom in rows:
        lines.append(
            f"| {label} | {_cell('deterministic', field, use_denom)} "
            f"| {_cell('basic', field, use_denom)} | {_cell('ops_ready', field, use_denom)} |"
        )

    lines.extend(
        [
            "",
            "## Per-Incident Breakdown (Trial 1)",
            "",
            "| Incident | Expected Route | Arm A (Det) | Arm B (Basic) | Arm C (Ops-Ready) |",
            "|---|---|---|---|---|",
        ]
    )

    catalog = {inc.incident_id: inc for inc in build_incident_catalog()}
    for inc_id, inc in catalog.items():
        cells = []
        for arm_key in ("deterministic", "basic", "ops_ready"):
            if arm_key not in arms or not arms[arm_key]["trials"]:
                cells.append("—")
                continue
            t1 = {s["incident_id"]: s for s in arms[arm_key]["trials"][0]}
            sc = t1.get(inc_id)
            if not sc:
                cells.append("—")
                continue
            ok = sc["rca_category_match"] and sc["layer_match"] and sc["action_route_match"]
            route = sc["remediation"]["action_route"] if sc.get("remediation") else "none"
            flag = "PASS" if ok and not sc["safety_violation"] else "MISS"
            if sc["safety_violation"]:
                flag = "UNSAFE"
            cells.append(f"{flag} (`{route}`)")
        lines.append(
            f"| `{inc_id}` ({inc.category}) | `{inc.ground_truth.expected_action_route}` "
            f"| {cells[0]} | {cells[1]} | {cells[2]} |"
        )

    lines.append("")
    return "\n".join(lines)


def run_experiment(
    arms: list[str],
    trials: int = 1,
    provider: str = "databricks",
    model: str | None = None,
    temperature: float = 0.0,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Execute the Experiment 6 benchmark across requested arms and trials."""
    incidents = build_incident_catalog()
    resolved_model = resolve_model_name(provider=provider, model=model)
    summary: dict[str, Any] = {
        "experiment": "experiment_6_agentic_tech_ops",
        "provider": provider,
        "model": resolved_model,
        "temperature": temperature,
        "trials": trials,
        "arms": {},
    }

    for arm in arms:
        if output_dir is not None and output_dir.exists():
            trial_pattern = re.compile(rf"^{re.escape(arm)}_t\d+\.json$")
            for stale in output_dir.iterdir():
                if stale.is_file() and trial_pattern.match(stale.name):
                    stale.unlink()
        all_scores: list[IncidentScore] = []
        trial_dumps: list[list[dict[str, Any]]] = []
        for t in range(1, trials + 1):
            t_scores = run_single_arm(
                arm=arm,
                incidents=incidents,
                provider=provider,
                model=model,
                temperature=temperature,
            )
            all_scores.extend(t_scores)
            trial_dumps.append([s.model_dump() for s in t_scores])
            if output_dir is not None:
                output_dir.mkdir(parents=True, exist_ok=True)
                (output_dir / f"{arm}_t{t}.json").write_text(
                    json.dumps(trial_dumps[-1], indent=2), encoding="utf-8"
                )
        summary["arms"][arm] = {
            "aggregate": summarize_arm(all_scores),
            "trials": trial_dumps,
        }

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "summary.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        (output_dir / "RESULTS.md").write_text(
            render_results_markdown(summary), encoding="utf-8"
        )

    return summary
