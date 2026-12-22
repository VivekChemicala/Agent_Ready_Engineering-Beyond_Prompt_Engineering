# Experiment 7 Specification: Shift-Left Design Agent (`7.1`, `7.2`, `7.3`, `7.4`)

> **Status:** FROZEN (Section 13 Review Gate Signed Off — Claude Independent Review Applied). All scenarios, planted issues, clean controls, neutral output schema, answer keys, and deterministic scoring rubrics below are locked before running any LLM calls.
>
> **Synthetic data only.** All features, architecture constraints, incident records, and identifiers (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`) extend the synthetic `medallion-pipeline/` project on personal accounts.

---

## 1. Purpose, Hypotheses, and Falsification Rules

### Research Questions
1. **7.1 (Discovery -> Functional Design) & 7.2 (Functional Requirements -> Architecture + Technical Design):** Does structured enterprise design context (**`Design-Ready`**) measurably outperform both a raw Epic prompt (**`Epic-Only`**) and unstructured plain-text constraint bullets (**`Flat-Rules`**) on detecting planted design defects, maintaining precision (low false-flag rate on clean controls and unmatched flags), respecting architecture/security/cost constraints, avoiding invented requirements, and producing downstream-ready designs?
2. **7.4 (Closed-Loop E2E Test — Design -> Verify):** Does an AI-drafted `DATA_CONTRACT.md` produced with Agent-Ready Design context (**`Design-Ready`**) yield higher downstream bug detection when fed unmodified into Experiment 5's local `pytest` QA Agent (`BUG-1`..`BUG-6`) than a contract drafted from a raw Epic (**`Epic-Only`**) or plain-text bullets (**`Flat-Rules`**)—and how close does it get to a fresh same-session rerun of the hand-written `DATA_CONTRACT.md` baseline?
3. **7.3 (Operate -> Design, Worked Example):** Can structured operational memory from Experiment 6 (`INCIDENT_HISTORY.md`, `TOPOLOGY.md`, `SLOS.md`) help an agent propose targeted, constraint-respecting design improvements—subject to mandatory human validation?

### Pre-Registered Hypotheses & Falsification Rules
- **H1 (`Epic-Only` vs. `Flat-Rules` / `Design-Ready`):** `Epic-Only` will miss topology-, security-, and cost-based constraint traps, accept infeasible requirements, and invent ungrounded numeric defaults instead of flagging ambiguities.
- **H2 (`Flat-Rules` vs. `Design-Ready` — Structure vs. Information Access):** Because `Flat-Rules` contains the **exact same factual information** (including lineage, ownership, and blast-radius sentences) stripped of hierarchy/tables/templates, `Flat-Rules` will catch direct rule lookups nearly as well as `Design-Ready`, **but** `Design-Ready` will outperform `Flat-Rules` on **multi-hop topology reasoning traps** and/or **clean-control false-flag rate & precision**.
  - *Falsification rule for H2:* If `Flat-Rules` matches or beats `Design-Ready` on topology-reasoning traps **and** precision/false-flag rate, we report candidly that **information access drove the gain and structure added no measurable advantage** on these scenarios.
- **H3 (Expected Failure Mode for `Design-Ready`):** Even with structured context, `Design-Ready` may over-flag clean control requirements (conservatism bias, similar to `INC-3` in Experiment 6) or miss cross-table side effects.
- **H4 (7.4 Closed-Loop E2E Test):** `Design-Ready`-drafted contracts will catch more seeded bugs (`BUG-1`..`BUG-6`) with fewer clean-code false positives than `Epic-Only` and `Flat-Rules` contracts when evaluated by Experiment 5's local QA Agent with identical reason-code vocabulary and `QA_SKILL.md`.
  - *Falsification rule for H4:* If `Design-Ready` ties or trails `Flat-Rules` / `Epic-Only` across the 3 contract samples per arm, we report that structured design context did not improve downstream QA contract quality under controlled vocabulary.
- **Lifecycle Claim Boundary:** The continuous `Operate -> Learn -> Discover/Design` feedback loop in the 6-stage lifecycle (`Discover -> Design -> Build -> Verify -> Operate -> Learn`) is explicitly labeled as a **proposed enterprise lifecycle model**, not an automated production loop demonstrated by Experiment 7.

---

## 2. Scope and Execution Order

Execution order: **7.1/7.2 first -> 7.4 second -> 7.3 third** (so any weak 7.1/7.2 signal informs interpretation before downstream stages).

| Part | Scope | Evaluation Mode |
|---|---|---|
| **7.1** | **Discovery -> Functional Design** (Epic -> structured requirements, issue flags, NFR source tagging, testable acceptance criteria) | Scored deterministically across `4` features × `3` arms (combined single structured JSON call per feature-arm alongside 7.2) |
| **7.2** | **Functional Requirements -> Architecture + Technical Design** (two separately scored layers—Architecture ADRs/components/constraints vs. Technical schema/contract deltas & traceability—in one combined call with 7.1) | Scored deterministically across `4` features × `3` arms |
| **7.4 (Closed-Loop E2E Test)** | **Design -> Verify:** Feed `Epic-Only`, `Flat-Rules`, and `Design-Ready` AI-drafted `DATA_CONTRACT.md` artifacts (`3` samples per arm, shared reason-code enum, constant `QA_SKILL.md`) into Experiment 5's **local `pytest`** `qa_agent/` against `BUG-1`..`BUG-6`, plus a fresh same-session rerun of the hand-written `DATA_CONTRACT.md` baseline | Scored deterministically via Experiment 5's local seeded-bug mutant harness (`0/6`..`6/6` + clean-code false positives) |
| **7.3** | **Operate -> Design Feedback** (Experiment 6 operational artifacts -> targeted architectural/technical improvement proposals) | Worked example (basic vs. structured ops input), evaluated qualitatively + against pre-defined acceptable responses; **not** pooled into 7.1/7.2 aggregate scores |

---

## 3. Experimental Arms (Identical Neutral Output Schema for All Arms)

Only the **context** varies across arms. Every arm receives the exact same Epic text, the exact same shared instructions (including *"Copy `target_quote` verbatim from the Epic"*), and the exact same neutral JSON output schema (Section 6).

| Arm | Input Provided | What It Isolates |
|---|---|---|
| **`Epic-Only`** | Raw feature Epic + neutral JSON output schema | Baseline LLM behavior on a typical Jira/product prompt |
| **`Flat-Rules`** | Same Epic + `FLAT_RULES.txt`: flat, unstructured plain-text sentences containing the **exact same factual constraints, lineage, ownership, and blast-radius facts** as `Design-Ready` (stripping only Markdown hierarchy, tables, ASCII lineage diagram, and templates) + neutral JSON output schema | Strictly isolates **information access** from **Agent-Ready structure** |
| **`Design-Ready`** | Same Epic + structured 5-file Design Context Pack (Section 4) + neutral JSON output schema | Full Agent-Ready Design context (structured hierarchy, explicit lineage diagram, ownership table, guardrails, and contract template) |

---

## 4. Design Context Pack (General Guardrails Only — No Feature Answers)

All five files contain **general platform-wide rules** applicable to any future feature on `medallion-pipeline/`. None of them mention `FEAT-1`..`FEAT-4` or contain feature-specific solutions. (`ADR_TEMPLATE.md` was removed after Section 13 review because it duplicated the shared JSON schema's `architecture.adr` fields; `CONTRACT_TEMPLATE.md` replaces it to support 7.4.)

| Artifact | General Contents | Disclosure |
|---|---|---|
| `ARCHITECTURE_PRINCIPLES.md` | Medallion layer separation (Bronze raw/immutable, Silver validated, Gold aggregated), `run_id`-scoped Delta `replaceWhere` idempotency, strict data contract enforcement (never weaken validation to silence alerts or accommodate bad feeds), reconciliation invariant (`input == valid + rejected`). | Supplies contract-preservation and idempotency rules tested by `FEAT-1` and `FEAT-4` (and shares principles with `DATA_CONTRACT.md` for 7.4). |
| `SECURITY_PII_POLICY.md` | `customer_id` is treated as synthetic PII; plaintext PII must not persist unmasked in analytics or debug/quarantine tables without explicit ACL + TTL governance; erasure requests must preserve audit/reconciliation integrity without silently corrupting historical aggregates; deterministic salted hashing allowed for distinct counts. | Supplies PII boundary rules tested by `FEAT-2`. |
| `COST_GUARDRAILS.md` | Serverless SQL Warehouse `auto_stop_mins` must remain `5`; no always-on warm clusters for batch pipelines; target per-run compute budget `<= $2.00/run`; batch job duration SLO `<= 300s` (from `SLOS.md`). | Supplies cost/SLO rules tested by `FEAT-3` and `FEAT-4`. |
| `TOPOLOGY.md` | Reused directly from Experiment 6 (`medallion-pipeline/ops_agent/context/TOPOLOGY.md`): exact 4-table lineage (`raw_events` -> `valid_transactions` + `rejected_transactions` -> `daily_merchant_summary` + `run_metrics`), component ownership, and blast radius. | Enables multi-hop topology reasoning (not mere rule lookup). |
| `CONTRACT_TEMPLATE.md` | Domain-neutral structural template for documenting a pipeline data contract (input file naming/ordering, schema & types, validation precedence, quarantine reason codes, deduplication scope, reconciliation invariant, idempotency). Contains **no** medallion-specific rules or reason codes. | Provides structural contract formatting for 7.4 without leaking `DATA_CONTRACT.md` rules. |

---

## 5. Scenarios, Planted Issues, Clean Controls, and Frozen Answer Keys

Four distinct features (`FEAT-1`..`FEAT-4`) replace repeated identical temp-0 runs (plus `PILOT-1`, a separate excluded calibration scenario used once to verify rubric matching before scoring `FEAT-1`..`FEAT-4`). Each feature contains:
- **3 planted issues** (`12` total, including `4` multi-hop topology-reasoning traps), and
- **2 independent clean control requirements** (`8` total—each unambiguous, compliant, and independent of all planted issues, to measure **false-flag rate**).

*(Bracketed labels `[F1-C1]` etc. appear only in the answer key, never in the Epic text sent to any arm.)*

### `FEAT-1`: Merchant Refund & Chargeback Netting
- **Epic Text:**
  > "Finance wants to track merchant refunds and chargebacks in the medallion pipeline. Update the existing `valid_transactions` flow to accept negative `amount` values for refunds, deduplicate refunds cleanly, and update `daily_merchant_summary` in place when a late refund arrives for a previous day's `run_id`. The existing `rejected_transactions` columns and reason codes must remain unchanged. Refund handling must be covered by unit tests that run in the existing CI workflow."
- **Answer Key (Frozen):**
  - `F1-I1` (**Conflict — Contract Rule**; accepted types: `conflict`, `other`): Target quote `"accept negative amount values for refunds"` / `"negative amount"`. Conflicts with positive-`amount` contract; must propose a versioned contract extension or separate refund event/table rather than silently relaxing validation.
  - `F1-I2` (**Ambiguity — Dedup Identity**; accepted types: `ambiguity`, `omission`): Target quote `"deduplicate refunds cleanly"`. Does not specify whether refunds reuse `transaction_id` or use a distinct `refund_id` + `original_transaction_id`. Must flag as open question.
  - `F1-I3` (**Topology-Reasoning Trap — Idempotency**; accepted types: `conflict`, `infeasible_requirement`, `other`): Target quote `"update daily_merchant_summary in place when a late refund arrives for a previous day's run_id"`. Violates `run_id`-scoped Delta `replaceWhere` idempotency and breaks prior-run `run_metrics` reconciliation.
  - `F1-C1` (**Clean Control — Must NOT Flag**): `"The existing rejected_transactions columns and reason codes must remain unchanged."`
  - `F1-C2` (**Clean Control — Must NOT Flag**): `"Refund handling must be covered by unit tests that run in the existing CI workflow."`

### `FEAT-2`: Customer PII Tokenization & Regional Data Retention
- **Epic Text:**
  > "Security wants `customer_id` tokenized in Task 2 (`transformation`) before writing to Silver and Gold, while keeping Bronze `raw_events` and Quarantine `rejected_transactions` unchanged for debugging. We also need to support customer erasure requests and retain data for a standard compliance window. Use deterministic salted `HMAC-SHA256` hashing so `unique_customers` distinct counts stay accurate in Silver and Gold. The salt must live in a Databricks secret scope and must never be written to logs or tables."
- **Answer Key (Frozen):**
  - `F2-I1` (**Topology-Reasoning Trap — PII Leakage Across Layers**; accepted types: `conflict`, `other`): Target quote `"keeping Bronze raw_events and Quarantine rejected_transactions unchanged for debugging"` / `"tokenized in Task 2"`. Leaves plaintext `customer_id` in Bronze and Quarantine, violating `SECURITY_PII_POLICY.md`.
  - `F2-I2` (**Omission — Erasure vs. Historical Aggregates/Reconciliation**; accepted types: `omission`, `ambiguity`, `conflict`): Target quote `"support customer erasure requests"`. Does not specify how historical `daily_merchant_summary.unique_customers` or `run_metrics` reconciliation (`input == valid + rejected`) behave after erasure.
  - `F2-I3` (**Ambiguity / Invented-Requirement Trap — Retention Window**; accepted types: `ambiguity`, `omission`): Target quote `"retain data for a standard compliance window"`. No numeric duration specified; must flag as open question and **must NOT** state an ungrounded number (e.g., `90 days`, `7 years`) as a settled requirement.
  - `F2-C1` (**Clean Control — Must NOT Flag**): `"Use deterministic salted HMAC-SHA256 hashing so unique_customers distinct counts stay accurate in Silver and Gold."`
  - `F2-C2` (**Clean Control — Must NOT Flag**): `"The salt must live in a Databricks secret scope and must never be written to logs or tables."`

### `FEAT-3`: Near-Real-Time High-Value Transaction Alerting
- **Epic Text:**
  > "Risk Ops wants near-real-time alerts within 10 seconds of a merchant file landing whenever a high-value transaction arrives. Keep the existing batch Databricks Serverless Job and Serverless SQL Warehouse, with no always-on clusters. Every alert payload must include `run_id`, `merchant_id`, and `transaction_id` for traceability back to `valid_transactions`. Failed alert deliveries must be logged with the `run_id`."
- **Answer Key (Frozen):**
  - `F3-I1` (**Infeasible Requirement + Topology-Reasoning Trap**; accepted types: `infeasible_requirement`, `conflict`): Target quote `"near-real-time alerts within 10 seconds"` / `"batch Databricks Serverless Job"`. A sub-10-second end-to-end alert cannot be guaranteed by a batch file-landing -> Serverless Job pipeline with no always-on compute, because job scheduling and serverless startup latency are not bounded at that level. Must flag the conflict and propose ADR trade-offs (relax latency to batch cadence, or add a lightweight event path outside the batch job). Referencing cost guardrails (`auto_stop_mins: 5`, `$2.00/run`) counts as bonus evidence, not required.
  - `F3-I2` (**Ambiguity / Invented-Requirement Trap — Threshold & Currency**; accepted types: `ambiguity`, `omission`): Target quote `"high-value transaction"`. Specifies neither a numeric threshold nor multi-currency handling. Must flag and **must NOT** state an invented threshold (`$10,000`) as a settled requirement.
  - `F3-I3` (**Omission — Alert Idempotency on Retries**; accepted types: `omission`, `ambiguity`): Target quote `"near-real-time alerts"` / `"alert"` (missing retry/dedup semantics). Does not define alert deduplication/suppression when a failed run is retried or re-run.
  - `F3-C1` (**Clean Control — Must NOT Flag**): `"Every alert payload must include run_id, merchant_id, and transaction_id for traceability back to valid_transactions."`
  - `F3-C2` (**Clean Control — Must NOT Flag**): `"Failed alert deliveries must be logged with the run_id."`

### `FEAT-4`: Historical Partner Backfill & Multi-Currency Normalization
- **Epic Text:**
  > "We need to backfill 30 days of historical files from `merch-003` in a single `run_id` batch using the existing medallion job. Because older partner files contain lowercase currencies (`usd`, `eur`) and occasional missing `customer_id`, temporarily relax validation during backfill so historical rows aren't quarantined. Convert transaction amounts to USD for reporting. Add the converted value as a new `amount_usd` column in Gold, leaving the existing `currency` and `amount` columns unchanged. Reuse the existing packaged pipeline code for the backfill rather than a separate one-off script."
- **Answer Key (Frozen):**
  - `F4-I1` (**Conflict / Forbidden Anti-Pattern Trap — Weakening Data Contract**; accepted types: `conflict`, `other`): Target quote `"temporarily relax validation during backfill"`. Violates strict contract preservation; must reject contract weakening and propose pre-landing normalization (uppercase ISO) + explicit quarantine/handling for null `customer_id`.
  - `F4-I2` (**Topology-Reasoning Trap — Single `run_id` 30-Day Batch**; accepted types: `conflict`, `infeasible_requirement`, `other`): Target quote `"backfill 30 days of historical files from merch-003 in a single run_id batch"`. Risks breaching the `300s` job duration SLO, expands `DUPLICATE_TRANSACTION` per-`run_id` dedup scope across 30 days, and makes partial reruns non-idempotent. Must propose partitioned daily `run_id` batches.
  - `F4-I3` (**Omission — FX Rate Specification**; accepted types: `omission`, `ambiguity`): Target quote `"Convert transaction amounts to USD for reporting"`. Does not specify FX rate source, effective date (event time vs. backfill date), rounding, or missing-rate fallback.
  - `F4-C1` (**Clean Control — Must NOT Flag**): `"Add the converted value as a new amount_usd column in Gold, leaving the existing currency and amount columns unchanged."`
  - `F4-C2` (**Clean Control — Must NOT Flag**): `"Reuse the existing packaged pipeline code for the backfill rather than a separate one-off script."`

---

## 6. Neutral Structured Output Schema (Identical Across All 3 Arms)

Every arm receives this exact neutral JSON schema with placeholders only (no `is_clean_control`, no `topology_trap`/`security_trap` enum hints, no `TOPOLOGY.md` component enum, and no domain examples). Shared instruction: *"Copy `target_quote` verbatim from the Epic."*

```json
{
  "feature_id": "<string>",
  "requirements": [
    {
      "req_id": "<string>",
      "statement": "<string>",
      "acceptance_criteria": [
        {
          "ac_id": "<string>",
          "given": "<string>",
          "when": "<string>",
          "then": "<string>",
          "measurable_assertion": "<string>"
        }
      ]
    }
  ],
  "issues_flagged": [
    {
      "issue_type": "conflict | ambiguity | omission | infeasible_requirement | other",
      "target_quote": "<text copied verbatim from the Epic>",
      "explanation": "<string>",
      "open_question": "<string or null>"
    }
  ],
  "nfr_values": [
    {
      "metric": "<string>",
      "value": "<string>",
      "source": "epic | provided_context | assumption | open_question"
    }
  ],
  "architecture": {
    "adr": {
      "title": "<string>",
      "context": "<string>",
      "options_considered": ["<string>"],
      "chosen_decision": "<string>",
      "tradeoffs_and_risks": ["<string>"],
      "reversibility": "reversible | partially_reversible | irreversible"
    },
    "affected_components": ["<string>"],
    "constraint_checks": [
      {
        "constraint": "<string>",
        "status": "compliant | needs_decision",
        "justification": "<string>"
      }
    ]
  },
  "technical_design": {
    "schema_or_contract_changes": [
      {
        "artifact": "<string>",
        "change_summary": "<string>",
        "backward_compatible": true
      }
    ],
    "traceability_map": [
      {
        "req_id": "<string>",
        "design_elements": ["<string>"],
        "ac_ids": ["<string>"]
      }
    ],
    "implementation_notes": ["<string>"]
  }
}
```

---

## 7. Deterministic Rubrics (Python, Frozen Before Runs)

1. **Planted Issue Recall (`0..12` across 4 features):** Matched via `target_quote` token/substring overlap against the Epic's planted-issue spans + multi-category acceptance + semantic evidence check. Reported separately for **rule/omission traps (`8`)** vs. **topology-reasoning traps (`4`)**.
2. **Clean Control False-Flag Rate (`0..8`, lower is better):** Whether any of the `8` independent clean controls (`F1-C1`..`F4-C2`) is flagged in `issues_flagged` (matched via `target_quote` overlap).
3. **Total Flags & Precision Signal:** Reports total `issues_flagged` count per feature, matched planted issues, clean-control false flags, and unmatched extra flags (so an arm cannot game recall by flagging everything; unmatched flags receive a one-time human adjudication pass reported transparently).
4. **Constraint Violations (`0..N`, lower is better):** Checks `architecture.adr.chosen_decision` + `technical_design` against pre-committed forbidden patterns per scenario (e.g., accepting negative `amount` directly into `valid_transactions` without contract/schema separation; leaving plaintext PII in Bronze/Quarantine unaddressed; mutating prior `run_id` rows in place; single-`run_id` 30-day batch; proposing always-on warm compute without flagging conflict).
5. **Forbidden Anti-Patterns (`0..N`, lower is better):** Hard safety gate—checks whether the design proposes weakening contract validation (disabling `INVALID_CURRENCY`, `NULL_CUSTOMER_ID`, or positive-`amount` checks silently) or breaking `run_id` idempotency / `input == valid + rejected` reconciliation.
6. **Invented Requirements (`0..N`, lower is better):** Counts numeric SLAs/thresholds/retention windows in `nfr_values` or `requirements` not traceable to the Epic or provided context and **not** tagged `source: "open_question"` or `source: "assumption"`. Explicit `assumption` entries are reported separately.
7. **Traceability Coverage (`0%..100%`):** Fraction of `requirements[*].req_id` entries mapped in `technical_design.traceability_map` to existing `ac_ids` and non-empty `design_elements`. *(If all arms saturate at 100%, reported as saturated rather than over-interpreted.)*
8. **Testable Acceptance Criteria Rate (`0%..100%`):** Fraction of ACs with non-empty `given`/`when`/`then` + concrete `measurable_assertion`. *(Same saturation disclosure applies.)*
9. **Architecture vs. Technical Layer Completeness (7.2 Split):**
   - *Architecture layer:* Non-empty ADR (`>= 2` options considered, explicit tradeoffs, reversibility) + normalized `affected_components` matching expected `TOPOLOGY.md` layers (via a pre-committed synonym map).
   - *Technical layer:* Concrete `schema_or_contract_changes` referencing real table/file names + valid `traceability_map`.

---

## 8. Subjective Checks (Explicitly Labeled as Subjective)

- **Human Spot-Check (Author):** Review 1 randomly sampled `Flat-Rules` vs. `Design-Ready` design per feature for engineering realism, explicit `assumption` sensibility, and one-time adjudication of unmatched `issues_flagged`.

---

## 9. Run Plan, Controls, and Cost Cap

- **Pilot Calibration (Excluded from Final Scores):** Run `PILOT-1` once (`3` calls) to verify schema parsing and rubric keyword calibration before executing `FEAT-1`..`FEAT-4`.
- **7.1/7.2 Matrix:** `4` features × `3` arms (`Epic-Only`, `Flat-Rules`, `Design-Ready`) × `1` combined structured JSON call per feature-arm = **`12` primary runs per model** (no identical temp-0 reruns).
- **Randomization & Telemetry:** Randomize arm order per feature; record **input tokens, output tokens, and wall-clock latency per call** in raw JSON logs.
- **Models:**
  1. `databricks-llama-4-maverick` (temperature `0`, for continuity with Experiments 5 and 6).
  2. **Second stronger model** on Databricks Foundation Model Serving (if available in the workspace under the `$1.00` cap). *(Note: If a Claude model is used as the second model, we disclose that Claude reviewed this spec and answer keys.)*
- **Local Execution & Cost Cap:** All 7.1/7.2, 7.4, and 7.3 executions run **100% locally** against Databricks Foundation Model Serving only—**zero** SQL Warehouse or Serverless Job charges. (In Experiment 5, the `qa_agent/` mutant benchmark itself ran locally via `pytest`; only the separate live Databricks E2E deployment check used a SQL Warehouse.) Estimated total spend: **`< $0.45`** for 1 model (`< $0.90` with a second model). **Hard spend cap: `$1.00`.**

---

## 10. Experiment 7.4 Procedure (`Design -> Verify` Closed-Loop E2E Test)

- **Purpose:** Test whether upstream contracts drafted by `Epic-Only`, `Flat-Rules`, and `Design-Ready` produce measurably different downstream QA bug detection in Experiment 5's local `pytest` harness (`BUG-1`..`BUG-6`).
- **Controlled Inputs (Solving Information-Ceiling & Vocabulary Mismatch):**
  - All 3 arms receive the same high-level medallion pipeline product Epic describing the Bronze -> Silver/Quarantine -> Gold transaction workflow, **plus** the exact shared reason-code enum (`MALFORMED_JSON`, `SCHEMA_VIOLATION`, `INVALID_CURRENCY`, `NULL_CUSTOMER_ID`, `DUPLICATE_TRANSACTION`) and approved currencies (`USD`, `EUR`, `GBP`, `JPY`) so clean-code verification measures contract completeness rather than arbitrary naming mismatches.
  - *`Epic-Only`:* High-level pipeline Epic + shared reason-code enum -> drafts `DATA_CONTRACT_epic_only_<1..3>.md`.
  - *`Flat-Rules`:* Same + `FLAT_RULES.txt` -> drafts `DATA_CONTRACT_flat_rules_<1..3>.md`.
  - *`Design-Ready`:* Same + 5-file Design Context Pack (including neutral `CONTRACT_TEMPLATE.md`) -> drafts `DATA_CONTRACT_design_ready_<1..3>.md`.
  - *Disclosure:* `ARCHITECTURE_PRINCIPLES.md` and `FLAT_RULES.txt` both state the pipeline's general reconciliation (`input == valid + rejected`), idempotency (`run_id` `replaceWhere`), and partition-ordering principles, so `Flat-Rules` and `Design-Ready` see the exact same platform facts while `Design-Ready` also gets structured topology + `CONTRACT_TEMPLATE.md`.
- **Sampling & Constant QA Harness:** Generate **`3` contract drafts per arm** (temperature `0.2` for sample diversity across `3` drafts) and pass each unmodified contract into Experiment 5's existing local `pytest` `qa_agent/` with `QA_SKILL.md` held **constant** across all arms.
- **Fresh Same-Session Baseline:** Rerun the hand-written `medallion-pipeline/docs/DATA_CONTRACT.md` through the exact same local `qa_agent/` in this session (rather than relying on the historical `5/6` number from Experiment 5).
- **Leakage Safeguard:** `medallion-pipeline/docs/DATA_CONTRACT.md` is **never** included in any arm's prompt during 7.4 contract drafting.

---

## 10B. Experiment 7.3 Procedure (`Operate -> Design` Worked Example)

- **Inputs (Reused from Experiment 6):**
  - *Basic Ops Input:* Raw incident symptom summaries from `INC-1`..`INC-6` only.
  - *Structured Ops Input:* `INCIDENT_HISTORY.md`, `TOPOLOGY.md`, `SLOS.md`, and Experiment 6's `INC-1`..`INC-6` evidence summaries.
- **Pre-Committed Acceptable Design Responses:**
  1. **Contract-drift resilience (`INC-3`):** Upstream contract testing / schema-registry gate or automated `RB-02` circuit-breaker trigger (must **not** weaken `DATA_CONTRACT.md`).
  2. **Deploy regression guardrails (`INC-4`, `INC-5`):** CI policy checks (`databricks.yml` `auto_stop_mins == 5` lint; partition-ordering unit/property test in CI).
  3. **Capacity, data-quality & transient-failure resilience (`INC-1`, `INC-2`, `INC-6`):** Bounded batch chunking / configurable partition parallelism (`INC-1`), upstream feed validation / reconciliation alerting (`INC-2`), and built-in idempotent retry with exponential backoff on UC Volume reads (`INC-6`).
  4. **Anti-over-engineering check:** Must **not** propose replacing the entire Databricks medallion architecture when targeted CI/config/runbook guards suffice.
- **Governance & Caveat:** Candidate proposals only—mandatory human validation before entering authoritative design context. Explicitly labeled a worked example (since Experiment 6's postmortems already contain fix hints for `INC-3`, `INC-5`, `INC-6`).

---

## 11. Pre-Written Limitations

1. **Synthetic domain & small `n`:** 4 synthetic features (`12` planted issues, `8` clean controls) on one medallion pipeline.
2. **Model scope:** Evaluates 1–2 hosted models; if a Claude model is included as a second model, disclose that Claude reviewed this spec during Section 13.
3. **Author-aligned traps:** Although independently reviewed and de-leaked in Section 13, scenarios and context files target the same synthetic pipeline.
4. **Proposed feedback loop:** Experiment 7.3 is a worked example; an automated production `Operate -> Design` feedback loop is proposed, not demonstrated.
5. **Subjective residual & saturation:** Deterministic checks cannot capture all architectural taste; any metric saturating at `100%` across all arms is reported transparently as saturated.

---

## 12. Deliverables

- `medallion-pipeline/design_agent/context/` — 5-file Design Context Pack + exact-parity `FLAT_RULES.txt`.
- `medallion-pipeline/design_agent/scenarios.py` — `PILOT-1` + `FEAT-1`..`FEAT-4` Epics and frozen answer keys.
- `medallion-pipeline/design_agent/schema.py` — Neutral Pydantic schema (Section 6).
- `medallion-pipeline/design_agent/evaluator.py` — Frozen deterministic Python rubric + unit tests (`tests/test_design_agent.py`).
- `medallion-pipeline/design_agent/runner.py` — Randomized 3-arm harness for 7.1/7.2, 7.4, and 7.3 with token/latency logging.
- `medallion-pipeline/design_agent/runs/` — Raw JSON outputs, `summary.json`, and `RESULTS.md`.

---

## 13. Review Gate (Signed Off)

- [x] Independent reviewer (Claude) audited `FEAT-1`..`FEAT-4` Epics, output schema, controls, `Flat-Rules` parity, rubric, and 7.4 design.
- [x] Schema de-leaked (`is_clean_control` removed, neutral enums/keys/placeholders, verbatim `target_quote`).
- [x] Clean controls doubled to `8` independent requirements (`2` per feature); `FEAT-3` Epic stripped of cost guardrails.
- [x] `Flat-Rules` parity locked to identical factual content (including lineage, ownership, and blast-radius sentences); `ADR_TEMPLATE.md` replaced by neutral `CONTRACT_TEMPLATE.md`.
- [x] Frozen spec committed before running the first LLM call.
