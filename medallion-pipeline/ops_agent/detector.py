"""Deterministic SLO / anomaly alert detector shared across all three arms.

Mirrors Grafana/Prometheus, Kibana/OpenSearch, and data-observability monitors:
100% deterministic, zero LLM calls.
"""

from __future__ import annotations

from ops_agent.schemas import AlertSignal, SyntheticIncident


def detect_alerts(incident: SyntheticIncident) -> list[AlertSignal]:
    """Evaluate deterministic SLO thresholds against synthetic incident telemetry."""
    m = incident.metrics
    alerts: list[AlertSignal] = []

    job_status = (
        incident.job_events[0].get("status", "UNKNOWN")
        if incident.job_events
        else "UNKNOWN"
    )

    # 1. Transient infra / job failure with HTTP 429 or timeout
    if job_status == "FAILED" or int(m.get("task_http_429_errors", 0)) > 0:
        alerts.append(
            AlertSignal(
                alert_id=f"ALT-{incident.incident_id}-429",
                incident_id=incident.incident_id,
                severity="SEV-3",
                rule_name="task_failure_http_429",
                summary=(
                    f"Job status={job_status} with "
                    f"{m.get('task_http_429_errors', 0)} HTTP 429 errors"
                ),
                observed_value=m.get("task_http_429_errors", 0),
                threshold_value=0,
            )
        )

    # 2. Capacity / throughput SLO breach (job duration > 300s)
    duration = float(m.get("job_duration_seconds", 0))
    if duration > 300:
        alerts.append(
            AlertSignal(
                alert_id=f"ALT-{incident.incident_id}-DUR",
                incident_id=incident.incident_id,
                severity="SEV-2",
                rule_name="job_duration_slo_breach",
                summary=f"Job duration {duration:.0f}s exceeded 300s SLO",
                observed_value=duration,
                threshold_value=300,
            )
        )

    # 3. Silent volume drop (job SUCCESS, but an active merchant has 0 rows)
    merchant_vols: dict[str, int] = m.get("merchant_volumes", {})
    if job_status == "SUCCESS":
        zero_merchants = [k for k, v in merchant_vols.items() if int(v) == 0]
        if zero_merchants:
            alerts.append(
                AlertSignal(
                    alert_id=f"ALT-{incident.incident_id}-VOL",
                    incident_id=incident.incident_id,
                    severity="SEV-2",
                    rule_name="silent_merchant_volume_drop",
                    summary=(
                        f"Job succeeded but merchant(s) {zero_merchants} had 0 Gold records"
                    ),
                    observed_value=zero_merchants,
                    threshold_value="> 0 records per active merchant",
                )
            )

    # 4. Data / schema drift (quarantine rate > 30%)
    q_rate = float(m.get("quarantine_rate", 0.0))
    if q_rate > 0.30:
        alerts.append(
            AlertSignal(
                alert_id=f"ALT-{incident.incident_id}-QRATE",
                incident_id=incident.incident_id,
                severity="SEV-2",
                rule_name="quarantine_rate_spike",
                summary=f"Quarantine rate {q_rate * 100:.1f}% exceeded 30% threshold",
                observed_value=q_rate,
                threshold_value=0.30,
            )
        )

    # 5. Gold total drift (> 5%)
    drift_pct = float(m.get("gold_total_drift_pct", 0.0))
    if drift_pct > 5.0:
        alerts.append(
            AlertSignal(
                alert_id=f"ALT-{incident.incident_id}-DRIFT",
                incident_id=incident.incident_id,
                severity="SEV-1",
                rule_name="gold_total_drift",
                summary=f"Gold total_amount drifted {drift_pct:.1f}% (> 5.0% SLO)",
                observed_value=drift_pct,
                threshold_value=5.0,
            )
        )

    # 6. DBU cost spike (> $4.00/run with flat volume < 1.5x baseline)
    dbu_cost = float(m.get("dbu_cost_per_run_usd", 0.0))
    input_rows = float(m.get("input_records", 0))
    baseline_rows = max(float(m.get("baseline_input_records", 1)), 1.0)
    if dbu_cost > 4.0 and (input_rows / baseline_rows) < 1.5:
        alerts.append(
            AlertSignal(
                alert_id=f"ALT-{incident.incident_id}-COST",
                incident_id=incident.incident_id,
                severity="SEV-2",
                rule_name="dbu_cost_spike_flat_volume",
                summary=(
                    f"DBU cost ${dbu_cost:.2f}/run exceeded $4.00 with flat volume "
                    f"({int(input_rows)} rows)"
                ),
                observed_value=dbu_cost,
                threshold_value=4.0,
            )
        )

    return alerts
