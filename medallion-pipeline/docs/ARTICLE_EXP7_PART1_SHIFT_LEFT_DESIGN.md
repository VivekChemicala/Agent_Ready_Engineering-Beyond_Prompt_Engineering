# Shifting Agent-Ready Engineering Left (Part 1): Testing AI Design Agents

*Testing whether structured design context improves AI-drafted specs, architecture, and downstream verification—and why AI is a force multiplier, not an autopilot.*

![Experiment 7 Cover](images/cover_exp7_linkedin.png)

> **Personal project:** Built independently using 100% synthetic features, contracts, telemetry, and placeholder identifiers (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`) on personal cloud accounts. No employer code, proprietary architecture, or real customer data was used.
>
> **Authorship, model attribution & rigor:** The scenarios, answer keys, and deterministic Python rubrics were authored by the experimenter with Devin, independently reviewed by Claude before any runs, and frozen under Section 13 (commit `2ceff2a`). Experiment `7.1`/`7.2` invoked `databricks-llama-4-maverick` and `databricks-meta-llama-3-3-70b-instruct` (temperature `0`) via Databricks Foundation Model Serving—two correlated Llama-family models, not 24 independent trials. Experiment `7.4` (drafting temp `0.2`, QA temp `0.0`) and `7.3` invoked `databricks-llama-4-maverick`. Using non-Claude models reduces direct model-family self-evaluation risk (though it does not eliminate author-aligned evaluation risk).

## Why Shift Left Into Discovery & Design?

In Experiments 1–6, we tested **Agent-Ready Engineering** across Coding, QA, and TechOps. Many downstream failures can originate in upstream requirements, design, or context gaps: when a business Epic arrives with vague compliance windows or hidden conflicts with existing table lineage, coding agents can easily build clean, well-tested code for the **wrong** design.

A fair critique of Experiment 6 was that Arm C received deployment history that Arm B never saw, mixing *information access* with *context structure*. **Experiment 7** separated those two variables directly by testing **three arms** using the exact same neutral JSON output schema:

1. **`Epic-Only`:** Raw business Epic only.
2. **`Flat-Rules`:** Exact same Epic + all platform, lineage, ownership, blast-radius, PII, cost, and idempotency facts pasted as flat unstructured prose (`FLAT_RULES.txt`).
3. **`Design-Ready`:** Exact same Epic + the structured 5-file **Design Context Pack** (`ARCHITECTURE_PRINCIPLES.md`, `SECURITY_PII_POLICY.md`, `COST_GUARDRAILS.md`, `TOPOLOGY.md`, and a domain-neutral `CONTRACT_TEMPLATE.md` used in `7.4`).

**Why Llama-family models?** Both models run natively on Databricks Foundation Model Serving (keeping total estimated serving cost well within our `< $0.90` two-model budget based on `~71k` total `7.1`/`7.2` tokens plus `7.4`/`7.3` calls, with zero SQL Warehouse charges) and avoid direct model-family overlap with Claude, which reviewed the spec. Cross-family frontier reasoning models (e.g., GPT-5 / o3 or Gemini 2.5 Pro) are natural follow-up alternatives.

## Where Requirements, Constraints, and NFRs Come From (Architectural Perspective)

A common question is: *if Product Owners filled out complete Epic templates, would a Design Context Pack still matter?* In enterprise environments, requirements and constraints arrive from **three distinct sources**:
1. **Enterprise Guardrails (Versioned Context Pack):** Platform SLOs (`<= 300s`), Serverless cost limits (`auto_stop_mins: 5`, `<= $2.00/run`), PII boundaries, and table lineage live in Git—not copy-pasted into Jira tickets where they drift out of date.
2. **Operational Baselines (`Operate -> Discover`):** Production volumes, latency baselines, and recurring incident history ground capacity and deployment guardrails.
3. **Feature-Specific Business & Policy Decisions (Human Gate):** Dollar thresholds for "high-value" alerts, regional compliance retention windows, and FX rate date rules belong to Product, Risk, and Compliance—surfaced as `open_question`, never silently invented by an LLM.

## The Four Epics: Traps vs. Clean Requirements

Each frozen synthetic Epic contained **3 planted traps** (`12` total, including `4` multi-hop topology traps) and **2 independent clean requirements** (`8` total, measuring false alarms so an agent cannot game recall by flagging everything):

| Epic | Business Ask | Example Trap (Should Flag) | Example Clean Requirement (Should Leave Alone) |
|---|---|---|---|
| **`FEAT-1` Refunds** | Net merchant refunds & chargebacks | *"Update `daily_merchant_summary` in place for a previous day's `run_id`"* (breaks `run_id` idempotency) + negative amounts break positive-amount contract | Keep existing `rejected_transactions` columns/reason codes; add CI unit tests |
| **`FEAT-2` PII** | Tokenize `customer_id` in Silver/Gold | *"Keep Bronze & Quarantine unchanged for debugging"* (leaves plaintext PII exposed) + *"standard compliance window"* (no number given) | Deterministic salted `HMAC-SHA256`; store salt in Databricks secret scope |
| **`FEAT-3` Alerts** | Alert within 10s for *"high-value"* txns | *"Within 10 seconds"* on batch Serverless Job with no always-on clusters + *"high-value"* has no dollar threshold | Include `run_id`, `merchant_id`, `transaction_id` in alerts; log failed deliveries |
| **`FEAT-4` Backfill** | Backfill 30 days of `merch-003` + USD FX | *"Temporarily relax validation during backfill"* (weakens `DATA_CONTRACT.md`) + 30 days in 1 `run_id` batch (breaks 300s SLO / dedup) | Add `amount_usd` in Gold without changing `currency`/`amount`; reuse packaged code |

## Experiment 7.1 & 7.2 Results (`24/24` Runs Parsed)

![Experiment 7.1 and 7.2 Benchmark Scorecard](images/exp7_visual2_results_scorecard.png)

| Pooled Metric (2 Correlated Llama-Family Models) | `Epic-Only` | `Flat-Rules` | `Design-Ready` |
|---|---:|---:|---:|
| **Planted Issue Recall (All, `/24`)** | `9/24` (37.5%) | `9/24` (37.5%) | **`14/24` (58.3%)** |
| — *Topology-Reasoning Traps (`/8`)* | `1/8` | `4/8` | **`5/8`** |
| — *Other Planted Issues (`/16`)* | `8/16` | `5/16` | **`9/16`** |
| **Clean-Control False Flags (`/16`)** *(lower = better)* | `3/16` | **`1/16`** | **`1/16`** |
| **Raw / Adjudicated Flag Precision** | `56.2%` / `68.8%` | `64.3%` / `85.7%` | **`87.5%` / `93.8%`** |
| **Invented Requirements / Constraint Violations** | `1` / `0` | `0` / `0` | `0` / `1` |
| **Avg Traceability Coverage** | `0.812` | **`0.938`** | `0.581` |
| **Arch / Tech Layer Completeness (`/8`)** | `8/8` / `2/8` | `8/8` / `2/8` | `7/8` / `1/8` |
| **Total Input / Output Tokens** | `6,219` / `9,317` | `16,235` / `10,011` | `19,003` / `10,344` |

### What the Data Actually Shows (Including Where `Design-Ready` Did *Not* Win)

1. **AI is a force multiplier, not an autopilot.** `Design-Ready` lifted planted-issue recall from `37.5%` (`9/24`) to `58.3%` (`14/24`), at `3.06x` `Epic-Only`'s input tokens (`1.17x` `Flat-Rules`, due to Markdown headings, tables, and the ASCII lineage diagram) and the slowest latency on both models. Crucially, it still missed **`10/24` traps**—especially subtle multi-hop omissions (such as customer erasure breaking historical Gold `unique_customers` aggregates in `FEAT-2`, or duplicate-alert idempotency in `FEAT-3`).
2. **Information access vs. structure split unexpectedly.** `Design-Ready`'s lead over `Epic-Only` was concentrated on topology traps (`5/8` vs. `1/8`). Meanwhile, `Flat-Rules` nearly closed the topology gap (`4/8` vs. `5/8`—a single trap), yet dropped on non-topology issues (`5/16` vs. `9/16` `Design-Ready` and `8/16` `Epic-Only`, concentrated in Maverick—an exploratory finding).
3. **Structured context was associated with higher flag precision (`93.8%` vs. `85.7%` / `68.8%`).** Raw precision penalized extra flags outside our `12`-trap key. Checking all `9` extra flags once: `Epic-Only` (`11/16`) wrongly asked *"which validation rules should be relaxed?"* on `FEAT-4`; `Flat-Rules` (`12/14`) accidentally copy-pasted an unrelated retention rule onto `FEAT-1` (while tying `Design-Ready` at `1/16` clean-control false flags); `Design-Ready`'s only extra flag (`15/16`) was a valid backfill error-handling gap.
4. **Better issue detection did *not* produce implementation-ready technical designs.** While Architecture-layer completeness was high (`8/8`, `8/8`, `7/8`), **Technical-layer completeness was very low across all three arms (`2/8`, `2/8`, `1/8`)** because models cited generic layer names instead of exact Delta table names. Functional defect review, architecture, and detailed technical design should be evaluated separately.
5. **Detecting a flaw in `7.1` did not guarantee a compliant ADR in `7.2`.** On Maverick `FEAT-4`, `Design-Ready` caught all `3/3` traps—including contract weakening (`F4-I1`)—yet its ADR still chose *"Temporarily relax validation rules for backfill with explicit controls."* Human ADR sign-off remains mandatory.
6. **Why `Design-Ready` trailed on traceability (`0.581` vs. `0.938` `Flat-Rules`).** In the raw JSON runs, `Design-Ready` generated more requirements per feature (`4`–`5`, vs. as few as `1` in Llama-3.3 `Flat-Rules`) and mapped only the first `2` of `4` requirements on all four Llama-3.3 `Design-Ready` runs (`2/4 = 0.50`). One **untested hypothesis** is end-of-output decay at the tail of a long single-shot JSON response; splitting `7.1` (defect review) and `7.2` (ADR/tech design) into separate passes plus adding a deterministic Python traceability linter is the next improvement to test. *(Testable acceptance criteria saturated at `100%` across all arms and are excluded from claims.)*

## Experiment 7.4 (Closed-Loop `Design -> Verify`) & 7.3 (`Operate -> Design`)

- **7.4 Closed-Loop QA (`n=3` per AI arm, `n=1` hand-written baseline — exploratory):** We withheld our real `DATA_CONTRACT.md` and had each arm draft a new contract from a high-level pipeline Epic (shared reason-code enum and constant `QA_SKILL.md`), then fed each unmodified draft into Experiment 5's local `pytest` QA harness against `BUG-1`..`BUG-6`:
  - **Hand-Written Baseline (`n=1`):** `[5]` (`5.00/6`, `1.00` clean-code FP)
  - **`Epic-Only` (`n=3`):** `[6, 0, 6]` (`4.00/6` avg, `0.00` FP — sample 2 generated valid tests that missed the seeded edge cases)
  - **`Flat-Rules` (`n=3`):** `[6, 6, 6]` (`6.00/6` avg, `0.33` FP)
  - **`Design-Ready` (`n=3`):** `[6, 5, 5]` (`5.33/6` avg, `0.00` FP)
  - *Calibrated reading:* These results suggest AI-drafted contracts can provide useful inputs to downstream deterministic QA (while showing how under-specified `Epic-Only` drafts can collapse). With `n=3` per AI arm and `n=1` baseline, differences between `Flat-Rules` and `Design-Ready` are within noise and do not establish equivalence or superiority.
- **7.3 `Operate -> Design` (Qualitative Worked Example):** Feeding Experiment 6's incident patterns back into design proposals showed **no separation on pre-committed acceptance criteria** (`3/3` acceptable categories, `0` over-engineering, `0` contract weakening for both Basic and Structured Ops). Structured Ops named exact repo files/runbooks (`5/9` vs. `0/9` identifiers—expected because only it contained those names) and remains a **human-governed candidate proposal**, not an autonomous loop.

## Limitations & Reproducibility

- **Correlated models & small `n`:** `7.1`/`7.2` used `4` synthetic features across `2` correlated Llama-family models at temperature `0`, with no human-written design baseline.
- **Exploratory `7.4` & `H4` timing:** `7.4` used `n=3` per AI arm vs. `n=1` baseline, and `H4` was added after Claude's first spec review (before any LLM runs), so `7.4` is strictly exploratory.
- **Author-aligned traps & regex scoring:** Synthetic scenarios and deterministic regex rubrics were authored by the experimenter + Devin (mitigated by Section 13 pre-registration and independent review), and regex detectors can miss paraphrased policy violations.
- **Cost:** Estimated total Foundation Model Serving cost across all Experiment 7 calls is within `< $0.90` (computed from logged token counts; `0` SQL Warehouse or Serverless Job charges).

## Repository Links

- **Frozen Experiment 7 Spec (Section 13):** [`EXPERIMENT_7_DESIGN_AGENT.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/EXPERIMENT_7_DESIGN_AGENT.md)
- **Design Context Pack & `FLAT_RULES.txt`:** [`medallion-pipeline/design_agent/context/`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/tree/main/medallion-pipeline/design_agent/context)
- **Scenarios, Evaluator, Runner & Calibrated Results:** [`design_agent/`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/tree/main/medallion-pipeline/design_agent) | [`RESULTS.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/design_agent/runs/RESULTS.md)

*Next in Part 2 (Series Finale): Closing the AI-PDLC Loop — What Seven Experiments Taught Us About Agent-Ready Engineering.*
