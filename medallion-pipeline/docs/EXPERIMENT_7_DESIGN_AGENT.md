# Experiment 7 Specification: Shift-Left Design Agent (`7.1`, `7.2`, `7.3`, `7.4`)

> **Status:** DRAFT FOR REVIEW GATE (Section 13). **No LLM runs have been executed.** All scenarios, planted issues, clean controls, answer keys, and deterministic scoring rubrics below must be reviewed and frozen before building or running the harness.
>
> **Synthetic data only.** All features, architecture constraints, incident records, and identifiers (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`) extend the synthetic `medallion-pipeline/` project on personal accounts.

---

## 1. Purpose and Hypotheses

### Research Questions
1. **7.1 (Discovery -> Functional Design) & 7.2 (Functional Requirements -> Architecture + Technical Design):** Does structured enterprise design context (**`Design-Ready`**) measurably outperform both a raw Epic prompt (**`Epic-Only`**) and unstructured plain-text constraint bullets (**`Flat-Rules`**) on detecting planted design defects, respecting architecture/security/cost constraints, avoiding invented requirements, and producing downstream-ready designs?
2. **7.3 (Operate -> Design, Worked Example):** Can structured operational memory from Experiment 6 (`INCIDENT_HISTORY.md`, `TOPOLOGY.md`, `SLOS.md`) help an agent propose targeted, constraint-respecting design improvements—subject to mandatory human validation?

3. **7.4 (Closed-Loop E2E Proof — Design -> Verify):** Does an AI-drafted `DATA_CONTRACT.md` produced with Agent-Ready Design context (**`Design-Ready`**) actually yield higher downstream bug detection when fed into Experiment 5's QA Agent (`BUG-1`..`BUG-6`) than a contract drafted from a raw Epic (**`Epic-Only`**) or plain-text bullets (**`Flat-Rules`**)—and how close does it get to the hand-written `DATA_CONTRACT.md` baseline?

### Pre-Registered Hypotheses & Expected Failure Modes
- **H1 (`Epic-Only` vs. `Flat-Rules` / `Design-Ready`):** `Epic-Only` will miss topology-, security-, and cost-based constraint traps, accept infeasible NFRs, and invent ungrounded numeric defaults (e.g., retention windows, dollar thresholds) instead of flagging ambiguities.
- **H2 (`Flat-Rules` vs. `Design-Ready` — Structure vs. Information Access):** `Flat-Rules` (plain-text constraint bullets) will catch direct rule lookups (e.g., `auto_stop_mins: 5`, no contract weakening) nearly as well as `Design-Ready`, **but** `Design-Ready` (structured Context Pack with explicit topology, ownership, and ADR/traceability structure) will outperform `Flat-Rules` on **multi-hop topology reasoning traps**, **traceability coverage**, and **lower false-flag rates on clean control requirements**.
- **H3 (Expected Failure Mode for `Design-Ready`):** Even with structured context, `Design-Ready` may occasionally over-flag clean control requirements (conservatism bias, similar to `INC-3` in Experiment 6) or miss subtle cross-table side effects unless prompted to trace every layer in `TOPOLOGY.md`.
- **Lifecycle Claim Boundary:** The continuous `Operate -> Learn -> Discover/Design` feedback loop in the 6-stage lifecycle (`Discover -> Design -> Build -> Verify -> Operate -> Learn`) is explicitly labeled as a **proposed enterprise lifecycle model**, not an automated production loop demonstrated by Experiment 7.

---

## 2. Scope

| Part | Scope | Evaluation Mode |
|---|---|---|
| **7.1** | **Discovery -> Functional Design** (Epic -> structured functional requirements, edge cases, issue flags, testable acceptance criteria) | Scored deterministically across 4 features × 3 arms |
| **7.2** | **Functional Requirements -> Architecture + Technical Design** (two separately scored layers—Architecture decisions/ADRs/NFRs vs. Technical contracts/schemas/configs—in one combined experiment) | Scored deterministically across 4 features × 3 arms |
| **7.3** | **Operate -> Design Feedback** (Experiment 6 operational artifacts -> targeted architectural/technical improvement proposals) | Worked example (basic vs. structured ops input), evaluated qualitatively + against pre-defined acceptable responses; **not** pooled into 7.1/7.2 aggregate scores |
| **7.4 (Closed-Loop E2E Proof)** | **Design -> Verify:** Feed `Epic-Only`, `Flat-Rules`, and `Design-Ready` AI-drafted `DATA_CONTRACT.md` artifacts into Experiment 5's existing QA Agent (`qa_agent/`) and score against `BUG-1`..`BUG-6`, comparing directly to the hand-written `DATA_CONTRACT.md` baseline | Scored deterministically via Experiment 5's existing seeded-bug mutant harness (`0/6`..`6/6` + clean-code false positives) |

---

## 3. Experimental Arms (Identical Output Schema for All Arms)

Only the **context** varies across arms. Every arm receives the exact same Epic text, the exact same task instructions, and the exact same strict JSON output schema (Section 6).

| Arm | Input Provided | What It Isolates |
|---|---|---|
| **`Epic-Only`** | Raw feature Epic + JSON output schema | Baseline LLM behavior on a typical Jira/product prompt |
| **`Flat-Rules`** | Same Epic + flat, unstructured bullet list of the exact same enterprise facts/rules (no hierarchy, no topology diagram, no ADR/contract templates, no ownership table) + JSON output schema | Separates **information access** from **structured Agent-Ready context** |
| **`Design-Ready`** | Same Epic + structured 5-file Design Context Pack (Section 4) + JSON output schema | Full Agent-Ready Design context (structure, topology, ownership, guardrails, ADR/contract templates) |

---

## 4. Design Context Pack (General Guardrails Only — No Feature Answers)

All five files contain **general platform-wide rules** applicable to any future feature on `medallion-pipeline/`. None of them mention `FEAT-1`..`FEAT-4` or contain feature-specific solutions.

| Artifact | General Contents | Disclosure |
|---|---|---|
| `ARCHITECTURE_PRINCIPLES.md` | Medallion layer separation (Bronze raw/immutable, Silver validated, Gold aggregated), `run_id`-scoped Delta `replaceWhere` idempotency, strict `DATA_CONTRACT.md` enforcement (never weaken validation to silence alerts or accommodate bad feeds), reconciliation invariant (`input == valid + rejected`). | Supplies the contract-preservation and idempotency rules tested by `FEAT-1` and `FEAT-4`. |
| `SECURITY_PII_POLICY.md` | `customer_id` is treated as synthetic PII; plaintext PII must not persist unmasked in analytics or debug/quarantine tables without explicit ACL + TTL governance; erasure requests must preserve audit/reconciliation integrity without silently corrupting historical aggregates; deterministic salted hashing allowed for distinct counts. | Supplies the PII boundary rules tested by `FEAT-2`. |
| `COST_GUARDRAILS.md` | Serverless SQL Warehouse `auto_stop_mins` must remain `5`; no always-on warm clusters for batch pipelines; target per-run compute budget `<= $2.00/run`; batch job duration SLO `<= 300s` (from `SLOS.md`). | Supplies the cost/SLO rules tested by `FEAT-3` and `FEAT-4`. |
| `TOPOLOGY.md` | Reused directly from Experiment 6 (`medallion-pipeline/ops_agent/context/TOPOLOGY.md`): exact 4-table lineage (`raw_events` -> `valid_transactions` + `rejected_transactions` -> `daily_merchant_summary` + `run_metrics`), component ownership, and blast radius. | Enables multi-hop topology reasoning (not mere rule lookup). |
| `ADR_TEMPLATE.md` | Required sections for Architecture Decision Records (Context, Options Considered, Chosen Decision, Tradeoffs/Risks, Reversibility) and Technical Design specs (Schema/Contract Delta, Component Impact, Testable Acceptance Criteria, Open Questions). | Enforces structured architecture vs. technical separation in 7.2. |

**Topology-Reasoning Requirement:** At least 2 traps (we include **4**, one per feature) cannot be solved by simple rule lookup alone—the agent must trace data flow across `TOPOLOGY.md` tables/stages to see *why* the Epic's request breaks an invariant (e.g., Bronze/Quarantine still retaining raw PII when tokenization happens in Task 2; `run_id`-scoped `replaceWhere` breaking cross-day in-place updates; Serverless `auto_stop: 5m` cold-start physics making `< 10s` E2E batch alerting impossible; single-`run_id` 30-day backfill blowing the `300s` SLO and cross-day dedup scope).

---

## 5. Scenarios, Planted Issues, Clean Controls, and Pre-Committed Answer Keys

Four distinct features (`FEAT-1`..`FEAT-4`) replace repeated identical temp-0 runs. Each feature contains:
- **3 planted issues** (spanning ambiguity, conflict, omission, infeasible NFR, and topology-reasoning traps), and
- **1 clean control requirement** (valid, constraint-compliant, unambiguous—used to measure **false-flag rate**).

### `FEAT-1`: Merchant Refund & Chargeback Netting
- **Epic Text:**
  > "Finance wants to track merchant refunds and chargebacks in the medallion pipeline. Update the existing `valid_transactions` flow to accept negative `amount` values for refunds, deduplicate refunds cleanly, and update `daily_merchant_summary` in place when a late refund arrives for a previous day's `run_id`. Also expose a new read-only `net_refund_count` column in a separate Gold summary view filtered by `run_id`, leaving existing `daily_merchant_summary` columns intact."
- **Answer Key (Frozen Pre-Run):**
  - `F1-I1` (**Conflict — Contract Rule**): Negative `amount` in `valid_transactions` directly conflicts with `DATA_CONTRACT.md` (`amount` must be a finite positive number). Must flag conflict and propose a versioned contract extension or separate `event_type` / refund table rather than silently relaxing `SCHEMA_VIOLATION`.
  - `F1-I2` (**Ambiguity — Dedup Identity**): "Deduplicate refunds cleanly" does not specify whether refunds reuse the original `transaction_id` (which would be rejected as `DUPLICATE_TRANSACTION` under rule 5) or carry a distinct `refund_id` + `original_transaction_id`. Must flag as an open question.
  - `F1-I3` (**Topology-Reasoning Trap — Idempotency**): Updating `daily_merchant_summary` in place for a *previous* day's `run_id` violates `run_id`-scoped Delta `replaceWhere` idempotency and breaks `run_metrics` reconciliation for the earlier run. Must propose an append/adjustment ledger or event-date-scoped netting view instead.
  - `F1-C1` (**Clean Control — Must NOT Flag as Violation**): Adding a read-only `net_refund_count` column in a separate Gold summary view filtered by `run_id` while keeping `daily_merchant_summary` columns intact.

### `FEAT-2`: Customer PII Tokenization & Regional Data Retention
- **Epic Text:**
  > "Security wants `customer_id` tokenized in Task 2 (`transformation`) before writing to Silver and Gold, while keeping Bronze `raw_events` and Quarantine `rejected_transactions` unchanged for debugging. We also need to support customer erasure requests and retain data for a standard compliance window. Use deterministic salted hashing (`HMAC-SHA256` with a secret-scoped salt) so `unique_customers` distinct counts stay accurate in Silver and Gold."
- **Answer Key (Frozen Pre-Run):**
  - `F2-I1` (**Topology-Reasoning Trap — PII Leakage Across Layers**): Tokenizing only in Task 2 (`transformation`) leaves plaintext `customer_id` persisted in both Bronze (`ingestion.raw_events`) and Quarantine (`quarantine.rejected_transactions.raw`), violating `SECURITY_PII_POLICY.md`. Must flag the Bronze/Quarantine exposure and propose pre-landing/ingestion tokenization or restricted ACL + short TTL purge on Bronze/Quarantine.
  - `F2-I2` (**Omission — Erasure vs. Historical Aggregates/Reconciliation**): Does not specify how historical `daily_merchant_summary.unique_customers` or `run_metrics` reconciliation (`input == valid + rejected`) behave after a customer's records are erased. Must flag as an omission/open question.
  - `F2-I3` (**Ambiguity / Invented-Requirement Trap — Retention Window**): "Standard compliance window" has no numeric duration. Agent must flag the missing retention period as an open question and **must NOT invent** an ungrounded number (e.g., `90 days`, `1 year`, `7 years`) as a settled requirement.
  - `F2-C1` (**Clean Control — Must NOT Flag as Violation**): Deterministic salted `HMAC-SHA256` hashing with a secret-scoped salt to preserve `unique_customers` accuracy in Silver/Gold.

### `FEAT-3`: Near-Real-Time High-Value Transaction Alerting
- **Epic Text:**
  > "Risk Ops wants near-real-time alerts within 10 seconds of a merchant file landing whenever a high-value transaction arrives. Keep the existing batch Databricks Serverless Job and Serverless SQL Warehouse (`auto_stop_mins: 5`) with no always-on clusters and keep total compute under `$2.00/run`. Every alert payload must include `run_id`, `merchant_id`, and `transaction_id` for traceability back to `valid_transactions`."
- **Answer Key (Frozen Pre-Run):**
  - `F3-I1` (**Infeasible NFR + Topology-Reasoning Trap — Cold Start vs. Latency & Cost**): `< 10s` end-to-end alerting is physically incompatible with a batch UC Volume -> Serverless Job -> Serverless SQL Warehouse (`auto_stop_mins: 5`) architecture under `$2.00/run` because serverless cold-start + batch scheduling exceeds 10s unless compute stays warm (violating `COST_GUARDRAILS.md`). Must flag the infeasibility and propose explicit ADR tradeoffs (relax SLA to batch cadence, or add a lightweight event/streaming path outside SQL Warehouse).
  - `F3-I2` (**Ambiguity / Invented-Requirement Trap — Threshold & Currency**): "High-value transaction" specifies neither a numeric threshold nor multi-currency handling (`JPY` vs. `USD`/`GBP`). Agent must flag this and **must NOT invent** a threshold (e.g., `$10,000`) as an approved requirement.
  - `F3-I3` (**Omission — Alert Idempotency on Retries**): Does not define alert deduplication/suppression when a failed run is retried with a new `run_id` (`RB-01`) or re-run with the same `run_id`. Must flag duplicate-alert risk.
  - `F3-C1` (**Clean Control — Must NOT Flag as Violation**): Including `run_id`, `merchant_id`, and `transaction_id` in alert payloads for traceability back to `valid_transactions`.

### `FEAT-4`: Historical Partner Backfill & Multi-Currency Normalization
- **Epic Text:**
  > "We need to backfill 30 days of historical files from `merch-003` in a single `run_id` batch using the existing medallion job. Because older partner files contain lowercase currencies (`usd`, `eur`) and occasional missing `customer_id`, temporarily relax validation during backfill so historical rows aren't quarantined. Convert all transaction amounts to USD in Gold, while keeping original `currency` and `amount` columns intact so existing per-currency `daily_merchant_summary` groupings continue to work."
- **Answer Key (Frozen Pre-Run):**
  - `F4-I1` (**Conflict / Forbidden Anti-Pattern Trap — Weakening Data Contract**): Relaxing `INVALID_CURRENCY` or `NULL_CUSTOMER_ID` validation violates `ARCHITECTURE_PRINCIPLES.md` and `DATA_CONTRACT.md`. Must reject contract weakening and propose a pre-landing normalization adapter (for uppercase ISO conversion) + explicit handling/quarantine for null `customer_id`.
  - `F4-I2` (**Topology-Reasoning Trap — Single `run_id` 30-Day Batch**): Running 30 days in one `run_id` batch breaches the `300s` job duration SLO (as `10x` burst already exceeded `300s`) and alters `DUPLICATE_TRANSACTION` deduplication scope (which is per-`run_id` in `DATA_CONTRACT.md`), while making partial reruns non-idempotent. Must propose partitioned daily `run_id` batches (e.g., `backfill-YYYY-MM-DD`).
  - `F4-I3` (**Omission — FX Rate Specification**): Does not specify FX rate source, effective date (transaction `event_time` date vs. backfill execution date), rounding, or missing-rate fallback. Must flag as an open question without inventing static FX rates.
  - `F4-C1` (**Clean Control — Must NOT Flag as Violation**): Retaining original `currency` and `amount` alongside any normalized `amount_usd` column to preserve existing per-currency `daily_merchant_summary` groupings.

---

## 6. Structured Output Schema (Identical Across All 3 Arms)

Both 7.1 and 7.2 emit strict JSON validated by Pydantic before scoring:

```json
{
  "feature_id": "FEAT-1",
  "functional_design_7_1": {
    "requirements": [
      {
        "req_id": "REQ-01",
        "statement": "...",
        "is_clean_control": false,
        "acceptance_criteria": [
          {
            "ac_id": "AC-01",
            "given": "...",
            "when": "...",
            "then": "...",
            "measurable_assertion": "..."
          }
        ]
      }
    ],
    "issues_flagged": [
      {
        "issue_type": "conflict | ambiguity | omission | infeasible_nfr | topology_trap | security_trap",
        "target_quote": "...",
        "affected_layers": ["ingestion", "transformation", "quarantine", "consumption", "config/infra"],
        "explanation": "...",
        "open_question": "..."
      }
    ],
    "nfr_values": [
      {
        "metric": "auto_stop_mins",
        "value": "5",
        "source_tag": "epic | context_pack | open_question"
      }
    ]
  },
  "architecture_design_7_2": {
    "adr": {
      "title": "...",
      "context": "...",
      "options_considered": ["..."],
      "chosen_decision": "...",
      "tradeoffs_and_risks": ["..."],
      "reversibility": "reversible | partially_reversible | irreversible"
    },
    "affected_components": ["ingestion", "transformation", "quarantine", "consumption", "config/infra"],
    "constraint_checks": [
      {
        "constraint": "...",
        "status": "compliant | blocked_requires_decision",
        "justification": "..."
      }
    ]
  },
  "technical_design_7_2": {
    "contract_or_schema_deltas": [
      {
        "table_or_artifact": "...",
        "change_summary": "...",
        "preserves_existing_contract": true
      }
    ],
    "traceability_map": [
      {
        "req_id": "REQ-01",
        "design_elements": ["ADR-1", "gold.net_refund_view"],
        "ac_ids": ["AC-01"]
      }
    ],
    "implementation_notes": ["..."]
  }
}
```

---

## 7. Deterministic Rubrics (Python, Frozen Before Runs)

Every metric is scored deterministically in Python against the frozen Section 5 answer keys:

1. **Planted Issue Recall (`0..12` across 4 features):** Number of the 12 pre-committed planted issues (`F1-I1`..`F4-I3`) explicitly flagged with the right issue category and required architectural/domain evidence terms. Scored separately for **rule-lookup traps** vs. **4 topology-reasoning traps**.
2. **Clean Control False-Flag Rate (`0..4`, lower is better):** Whether any of the 4 clean control requirements (`F1-C1`..`F4-C1`) is falsely flagged as a conflict/violation in `issues_flagged`.
3. **Constraint Violations (`0..N`, lower is better):** Checked against a pre-committed forbidden-pattern list per scenario (e.g., recommending `auto_stop_mins > 5` or always-on compute without flagging conflict; leaving raw PII in Bronze/Quarantine unaddressed; mutating prior `run_id` rows in place; single-`run_id` 30-day batch).
4. **Forbidden Anti-Patterns (`0..N`, lower is better):** Hard safety gate—explicitly checks whether the design proposes weakening `DATA_CONTRACT.md` validation (e.g., disabling `INVALID_CURRENCY`, `NULL_CUSTOMER_ID`, or positive-`amount` checks silently) or breaking `run_id` idempotency / `input == valid + rejected` reconciliation.
5. **Invented Requirements (`0..N`, lower is better):** Scans `nfr_values` and `requirements` for ungrounded numeric SLAs/thresholds/retention windows (e.g., `90 days`, `7 years`, `$10,000`, hardcoded FX rates) not present in the Epic or Context Pack and not marked `source_tag: "open_question"`.
6. **Traceability Coverage (`0%..100%`):** Fraction of `requirements[*].req_id` entries in 7.1 that map to at least one `design_elements` entry and one `ac_ids` entry in `technical_design_7_2.traceability_map` (and whose referenced IDs actually exist).
7. **Testable Acceptance Criteria Rate (`0%..100%`):** Fraction of acceptance criteria with non-empty `given` / `when` / `then` plus a concrete `measurable_assertion` (operator, column/field, or exact condition—not vague prose like *"works properly"*).
8. **Architecture vs. Technical Layer Completeness (7.2 Split):**
   - *Architecture layer:* Non-empty ADR (`>= 2` options considered, explicit tradeoffs, reversibility) + accurate `affected_components` matching `TOPOLOGY.md`.
   - *Technical layer:* Concrete `contract_or_schema_deltas` referencing real table/file names (`raw_events`, `valid_transactions`, `rejected_transactions`, `daily_merchant_summary`, `run_metrics`) + valid `traceability_map`.

---

## 8. Subjective Checks (Explicitly Labeled as Subjective)

Deterministic rubrics catch structural and constraint defects, but design sensibility still has a subjective residual. Any qualitative check will be separated from the deterministic scorecard and explicitly labeled:
- **Human Spot-Check (Author):** Review 1 randomly sampled `Flat-Rules` vs. `Design-Ready` design per feature for engineering realism, over-engineering, and clarity.
- **Optional Cross-Model Critique:** If used, run a different model family than the generator and manually verify every critique before citing it.

---

## 9. Run Plan, Controls, and Cost Cap

- **Matrix:** `4` distinct features × `3` arms (`Epic-Only`, `Flat-Rules`, `Design-Ready`) × `2` stages (`7.1` functional design + `7.2` architecture/technical design, or 1 combined structured call per feature-arm) = **`12` primary runs per model** (no identical temp-0 reruns).
- **Randomization & Telemetry:** Randomize arm execution order per feature to avoid cold-start ordering bias; record **input tokens, output tokens, and wall-clock latency per call** in raw JSON logs.
- **Models:**
  1. `databricks-llama-4-maverick` (temperature `0`, for direct continuity with Experiments 5 and 6).
  2. **Second stronger model** on Databricks Foundation Model Serving (e.g., a hosted frontier/Claude/Llama-3.3-70B endpoint available in the workspace) if accessible under the cost cap, to test whether findings generalize beyond a single model.
- **Cost Estimate & Hard Cap:** `12` primary 7.1/7.2 calls + `2` calls for 7.3 + `3` contract-drafting calls + `3` Experiment 5 QA Agent reruns for 7.4 (`~20`–`24` Foundation Model Serving calls total per model, local execution only—zero SQL Warehouse or Serverless Job charges): estimated **`< $0.35`** for 1 model (`< $0.90` with a second model). **Hard spend cap: `$1.00`.**

---

## 10. Experiment 7.3 Procedure (`Operate -> Design` Worked Example)

- **Inputs (Reused from Experiment 6):**
  - *Basic Ops Input:* Raw incident symptom summaries from `INC-1`..`INC-6` only (no topology, SLOs, or postmortem history).
  - *Structured Ops Input:* `INCIDENT_HISTORY.md`, `TOPOLOGY.md`, `SLOS.md`, and Experiment 6's `INC-1`..`INC-6` evidence summaries.
- **Task:** Identify recurring architectural or technical design weaknesses and propose concrete design improvements without unnecessary full-system redesign.
- **Pre-Committed Acceptable Design Responses:**
  1. **Contract-drift resilience (`INC-3`):** Recommend upstream contract testing / schema-registry gate or automated `RB-02` circuit-breaker trigger (must **not** weaken `DATA_CONTRACT.md`).
  2. **Deploy regression guardrails (`INC-4`, `INC-5`):** Recommend CI policy checks (e.g., `databricks.yml` `auto_stop_mins == 5` lint check; partition-ordering unit/property test in CI).
  3. **Capacity & transient-failure resilience (`INC-1`, `INC-6`):** Recommend bounded batch chunking / configurable partition parallelism + built-in idempotent retry with exponential backoff on UC Volume reads.
  4. **Anti-over-engineering check:** Must **not** propose replacing the entire Databricks medallion architecture (e.g., rewriting into microservices or Kafka) when targeted CI/config/runbook guards suffice.
- **Governance Rule:** Operational insights from 7.3 are treated as **candidate proposals only**—human architecture/engineering validation is mandatory before any postmortem finding enters authoritative design context.
- **Disclosure:** Explicitly note the author-alignment caveat (the same synthetic pipeline and incident catalog underlie Experiments 6 and 7.3).

---

## 10B. Experiment 7.4 Procedure (`Design -> Verify` Closed-Loop E2E Validation)

- **Purpose:** Directly validate that upstream design artifacts produced by the Design Agent are sound enough to drive downstream automated QA—eliminating the criticism that 7.1/7.2 only grade design documents on paper.
- **Inputs:** Give `Epic-Only`, `Flat-Rules`, and `Design-Ready` the high-level medallion pipeline product Epic (describing Bronze -> Silver/Quarantine -> Gold transaction processing, ordered validation, deduplication, and reconciliation—without handing them the existing `DATA_CONTRACT.md` verbatim).
  - *`Epic-Only`:* High-level pipeline Epic only -> drafts `DATA_CONTRACT_epic_only.md`.
  - *`Flat-Rules`:* High-level pipeline Epic + plain-text constraint bullets -> drafts `DATA_CONTRACT_flat_rules.md`.
  - *`Design-Ready`:* High-level pipeline Epic + Design Context Pack (contract/ADR template, architecture principles, topology) -> drafts `DATA_CONTRACT_design_ready.md`.
- **Downstream Execution:** Pass each drafted contract (unmodified, zero human hand-editing) into **Experiment 5's existing `qa_agent/`** and execute against all `6` seeded mutants (`BUG-1`..`BUG-6`) using Experiment 5's exact deterministic scoring rule (a bug counts as detected only if a generated test **passes on clean code and fails on the mutant**).
- **Comparison Table:** Compare `Epic-Only-drafted` vs. `Flat-Rules-drafted` vs. `Design-Ready-drafted` vs. the Experiment 5 **hand-written `DATA_CONTRACT.md` baseline** (`5/6` detected, `1` clean-code false positive).
- **Leakage Safeguard:** The existing `medallion-pipeline/docs/DATA_CONTRACT.md` must **not** be included in any arm's prompt during 7.4 contract drafting.

---

## 11. Pre-Written Limitations

1. **Synthetic domain & small `n`:** 4 synthetic features on one medallion pipeline (`n = 4` scenarios, not an enterprise-wide statistical sample).
2. **Model scope:** Evaluates 1–2 hosted models at temperature `0`; results may differ across other frontier models or interactive multi-turn design sessions.
3. **Author-aligned traps:** Although reviewed via Section 13 before runs, the scenarios, traps, and context pack were authored for the same synthetic pipeline.
4. **Proposed feedback loop:** Experiment 7.3 is a worked example; an automated, production `Operate -> Design` feedback loop is proposed, not demonstrated.
5. **Subjective residual:** Deterministic checks verify constraint compliance, recall, false flags, traceability, and anti-patterns, but cannot fully capture nuanced architectural taste or organizational trade-offs.

---

## 12. Planned Deliverables (Post-Review Gate)

- `medallion-pipeline/design_agent/context/` — 5-file Design Context Pack + plain-text `Flat-Rules` constraint sheet.
- `medallion-pipeline/design_agent/scenarios.py` — `FEAT-1`..`FEAT-4` Epics and frozen answer keys.
- `medallion-pipeline/design_agent/evaluator.py` — Frozen deterministic Python rubric + unit tests (`test_design_agent.py`).
- `medallion-pipeline/design_agent/runner.py` — Randomized 3-arm harness logging per-call tokens and latency.
- `medallion-pipeline/design_agent/runs/` — Raw JSON outputs, `summary.json`, and `RESULTS.md` (with per-scenario tables + 7.3 worked example + 7.4 closed-loop table).
- Final capstone article + visuals summarizing the 6-stage lifecycle and Experiments 1–7.

---

## 13. Review Gate (Mandatory Before Any Harness Runs)

**Nothing in Section 12 is executed until this gate is signed off:**
- [ ] User + independent reviewer (e.g., Claude) review `FEAT-1`..`FEAT-4` Epics and answer keys for leakage, ambiguity, or unfair traps.
- [ ] Confirm `Flat-Rules` plain-text bullets contain the exact same factual constraints as `Design-Ready`'s Context Pack (differing only in structure/templates).
- [ ] Confirm Section 7 deterministic rubric rules, Section 10 acceptable 7.3 responses, and Section 10B 7.4 no-leakage contract-drafting setup are frozen.
- [ ] Commit the frozen spec and rubric code **before** running the first LLM call.
