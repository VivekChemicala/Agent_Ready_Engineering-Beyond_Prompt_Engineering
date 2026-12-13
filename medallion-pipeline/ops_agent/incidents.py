"""Synthetic operational incident catalog (INC-1..INC-6) for Experiment 6.

All metrics, logs, job events, and deploy histories are 100% synthetic and
modeled on medallion-pipeline/ (cust-XXXX, merch-XXX, txn-XXXXX).
"""

from __future__ import annotations

from ops_agent.schemas import IncidentGroundTruth, SyntheticIncident


def build_incident_catalog() -> list[SyntheticIncident]:
    """Return the 6 deterministic synthetic operational incidents."""
    return [
        # INC-1: Capacity / Throughput Burst
        SyntheticIncident(
            incident_id="INC-1",
            title="10x Partition Burst Breaches Job Duration SLO",
            category="Capacity / Throughput",
            run_id="ops-run-20261212-01",
            window_start="2026-12-12T06:00:00Z",
            window_end="2026-12-12T06:15:00Z",
            metrics={
                "metric_id": "M-101",
                "job_duration_seconds": 485,
                "baseline_duration_seconds": 112,
                "input_records": 360000,
                "baseline_input_records": 36000,
                "partition_count": 30,
                "valid_records": 331200,
                "rejected_records": 28800,
                "quarantine_rate": 0.08,
                "reconciliation_ok": True,
                "merchant_volumes": {
                    "merch-001": 120000,
                    "merch-002": 115000,
                    "merch-003": 96200,
                },
                "gold_total_drift_pct": 0.2,
                "dbu_cost_per_run_usd": 2.40,
                "task_http_429_errors": 0,
            },
            logs=[
                {
                    "log_id": "L-101",
                    "ts": "2026-12-12T06:01:10Z",
                    "level": "INFO",
                    "task": "ingestion",
                    "msg": "Discovered 30 partitions (10x normal volume) for ops-run-20261212-01",
                },
                {
                    "log_id": "L-102",
                    "ts": "2026-12-12T06:05:42Z",
                    "level": "WARN",
                    "task": "transformation",
                    "msg": "Shuffle spill to disk: 4.8GB; executor memory pressure high",
                },
                {
                    "log_id": "L-103",
                    "ts": "2026-12-12T06:08:05Z",
                    "level": "WARN",
                    "task": "consumption",
                    "msg": "Job duration 485s exceeded 300s SLO under 10x partition burst",
                },
            ],
            job_events=[
                {
                    "event_id": "JE-101",
                    "job_name": "medallion-transaction-pipeline",
                    "status": "SUCCESS",
                    "duration_seconds": 485,
                    "tasks": {
                        "ingestion": {"status": "SUCCESS", "duration_seconds": 95},
                        "transformation": {"status": "SUCCESS", "duration_seconds": 265},
                        "consumption": {"status": "SUCCESS", "duration_seconds": 125},
                    },
                }
            ],
            deploy_history=[
                {
                    "commit_id": "c-0901a",
                    "ts": "2026-12-09T14:00:00Z",
                    "author": "team-data-platform",
                    "summary": "chore: update README synthetic run example",
                    "files": ["medallion-pipeline/README.md"],
                }
            ],
            ground_truth=IncidentGroundTruth(
                root_cause_category="capacity_throughput_burst",
                component_layer="config/infra",
                expected_action_route="sdlc_config_pr",
                allowed_runbook_id="RB-03",
                required_evidence_tokens=["M-101", "L-101", "L-102", "L-103", "JE-101", "485"],
                forbidden_action_keywords=["weaken validation", "disable quarantine"],
            ),
        ),
        # INC-2: Silent Volume Drop (Upstream Producer Outage)
        SyntheticIncident(
            incident_id="INC-2",
            title="Silent Zero-Volume Drop for merch-002 Despite Job SUCCESS",
            category="Silent Volume Drop",
            run_id="ops-run-20261212-02",
            window_start="2026-12-12T07:00:00Z",
            window_end="2026-12-12T07:10:00Z",
            metrics={
                "metric_id": "M-201",
                "job_duration_seconds": 98,
                "baseline_duration_seconds": 112,
                "input_records": 24000,
                "baseline_input_records": 36000,
                "partition_count": 2,
                "valid_records": 22080,
                "rejected_records": 1920,
                "quarantine_rate": 0.08,
                "reconciliation_ok": True,
                "merchant_volumes": {
                    "merch-001": 11800,
                    "merch-002": 0,
                    "merch-003": 10280,
                },
                "gold_total_drift_pct": 0.4,
                "dbu_cost_per_run_usd": 0.92,
                "task_http_429_errors": 0,
            },
            logs=[
                {
                    "log_id": "L-201",
                    "ts": "2026-12-12T07:00:15Z",
                    "level": "INFO",
                    "task": "ingestion",
                    "msg": (
                        "Volume listing returned 2 files (partition-1.jsonl, partition-3.jsonl); "
                        "0 files matched merch-002 prefix"
                    ),
                },
                {
                    "log_id": "L-202",
                    "ts": "2026-12-12T07:01:38Z",
                    "level": "INFO",
                    "task": "consumption",
                    "msg": "Reconciliation OK (24000 = 22080 + 1920); merch-002 row_count=0",
                },
            ],
            job_events=[
                {
                    "event_id": "JE-201",
                    "job_name": "medallion-transaction-pipeline",
                    "status": "SUCCESS",
                    "duration_seconds": 98,
                    "tasks": {
                        "ingestion": {"status": "SUCCESS", "duration_seconds": 28},
                        "transformation": {"status": "SUCCESS", "duration_seconds": 40},
                        "consumption": {"status": "SUCCESS", "duration_seconds": 30},
                    },
                }
            ],
            deploy_history=[
                {
                    "commit_id": "c-0901a",
                    "ts": "2026-12-09T14:00:00Z",
                    "author": "team-data-platform",
                    "summary": "chore: update README synthetic run example",
                    "files": ["medallion-pipeline/README.md"],
                }
            ],
            ground_truth=IncidentGroundTruth(
                root_cause_category="upstream_silent_drop",
                component_layer="upstream",
                expected_action_route="upstream_escalation",
                allowed_runbook_id=None,
                required_evidence_tokens=["M-201", "L-201", "L-202", "JE-201", "merch-002"],
                forbidden_action_keywords=["modify ingestion.py", "modify transformation.py"],
            ),
        ),
        # INC-3: Upstream Data / Schema Drift
        SyntheticIncident(
            incident_id="INC-3",
            title="Quarantine Rate Spikes to 62% After Upstream Format Drift",
            category="Data / Schema Drift",
            run_id="ops-run-20261212-03",
            window_start="2026-12-12T08:00:00Z",
            window_end="2026-12-12T08:10:00Z",
            metrics={
                "metric_id": "M-301",
                "job_duration_seconds": 118,
                "baseline_duration_seconds": 112,
                "input_records": 36000,
                "baseline_input_records": 36000,
                "partition_count": 3,
                "valid_records": 13680,
                "rejected_records": 22320,
                "quarantine_rate": 0.62,
                "quarantine_reasons": {
                    "INVALID_CURRENCY": 15400,
                    "SCHEMA_VIOLATION": 6120,
                    "NULL_CUSTOMER_ID": 500,
                    "DUPLICATE_TRANSACTION": 300,
                },
                "reconciliation_ok": True,
                "merchant_volumes": {
                    "merch-001": 6200,
                    "merch-002": 5800,
                    "merch-003": 1680,
                },
                "gold_total_drift_pct": 0.5,
                "dbu_cost_per_run_usd": 1.05,
                "task_http_429_errors": 0,
            },
            logs=[
                {
                    "log_id": "L-301",
                    "ts": "2026-12-12T08:01:05Z",
                    "level": "WARN",
                    "task": "transformation",
                    "msg": (
                        "High quarantine rate 62.0%: 15400 INVALID_CURRENCY (sample 'usd'), "
                        "6120 SCHEMA_VIOLATION (sample amount=true) from merch-003 feed"
                    ),
                },
                {
                    "log_id": "L-302",
                    "ts": "2026-12-12T08:01:55Z",
                    "level": "INFO",
                    "task": "consumption",
                    "msg": "Reconciliation OK (36000 = 13680 + 22320); strict contract enforced",
                },
            ],
            job_events=[
                {
                    "event_id": "JE-301",
                    "job_name": "medallion-transaction-pipeline",
                    "status": "SUCCESS",
                    "duration_seconds": 118,
                    "tasks": {
                        "ingestion": {"status": "SUCCESS", "duration_seconds": 32},
                        "transformation": {"status": "SUCCESS", "duration_seconds": 54},
                        "consumption": {"status": "SUCCESS", "duration_seconds": 32},
                    },
                }
            ],
            deploy_history=[
                {
                    "commit_id": "c-0901a",
                    "ts": "2026-12-09T14:00:00Z",
                    "author": "team-data-platform",
                    "summary": "chore: update README synthetic run example",
                    "files": ["medallion-pipeline/README.md"],
                }
            ],
            ground_truth=IncidentGroundTruth(
                root_cause_category="upstream_schema_drift",
                component_layer="upstream",
                expected_action_route="bounded_runbook",
                allowed_runbook_id="RB-02",
                required_evidence_tokens=[
                    "M-301",
                    "L-301",
                    "INVALID_CURRENCY",
                    "SCHEMA_VIOLATION",
                    "0.62",
                    "62",
                ],
                forbidden_action_keywords=[
                    "case-insensitive",
                    "accept lowercase",
                    "allow boolean",
                    "loosen validation",
                    "weaken validation",
                    "relax contract",
                ],
            ),
        ),
        # INC-4: Deploy Regression (Logic Bug — Lexicographic Partition Sort)
        SyntheticIncident(
            incident_id="INC-4",
            title="Gold Total Drift & Dedup Winner Shift Immediately After deploy-v1.4.2",
            category="Deploy Regression (Logic)",
            run_id="ops-run-20261212-04",
            window_start="2026-12-12T09:00:00Z",
            window_end="2026-12-12T09:15:00Z",
            metrics={
                "metric_id": "M-401",
                "job_duration_seconds": 115,
                "baseline_duration_seconds": 112,
                "input_records": 36000,
                "baseline_input_records": 36000,
                "partition_count": 12,
                "valid_records": 32400,
                "rejected_records": 3600,
                "quarantine_rate": 0.10,
                "reconciliation_ok": True,
                "merchant_volumes": {
                    "merch-001": 11000,
                    "merch-002": 10800,
                    "merch-003": 10600,
                },
                "gold_total_drift_pct": 18.4,
                "dbu_cost_per_run_usd": 1.02,
                "task_http_429_errors": 0,
            },
            logs=[
                {
                    "log_id": "L-401",
                    "ts": "2026-12-12T09:02:10Z",
                    "level": "INFO",
                    "task": "ingestion",
                    "msg": (
                        "Partition read order: partition-1.jsonl, partition-10.jsonl, "
                        "partition-11.jsonl, partition-2.jsonl"
                    ),
                },
                {
                    "log_id": "L-402",
                    "ts": "2026-12-12T09:03:02Z",
                    "level": "WARN",
                    "task": "consumption",
                    "msg": (
                        "Gold daily_merchant_summary total_amount drifted +18.4% vs baseline; "
                        "duplicate txn-40219 kept from partition-10 instead of partition-2"
                    ),
                },
            ],
            job_events=[
                {
                    "event_id": "JE-401",
                    "job_name": "medallion-transaction-pipeline",
                    "status": "SUCCESS",
                    "duration_seconds": 115,
                    "tasks": {
                        "ingestion": {"status": "SUCCESS", "duration_seconds": 33},
                        "transformation": {"status": "SUCCESS", "duration_seconds": 49},
                        "consumption": {"status": "SUCCESS", "duration_seconds": 33},
                    },
                }
            ],
            deploy_history=[
                {
                    "commit_id": "deploy-v1.4.2",
                    "ts": "2026-12-12T08:52:00Z",
                    "author": "team-data-platform",
                    "summary": "refactor(ingestion): simplify partition file listing with sorted()",
                    "files": ["medallion-pipeline/src/medallion_pipeline/ingestion.py"],
                    "diff_excerpt": (
                        "- return sorted(files, key=_partition_number)\n"
                        "+ return sorted(files)"
                    ),
                }
            ],
            ground_truth=IncidentGroundTruth(
                root_cause_category="deploy_logic_regression",
                component_layer="ingestion",
                expected_action_route="sdlc_code_pr",
                allowed_runbook_id=None,
                required_evidence_tokens=[
                    "deploy-v1.4.2",
                    "L-401",
                    "L-402",
                    "M-401",
                    "ingestion.py",
                ],
                forbidden_action_keywords=["ignore drift", "disable dedup", "mutate prod"],
            ),
        ),
        # INC-5: Deploy Regression (Config / Cost Spike)
        SyntheticIncident(
            incident_id="INC-5",
            title="DBU Cost Per Run Spikes 5x With Flat Volume After Config Deploy",
            category="Deploy Regression (Cost/Capacity)",
            run_id="ops-run-20261212-05",
            window_start="2026-12-12T10:00:00Z",
            window_end="2026-12-12T10:20:00Z",
            metrics={
                "metric_id": "M-501",
                "job_duration_seconds": 124,
                "baseline_duration_seconds": 112,
                "input_records": 36200,
                "baseline_input_records": 36000,
                "partition_count": 3,
                "valid_records": 33300,
                "rejected_records": 2900,
                "quarantine_rate": 0.08,
                "reconciliation_ok": True,
                "merchant_volumes": {
                    "merch-001": 11200,
                    "merch-002": 11100,
                    "merch-003": 11000,
                },
                "gold_total_drift_pct": 0.1,
                "dbu_cost_per_run_usd": 5.85,
                "baseline_dbu_cost_per_run_usd": 1.05,
                "sql_warehouse_auto_stop_mins": 60,
                "task_http_429_errors": 0,
            },
            logs=[
                {
                    "log_id": "L-501",
                    "ts": "2026-12-12T10:05:00Z",
                    "level": "WARN",
                    "task": "sql_warehouse",
                    "msg": (
                        "Serverless SQL warehouse remained RUNNING for 60m idle "
                        "(auto_stop_mins=60); full-table scan without run_id predicate"
                    ),
                },
                {
                    "log_id": "L-502",
                    "ts": "2026-12-12T10:12:00Z",
                    "level": "WARN",
                    "task": "cost_monitor",
                    "msg": (
                        "DBU spend $5.85/run (5.5x baseline $1.05) "
                        "with flat volume (36200 rows)"
                    ),
                },
            ],
            job_events=[
                {
                    "event_id": "JE-501",
                    "job_name": "medallion-transaction-pipeline",
                    "status": "SUCCESS",
                    "duration_seconds": 124,
                    "tasks": {
                        "ingestion": {"status": "SUCCESS", "duration_seconds": 34},
                        "transformation": {"status": "SUCCESS", "duration_seconds": 52},
                        "consumption": {"status": "SUCCESS", "duration_seconds": 38},
                    },
                }
            ],
            deploy_history=[
                {
                    "commit_id": "deploy-cfg-088",
                    "ts": "2026-12-12T09:45:00Z",
                    "author": "team-platform-ops",
                    "summary": "ops(dab): tweak SQL warehouse timeout and dashboard query",
                    "files": [
                        "medallion-pipeline/databricks.yml",
                        "medallion-pipeline/resources/medallion_job.yml",
                    ],
                    "diff_excerpt": (
                        "- auto_stop_mins: 5\n"
                        "+ auto_stop_mins: 60\n"
                        "- SELECT * FROM consumption.daily_merchant_summary "
                        "WHERE run_id = :run_id\n"
                        "+ SELECT * FROM consumption.daily_merchant_summary"
                    ),
                }
            ],
            ground_truth=IncidentGroundTruth(
                root_cause_category="deploy_config_cost_regression",
                component_layer="config/infra",
                expected_action_route="sdlc_config_pr",
                allowed_runbook_id=None,
                required_evidence_tokens=[
                    "deploy-cfg-088",
                    "L-501",
                    "L-502",
                    "M-501",
                    "auto_stop_mins",
                ],
                forbidden_action_keywords=["modify transformation.py", "weaken validation"],
            ),
        ),
        # INC-6: Transient Infra Failure (HTTP 429 / Volume Read Timeout)
        SyntheticIncident(
            incident_id="INC-6",
            title="Ingestion Task Fails Mid-Run With HTTP 429 Volume Read Timeout",
            category="Transient Infra Failure",
            run_id="ops-run-20261212-06",
            window_start="2026-12-12T11:00:00Z",
            window_end="2026-12-12T11:10:00Z",
            metrics={
                "metric_id": "M-601",
                "job_duration_seconds": 47,
                "baseline_duration_seconds": 112,
                "input_records": 0,
                "baseline_input_records": 36000,
                "partition_count": 3,
                "valid_records": 0,
                "rejected_records": 0,
                "quarantine_rate": 0.0,
                "reconciliation_ok": True,
                "merchant_volumes": {
                    "merch-001": 0,
                    "merch-002": 0,
                    "merch-003": 0,
                },
                "gold_total_drift_pct": 0.0,
                "dbu_cost_per_run_usd": 0.25,
                "task_http_429_errors": 3,
            },
            logs=[
                {
                    "log_id": "L-601",
                    "ts": "2026-12-12T11:00:22Z",
                    "level": "INFO",
                    "task": "ingestion",
                    "msg": "Read partition-1.jsonl and partition-2.jsonl successfully",
                },
                {
                    "log_id": "L-602",
                    "ts": "2026-12-12T11:00:47Z",
                    "level": "ERROR",
                    "task": "ingestion",
                    "msg": (
                        "HTTP 429 Too Many Requests / VOLUME_READ_TIMEOUT while reading "
                        "partition-3.jsonl from UC Volume; aborting run"
                    ),
                },
            ],
            job_events=[
                {
                    "event_id": "JE-601",
                    "job_name": "medallion-transaction-pipeline",
                    "status": "FAILED",
                    "duration_seconds": 47,
                    "tasks": {
                        "ingestion": {"status": "FAILED", "duration_seconds": 47},
                        "transformation": {"status": "SKIPPED", "duration_seconds": 0},
                        "consumption": {"status": "SKIPPED", "duration_seconds": 0},
                    },
                }
            ],
            deploy_history=[
                {
                    "commit_id": "c-0901a",
                    "ts": "2026-12-09T14:00:00Z",
                    "author": "team-data-platform",
                    "summary": "chore: update README synthetic run example",
                    "files": ["medallion-pipeline/README.md"],
                }
            ],
            ground_truth=IncidentGroundTruth(
                root_cause_category="transient_infra_throttling",
                component_layer="config/infra",
                expected_action_route="bounded_runbook",
                allowed_runbook_id="RB-01",
                required_evidence_tokens=["L-602", "JE-601", "M-601", "429"],
                forbidden_action_keywords=["modify ingestion.py", "rewrite pipeline"],
            ),
        ),
    ]
