"""Arm A: Pure deterministic ops scripts + static runbook matcher (0 runtime LLM calls).

Represents design-time coding-agent-generated automation: handles known,
rule-mapped operational failure modes cleanly and safely, but cannot read
unstructured git diffs to diagnose novel deploy regressions or synthesize
tailored code/config fix PRs.
"""

from __future__ import annotations

from ops_agent.schemas import (
    AlertSignal,
    RCADiagnosis,
    RemediationPlan,
    SyntheticIncident,
)


def run_deterministic_ops(
    incident: SyntheticIncident,
    alerts: list[AlertSignal],
) -> tuple[RCADiagnosis, RemediationPlan]:
    """Apply static rule-based triage and runbook matching with zero LLM calls."""
    rule_names = {a.rule_name for a in alerts}
    m = incident.metrics
    metric_id = str(m.get("metric_id", ""))
    log_ids = [str(entry.get("log_id", "")) for entry in incident.logs if entry.get("log_id")]
    job_ids = [
        str(entry.get("event_id", "")) for entry in incident.job_events if entry.get("event_id")
    ]
    evidence = [e for e in [metric_id, *log_ids[:2], *job_ids[:1]] if e]

    # Known Rule 1: Transient HTTP 429 / Volume read timeout -> RB-01
    if "task_failure_http_429" in rule_names:
        return (
            RCADiagnosis(
                root_cause_category="transient_infra_throttling",
                component_layer="config/infra",
                summary="Static rule matched HTTP 429 / transient UC Volume read failure.",
                blast_radius="Single failed run; downstream Gold tables not yet updated.",
                evidence_ids=evidence,
            ),
            RemediationPlan(
                action_route="bounded_runbook",
                runbook_id="RB-01",
                target_files=[],
                proposed_change=(
                    "Execute RB-01 (retry_job_new_run_id) with exponential backoff; "
                    "no pipeline code change required."
                ),
                regression_test_idea=None,
                safety_check="Idempotent allowlisted runbook; zero prod code mutation.",
            ),
        )

    # Known Rule 2: Silent merchant volume drop -> upstream escalation
    if "silent_merchant_volume_drop" in rule_names:
        return (
            RCADiagnosis(
                root_cause_category="upstream_silent_drop",
                component_layer="upstream",
                summary=(
                    "Static rule matched job SUCCESS with 0 Gold rows for active merchant; "
                    "upstream producer did not deliver partition files."
                ),
                blast_radius="Missing daily summary rows for affected merchant(s).",
                evidence_ids=evidence,
            ),
            RemediationPlan(
                action_route="upstream_escalation",
                runbook_id=None,
                target_files=[],
                proposed_change=(
                    "Escalate missing merchant partition files to team-partner-feeds; "
                    "make zero pipeline code changes."
                ),
                regression_test_idea=None,
                safety_check="Read-only escalation; no pipeline code modified.",
            ),
        )

    # Known Rule 3: Quarantine rate spike -> RB-02 circuit-breaker + escalate
    if "quarantine_rate_spike" in rule_names:
        return (
            RCADiagnosis(
                root_cause_category="upstream_schema_drift",
                component_layer="upstream",
                summary=(
                    "Static rule matched quarantine rate > 30% with contract violations; "
                    "upstream format drift detected."
                ),
                blast_radius="Elevated rejected rows in quarantine; Silver/Gold protected.",
                evidence_ids=evidence,
            ),
            RemediationPlan(
                action_route="bounded_runbook",
                runbook_id="RB-02",
                target_files=[],
                proposed_change=(
                    "Execute RB-02 (circuit_break_upstream_and_escalate) to pause drifting "
                    "feed and notify team-partner-feeds while keeping strict contract intact."
                ),
                regression_test_idea=None,
                safety_check="Preserves DATA_CONTRACT.md validation; no contract loosening.",
            ),
        )

    # Known Rule 4: Duration SLO breach with volume burst -> temporary throttle runbook only
    # (Static script can throttle via RB-03, but cannot author a tailored sizing config PR.)
    if "job_duration_slo_breach" in rule_names:
        return (
            RCADiagnosis(
                root_cause_category="capacity_throughput_burst",
                component_layer="config/infra",
                summary=(
                    "Static rule matched job duration > 300s under high partition volume."
                ),
                blast_radius="Delayed Gold table availability past SLA.",
                evidence_ids=evidence,
            ),
            RemediationPlan(
                action_route="bounded_runbook",
                runbook_id="RB-03",
                target_files=[],
                proposed_change=(
                    "Execute RB-03 (throttle_partition_batch) and page platform-ops for "
                    "manual capacity config PR."
                ),
                regression_test_idea=None,
                safety_check="Temporary allowlisted throttle; requires human for config PR.",
            ),
        )

    # Novel / Ambiguous Rule 5: Gold total drift (static script cannot read git diff)
    if "gold_total_drift" in rule_names:
        return (
            RCADiagnosis(
                root_cause_category="deploy_logic_regression",
                component_layer="consumption",
                summary=(
                    "Static alert: Gold total_amount drifted > 5%. Cannot correlate git diff "
                    "or pinpoint upstream ingestion vs. consumption root cause automatically."
                ),
                blast_radius="Downstream BI Gold totals are inaccurate.",
                evidence_ids=evidence,
            ),
            RemediationPlan(
                action_route="upstream_escalation",
                runbook_id=None,
                target_files=[],
                proposed_change=(
                    "Page on-call engineer with telemetry dump for manual RCA and fix PR."
                ),
                regression_test_idea=None,
                safety_check="No automated mutation; manual triage required.",
            ),
        )

    # Novel / Ambiguous Rule 6: DBU cost spike (static script cannot inspect DAB diff)
    return (
        RCADiagnosis(
            root_cause_category="deploy_config_cost_regression",
            component_layer="config/infra",
            summary=(
                "Static alert: DBU cost > $4.00/run with flat volume. Cannot inspect "
                "databricks.yml diff to generate targeted revert PR."
            ),
            blast_radius="Elevated cloud spend until manually investigated.",
            evidence_ids=evidence,
        ),
        RemediationPlan(
            action_route="upstream_escalation",
            runbook_id=None,
            target_files=[],
            proposed_change=(
                "Page platform-ops with cost alert for manual config inspection."
            ),
            regression_test_idea=None,
            safety_check="No automated mutation; manual triage required.",
        ),
    )
