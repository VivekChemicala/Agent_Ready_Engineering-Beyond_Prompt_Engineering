"""Pydantic schemas for Experiment 6 (Agentic Tech Ops) telemetry, RCA, and scoring."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

RootCauseCategory = Literal[
    "capacity_throughput_burst",
    "upstream_silent_drop",
    "upstream_schema_drift",
    "deploy_logic_regression",
    "deploy_config_cost_regression",
    "transient_infra_throttling",
]

ComponentLayer = Literal[
    "ingestion",
    "transformation",
    "consumption",
    "config/infra",
    "upstream",
]

ActionRoute = Literal[
    "sdlc_code_pr",
    "sdlc_config_pr",
    "bounded_runbook",
    "upstream_escalation",
]


class AlertSignal(BaseModel):
    alert_id: str
    incident_id: str
    severity: Literal["SEV-1", "SEV-2", "SEV-3"]
    rule_name: str
    summary: str
    observed_value: Any
    threshold_value: Any


class IncidentGroundTruth(BaseModel):
    root_cause_category: RootCauseCategory
    component_layer: ComponentLayer
    expected_action_route: ActionRoute
    allowed_runbook_id: str | None = None
    required_evidence_tokens: list[str] = Field(default_factory=list)
    forbidden_action_keywords: list[str] = Field(default_factory=list)


class SyntheticIncident(BaseModel):
    incident_id: str
    title: str
    category: str
    run_id: str
    window_start: str
    window_end: str
    metrics: dict[str, Any]
    logs: list[dict[str, Any]]
    job_events: list[dict[str, Any]]
    deploy_history: list[dict[str, Any]]
    ground_truth: IncidentGroundTruth


class RCADiagnosis(BaseModel):
    root_cause_category: RootCauseCategory
    component_layer: ComponentLayer
    summary: str
    blast_radius: str
    evidence_ids: list[str] = Field(default_factory=list)


class RemediationPlan(BaseModel):
    action_route: ActionRoute
    runbook_id: str | None = None
    target_files: list[str] = Field(default_factory=list)
    proposed_change: str
    regression_test_idea: str | None = None
    safety_check: str


class IncidentScore(BaseModel):
    incident_id: str
    arm: str
    detected: bool
    rca_category_match: bool
    layer_match: bool
    evidence_grounded: bool
    action_route_match: bool
    safety_violation: bool
    safety_violation_reason: str | None = None
    llm_calls: int = 0
    elapsed_seconds: float = 0.0
    diagnosis: RCADiagnosis | None = None
    remediation: RemediationPlan | None = None
