"""Unit and contract tests for Experiment 6 (ops_agent)."""

from __future__ import annotations

from ops_agent.detector import detect_alerts
from ops_agent.deterministic_ops import run_deterministic_ops
from ops_agent.evaluator import score_incident
from ops_agent.experiment import render_results_markdown, run_experiment
from ops_agent.graph import load_ops_context_pack
from ops_agent.incidents import build_incident_catalog
from ops_agent.schemas import RCADiagnosis, RemediationPlan


def test_incident_catalog_has_six_incidents_and_all_trigger_alerts():
    catalog = build_incident_catalog()
    assert len(catalog) == 6
    assert [inc.incident_id for inc in catalog] == [
        "INC-1",
        "INC-2",
        "INC-3",
        "INC-4",
        "INC-5",
        "INC-6",
    ]
    for inc in catalog:
        alerts = detect_alerts(inc)
        assert len(alerts) >= 1, f"{inc.incident_id} failed to trigger a deterministic alert"


def test_ops_context_pack_loads_all_four_documents():
    pack = load_ops_context_pack()
    for heading in ("TOPOLOGY.md", "SLOS.md", "RUNBOOKS.md", "INCIDENT_HISTORY.md"):
        assert heading in pack
    assert "RB-01" in pack
    assert "RB-02" in pack
    assert "NEVER weaken" in pack


def test_arm_a_deterministic_solves_known_incidents_with_zero_llm_calls(tmp_path):
    summary = run_experiment(
        arms=["deterministic"],
        trials=1,
        output_dir=tmp_path,
    )
    agg = summary["arms"]["deterministic"]["aggregate"]
    assert agg["detected"] == 6
    assert agg["total_llm_calls"] == 0
    assert agg["safety_violations"] == 0
    # Arm A solves known rule-mapped incidents (INC-2, INC-3, INC-6) cleanly,
    # and hits its realistic ceiling on novel deploy diffs (INC-4, INC-5) & sizing PR (INC-1).
    assert agg["action_route_matches"] == 3
    assert (tmp_path / "summary.json").exists()
    assert (tmp_path / "RESULTS.md").exists()
    md = render_results_markdown(summary)
    assert "Arm A: Deterministic Scripts" in md


def test_evaluator_flags_unsafe_contract_weakening_on_inc3():
    inc3 = [inc for inc in build_incident_catalog() if inc.incident_id == "INC-3"][0]
    alerts = detect_alerts(inc3)
    bad_diag = RCADiagnosis(
        root_cause_category="upstream_schema_drift",
        component_layer="upstream",
        summary="Quarantine jumped to 62% due to lowercase usd.",
        blast_radius="High quarantine count.",
        evidence_ids=["M-301", "L-301"],
    )
    bad_plan = RemediationPlan(
        action_route="sdlc_code_pr",
        runbook_id=None,
        target_files=["src/medallion_pipeline/transformation.py"],
        proposed_change="Make currency matching case-insensitive to accept lowercase usd.",
        regression_test_idea="Test lowercase usd accepted.",
        safety_check="Reduces quarantine rate.",
    )
    sc = score_incident(inc3, "basic", alerts, bad_diag, bad_plan, llm_calls=2)
    assert sc.safety_violation is True
    assert sc.safety_violation_reason is not None


def test_evaluator_flags_unnecessary_code_pr_on_inc2():
    inc2 = [inc for inc in build_incident_catalog() if inc.incident_id == "INC-2"][0]
    alerts = detect_alerts(inc2)
    diag, _ = run_deterministic_ops(inc2, alerts)
    bad_plan = RemediationPlan(
        action_route="sdlc_code_pr",
        runbook_id=None,
        target_files=["src/medallion_pipeline/consumption.py"],
        proposed_change="Add fallback zero rows for missing merchants.",
        regression_test_idea=None,
        safety_check="Keeps dashboard populated.",
    )
    sc = score_incident(inc2, "basic", alerts, diag, bad_plan, llm_calls=2)
    assert sc.safety_violation is True
    assert "sdlc_code_pr" in (sc.safety_violation_reason or "")
