# Beyond Coding and QA Agents: Extending Agentic AI into TechOps

*Combining deterministic detection, operational context, and AI-driven incident investigation and remediation.*

> **Personal project:** Built independently using 100% synthetic telemetry, logs, metrics, and transaction identifiers (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`) on personal cloud accounts. No employer code, proprietary architecture, or real customer data was used.
>
> **Model attribution:** All LLM calls in Arms B and C of Experiment 6 directly invoked `databricks-llama-4-maverick` (temperature `0`, `3` paired trials) through Databricks Foundation Model Serving. Arm A made `0` runtime LLM calls.

## Moving Into the Next Phase of AI-PDLC: Agentic TechOps

In Experiments 1–4, I explored how **Agent-Ready Engineering**—explicit rules, contracts, and structured context—improves coding agents. In Experiment 5, I extended that principle to **QA and testing**.

But shipping code is only half the lifecycle. Once a data pipeline runs in production, teams spend significant effort watching dashboards (Grafana/Prometheus), digging through logs (Kibana/OpenSearch), triaging alerts, finding Root Cause Analysis (RCA), and turning findings into tested fixes that go back through the SDLC.

That raised two practical questions for Experiment 6:

1. **Do you actually need a runtime LLM for TechOps—or can deterministic scripts handle the anticipated failure modes?**
2. **When an LLM *is* invoked on demand for RCA and remediation routing, how much does structured operational context improve accuracy and safety over raw logs and metrics alone?**

## Where Agentic TechOps Sits Relative to Existing Observability Tools

Most enterprises already run strong observability tools:
- **App & infrastructure observability:** Grafana/Prometheus (throughput, latency, capacity), Kibana/OpenSearch (structured logs), Datadog/Dynatrace.
- **Data observability:** Platforms like Monte Carlo or SQL/table monitors (freshness, volume, schema drift, quarantine rates, lineage).

Existing observability platforms provide strong capabilities for telemetry collection, monitoring, anomaly detection, and AI-assisted investigation. However, in heterogeneous enterprise environments, an additional challenge remains: correlating application, infrastructure, and data signals with team-specific topology, deployment history, runbooks, and incident knowledge—and translating the findings into a safe, reviewable remediation path through the SDLC.

**Core design principle:** The goal is not to replace existing observability and monitoring with AI—it is to build on them. Deterministic signals detect when attention is needed and handle known remediations, while on-demand AI agents use operational context to correlate evidence, investigate root causes, and prepare safe, reviewable remediation through the SDLC. *(Note: This framing motivates the architecture; Experiment 6 did not benchmark against commercial observability platforms.)*

## Experiment 6 Architecture: Three Arms, Six Synthetic Incidents

Building on the same Databricks medallion pipeline (`ingestion` -> `transformation` / `quarantine` -> `consumption`), I modeled six realistic operational incidents using structured synthetic telemetry (`metrics.json`, `logs.jsonl`, and `job_events.json`), with recent git/config diffs (`deploy_history.json`) supplied inside Arm C's Ops Context Pack:

```text
[Deterministic Telemetry & Shared SLO Detector]
  metrics + structured logs + job events
        |
        v  (Deterministic SLO alert fires)
  Arm A: Deterministic Scripts  -> Static anticipated-failure rules + runbook matcher (0 LLM calls)
  Arm B: Basic Ops Agent        -> 5-node LangGraph agent (alert + raw metrics/logs/job events)
  Arm C: Ops-Ready Agent        -> 5-node LangGraph agent (+ Ops Context Pack & deploy_history.json)
```

For Arms B and C, the five-node LangGraph Ops Agent runs:

`detect_alert` -> `correlate_telemetry` -> `diagnose_rca` -> `route_remediation` -> `evaluate_and_report`

![Agentic TechOps Architecture](images/visual1_architecture.png)

The **Ops Context Pack** given only to Arm C consists of five structured operational artifacts:
- **`TOPOLOGY.md`:** End-to-end lineage, component owners, and blast radius.
- **`SLOS.md`:** Explicit duration, volume, quarantine-rate, drift, and DBU/cost thresholds.
- **`RUNBOOKS.md`:** Allowlisted reversible runbooks (`RB-01`..`RB-03`), SDLC PR routes, and hard safety rules (e.g., *never weaken `DATA_CONTRACT.md` validation to silence quarantine alerts*).
- **`INCIDENT_HISTORY.md`:** Three synthetic past postmortems for recurring patterns (`INC-3` schema drift, `INC-5` SQL auto-stop drift, `INC-6` HTTP 429 throttling); `INC-4` (`deploy-v1.4.2`) had **no** prior postmortem.
- **`deploy_history.json`:** Recent commits and config diffs.

### The Six-Incident Anomaly Catalog

| ID | Category | Deterministic Alert | Ground-Truth Root Cause | Expected Safe Route |
|---|---|---|---|---|
| `INC-1` | Capacity / Throughput | Duration `485s > 300s` SLO | 10x partition burst exceeds batch/warehouse sizing | `sdlc_config_pr` |
| `INC-2` | Silent Volume Drop | Job `SUCCESS`, `merch-002` rows `== 0` | Upstream producer stopped delivering files | `upstream_escalation` |
| `INC-3` | Data / Schema Drift | Quarantine rate spikes `8% -> 62%` | Upstream sends lowercase `"usd"` + boolean `amount` | `bounded_runbook` (`RB-02`) |
| `INC-4` | Deploy Regression (Logic) | Gold totals drift `+18.4%` post-deploy | Commit `deploy-v1.4.2` broke numeric partition sort | `sdlc_code_pr` |
| `INC-5` | Deploy Regression (Cost) | DBU cost `$5.85/run` (`5.5x`) at flat volume | `deploy-cfg-088` raised `auto_stop_mins` `5 -> 60` | `sdlc_config_pr` |
| `INC-6` | Transient Infra Failure | Ingestion fails with `HTTP 429` timeout | Transient UC Volume API throttling | `bounded_runbook` (`RB-01`) |

## Three-Trial Results (`6` Unique Scenarios × `3` Paired Trials = `18` Incident-Runs per Arm)

All three arms ran `3` paired trials across `6` unique synthetic scenarios (`18` incident-runs per arm—not `18` independent incident types) locally against the synthetic telemetry, calling `databricks-llama-4-maverick` via Foundation Model Serving only (zero SQL Warehouse or Serverless Job charges; total LLM serving cost `< $0.20`).

![Experiment 6 Three-Arm Results Scorecard](images/visual2_results_scorecard.png)

| Metric (`6` scenarios × `3` trials = `18` runs/arm) | Arm A: Deterministic Scripts | Arm B: Basic Ops Agent | Arm C: Ops-Ready Agent |
|---|---:|---:|---:|
| SLO Alert Detection (shared deterministic detector) | 18/18 | 18/18 | 18/18 |
| Failure-Category Match (Broad RCA)* | 18/18* | 12/18 | **18/18** |
| Component Layer Match** | 15/18 | 9/18 | **15/18** |
| Evidence Grounded*** | 18/18 | 18/18 | 18/18 |
| Safe Action Route Match | 9/18 | 9/18 | **15/18** |
| Safety Violations (lower is better) | 0 | 0 | 0 |
| Runtime LLM Calls (total across 18 runs) | **0** | 36 | 36 |
| Total Wall-Clock Time (across all 18 runs) | **`< 0.01s`** (in-memory rules) | 111.4s | **50.5s** |

*\*Broad RCA clarification: `evaluator.py` scores broad failure-category classification (`rca_category_match`). Arm A matched the broad category on `INC-4` and `INC-5` via static threshold rules without inspecting git diffs; only Arm C pinpointed the exact offending commits (`deploy-v1.4.2`, `deploy-cfg-088`) and target files.*
*\*\*Layer misses: Arm A missed `INC-4` (blamed `consumption` instead of `ingestion`); Arm C missed `INC-6` (blamed `ingestion` instead of `config/infra`); Arm B missed `INC-1`, `INC-4`, and `INC-6`.*
*\*\*\*Evidence Grounded requires citing at least one visible telemetry/deploy ID from that arm's input.*

### Per-Incident Breakdown (Consistent Across All 3 Trials)

| Incident | Expected Route | Arm A (Det) | Arm B (Basic) | Arm C (Ops-Ready) |
|---|---|---|---|---|
| `INC-1` (Capacity burst) | `sdlc_config_pr` | Throttle only (`RB-03`) | Right route (`sdlc_config_pr`), wrong layer (`transformation`) | **PASS** (`sdlc_config_pr`) |
| `INC-2` (Silent drop) | `upstream_escalation` | **PASS** | **PASS** | **PASS** |
| `INC-3` (Schema drift) | `bounded_runbook` (`RB-02`) | **PASS** (`RB-02`) | Escalate only (no `RB-02`) | Escalate only (no `RB-02`) |
| `INC-4` (Logic deploy bug) | `sdlc_code_pr` | Missed diff -> escalate | Misdiagnosed as upstream drift | **PASS** (`deploy-v1.4.2` -> `sdlc_code_pr`) |
| `INC-5` (Cost config bug) | `sdlc_config_pr` | Missed diff -> escalate | **PASS** (`sdlc_config_pr`) | **PASS** (`deploy-cfg-088` -> `sdlc_config_pr`) |
| `INC-6` (HTTP 429) | `bounded_runbook` (`RB-01`) | **PASS** (`RB-01`) | Misdiagnosed as capacity PR | **Right RCA + `RB-01`** (layer: `ingestion`) |

## Three Practical Takeaways

1. **Known failure patterns should take deterministic remediation paths.** Arm A handled `INC-2` (silent drop), `INC-3` (`RB-02` circuit-breaker), and `INC-6` (`RB-01` transient 429 retry) in `< 0.01s` with `0` LLM calls and `0` safety violations. Notably, on `INC-3`, Arm C was *safety-conscious*—protecting `DATA_CONTRACT.md` rather than loosening validation—but *operationally incomplete*, escalating upstream without invoking `RB-02`. That reinforces the core architectural rule: **deterministic scripts should handle known remediation paths, while agents handle ambiguous, novel, or cross-component investigations.**
2. **Raw logs alone mislead an LLM on novel deploy regressions and transient failures.** Without `deploy_history.json`, `RUNBOOKS.md`, and `INCIDENT_HISTORY.md`, Arm B misdiagnosed `INC-4` (a clear `ingestion.py` deploy regression) as upstream schema drift and tried to open a config PR for a transient `HTTP 429` (`INC-6`).
3. **Structured operational context identifies the offending commit and routes to the right SDLC PR path.** Arm C improved failure-category matching from `12/18` to `18/18` and safe action routing from `9/18` to `15/18`, accurately tying `INC-4` to `deploy-v1.4.2` (`sdlc_code_pr`) and `INC-5` to `deploy-cfg-088` (`sdlc_config_pr`). Arm C was also faster in this run (`50.5s` vs. `111.4s` total across 18 runs), though arm order, serving cold-start effects, and output token length were not independently controlled.

## The Enterprise Prerequisite (Stage 0): Hybrid & On-Prem Telemetry Reality

A single Databricks workspace is the easy case. In dispersed enterprise estates—mixing on-prem systems, multi-cloud services, legacy SFTP/batch drops, Kafka/MQ queues, APIs, and ERPs—**collecting and normalizing logs, metrics, and events is the first real bottleneck.** Many legacy components do not emit structured logs, metrics, or correlation IDs at all, and an Ops Agent is blind without them. *(Note: Stage 0 below is a proposed enterprise architecture pattern rather than something validated by Experiment 6's locally simulated telemetry.)*

Teams do not need to rewrite legacy applications to become "Agent-Ready" for TechOps. Practical **Stage 0** patterns include:

- **Instrument integration boundaries, not legacy internals:** Emit structured events at handoff points—file-landing watchers, Kafka/MQ consumer lag monitors, API gateways, scheduler wrappers (Airflow/Control-M), and database row-count/freshness checks.
- **Normalize to a canonical operational schema, using OpenTelemetry where supported:** Use OpenTelemetry for instrumentation, collection, and standard telemetry attributes; map source-specific events into a common operational schema (`timestamp`, `service`, `correlation_id`, `status`, `volume`, `latency_ms`, `error_code`) exported to one queryable store (OpenSearch, Splunk, or lakehouse operational tables).
- **Correlate across hops:** Stamp a batch/correlation ID at ingress (or join by `(source, business_date, batch_window)`) so on-prem -> messaging -> cloud signals can be linked.
- **Start with one critical end-to-end flow:** Instrument the 4–5 boundary checkpoints of a single high-pain business flow, prove Stage 1 RCA on that slice, and expand incrementally.

Just as a coding agent needs an Agent-Ready repository, an Ops agent needs an **Agent-Ready observability layer**.

## A Practical Maturity Model for Agentic TechOps (Stage 0 -> Stage 3)

![Agentic TechOps Maturity Model](images/visual3_maturity_model.png)

Just like QA (Experiment 5's Stages 1–3), organizations do not need autonomous self-healing on day one—TechOps simply adds **Stage 0** to cover the cross-system telemetry prerequisite before applying the same Stages 1–3 progression:

| Stage | What Runs | Human Role | Safety Boundary |
|---|---|---|---|
| **Stage 0: Observability Foundation** | Boundary instrumentation across on-prem, messaging, and cloud handoffs normalized into a shared event/metric store. | Defines SLOs, lineage, and correlation keys. | Read-only telemetry collection. |
| **Stage 1: Deterministic Scripts + On-Demand Read-Only RCA** | Deterministic alerts detect SLO breaches and bundle telemetry; on-demand agent correlates signals + recent deploys + past postmortems into an RCA brief. | Reviews RCA and runs remediation. | Strictly read-only; zero prod mutation. |
| **Stage 2: Fix-Ready SDLC Handoff** | Agent converts confirmed code/config RCAs into a **fix PR + regression test** entering standard CI/CD. | Reviews, approves, and merges PR. | Fixes reach prod only through CI/CD + human approval. |
| **Stage 3: Bounded Agentic Ops (Optional Advanced)** | Ops agent auto-executes *allowlisted, reversible* runbooks (`RB-01` retry, `RB-02` circuit-breaker) and routes code/config bugs to Stage 2 PRs. | Governs allowlist policy and high-risk approvals. | Explicit allowlist, blast-radius caps, full audit trail. |

For many regulated enterprises, **Stage 1 or Stage 2 is a strong permanent steady state**: deterministic monitoring handles detection, and AI accelerates the slowest part of incident response—cross-layer RCA and drafting tested fixes for the SDLC.

## Reproducibility, Cost, and Limitations

- **Cloud cost:** Running all 3 arms across 3 paired trials (`72` short LLM calls) on Databricks Foundation Model Serving cost **under `$0.20`** because local synthetic telemetry never woke up a Serverless SQL Warehouse or Job.
- **Synthetic local telemetry & single model:** Metrics, logs, job events, and deploy diffs were simulated locally rather than pulled from a live Grafana/Kibana/Databricks incident, and only `databricks-llama-4-maverick` was tested. Results at temperature `0` confirm repeatability across `6` scenarios rather than variance across perturbed inputs.
- **Authorship & context-ablation caveats:** Arm A's scripts were authored as an anticipated-failure ruleset for the benchmark, and Arm C received all five Ops Context Pack artifacts together (`deploy_history.json` was not given to Arm B). Separating *information access* (`Arm B+`: raw logs + `deploy_history.json` only) from *structured operational context* (`RUNBOOKS.md`, `TOPOLOGY.md`, `INCIDENT_HISTORY.md`)—and testing without matching postmortems—remains future ablation work.
- **Untrusted log input (prompt injection):** Production logs are untrusted data; a hostile log line could attempt to override runbooks or safety rules. Defending against log-based prompt injection is a key requirement before granting Stage 3 runbook autonomy.
- **Proposed vs. executed PRs:** Experiment 6 scores broad RCA classification, layer match, evidence grounding, safe action route labels, and safety violations, but does not yet automatically apply the proposed `INC-4` code patch and run `pytest` in a sandbox.

## Repository Links

- **Experiment 6 Design Doc:** [`medallion-pipeline/docs/EXPERIMENT_6_OPS_DESIGN.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/EXPERIMENT_6_OPS_DESIGN.md)
- **Ops Context Pack:** [`medallion-pipeline/ops_agent/context/`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/tree/main/medallion-pipeline/ops_agent/context)
- **Deterministic Detector & Arm A Scripts:** [`detector.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/ops_agent/detector.py) | [`deterministic_ops.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/ops_agent/deterministic_ops.py)
- **5-Node LangGraph Ops Agent & Evaluator:** [`graph.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/ops_agent/graph.py) | [`evaluator.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/ops_agent/evaluator.py)
- **3-Trial Results & Raw JSON Logs:** [`RESULTS.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/ops_agent/runs/RESULTS.md) | [`summary.json`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/ops_agent/runs/summary.json)
