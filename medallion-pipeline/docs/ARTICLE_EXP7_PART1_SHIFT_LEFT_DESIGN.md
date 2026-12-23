# Shifting Agent-Ready Engineering Left: Testing AI Design Agents in Discovery and Design

*Testing whether structured design context improves AI-drafted specs, architecture, and downstream verification—and why AI is a force multiplier, not an autopilot.*

![Experiment 7 Cover](images/cover_exp7_linkedin.png)

> **Bottom line:** Structured design context raised planted-issue recall (`9/24` -> `14/24`) and flag precision (`56.2%` -> `87.5%` raw; `68.8%` -> `93.8%` post-hoc adjudicated), plain-text rules closed most of the topology gap (`4/8` vs. `5/8`), and no arm scored well on exact technical-layer completeness (`1–2/8`) or produced a reliably compliant ADR without human review.
>
> **Personal project:** Built independently using 100% synthetic features, contracts, telemetry, and placeholder identifiers (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`) on personal cloud accounts. No employer code, proprietary architecture, or real customer data was used.
>
> **Authorship, model attribution & rigor:** The scenarios, answer keys, and deterministic Python rubrics were authored by the experimenter with Devin, independently reviewed by Claude before any runs, and frozen via the [pre-run review gate](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/EXPERIMENT_7_DESIGN_AGENT.md) (commit `2ceff2a`). Experiment `7.1`/`7.2` invoked `databricks-llama-4-maverick` and `databricks-meta-llama-3-3-70b-instruct` (temperature `0`, single run per cell) via Databricks Foundation Model Serving—two correlated Llama-family models, not 24 independent trials. Experiment `7.4` (drafting temp `0.2`, QA temp `0.0`) and `7.3` invoked `databricks-llama-4-maverick`.

## Why Shift Left Into Discovery & Design?

In Experiments 1–6, we tested **Agent-Ready Engineering** across Coding, QA, and TechOps. Many downstream failures originate in upstream requirements, design, or context gaps: when a business Epic arrives with vague compliance windows or hidden conflicts with existing table lineage, coding agents can easily build clean, well-tested code for the **wrong** design. *(Note: in this experiment, "Discover" specifically tests requirements readiness and conflict review—not product ideation or opportunity discovery.)*

A fair critique of Experiment 6 was that Arm C received deployment history that Arm B never saw, mixing *information access* with *context structure*. **Experiment 7** separated those two variables directly across **three arms**. All three arms used the same neutral JSON output schema and deterministic scoring rubric; only the context supplied to the model changed:

1. **`Epic-Only`:** Raw business Epic only.
2. **`Flat-Rules`:** Exact same Epic + all platform, lineage, ownership, blast-radius, PII, cost, and idempotency facts pasted as flat unstructured prose (`FLAT_RULES.txt`).
3. **`Design-Ready`:** Exact same Epic + the structured 5-file **Design Context Pack** (`ARCHITECTURE_PRINCIPLES.md`, `SECURITY_PII_POLICY.md`, `COST_GUARDRAILS.md`, `TOPOLOGY.md`, and a domain-neutral `CONTRACT_TEMPLATE.md` used in `7.4`).

**Why Llama-family models?** First, for continuity with Experiments 5 and 6 on Databricks Foundation Model Serving, keeping serving cost low (`~$0.10–$0.25` estimated from `104,214` logged design-agent tokens plus `10` inner QA calls, well under our `< $0.90` budget ceiling, with `$0` SQL Warehouse charges). Second, using non-Claude models reduces direct model-family overlap with Claude, which reviewed the experiment specification and answer keys—though scoring was deterministic Python and using Llama does *not* eliminate author-aligned evaluation risk. Cross-family frontier models (e.g., GPT or Gemini) are natural follow-up alternatives.

## Where Requirements, Constraints, and NFRs Come From (Architectural Perspective)

A common question is: *if Product Owners filled out complete Epic templates, would a Design Context Pack still matter?* In enterprise environments, requirements and constraints arrive from **three distinct sources**:
1. **Enterprise Guardrails (Versioned Context Pack):** Platform SLOs (`<= 300s`), Serverless cost limits (`auto_stop_mins: 5`, `<= $2.00/run`), PII boundaries, and table lineage live in Git—not copy-pasted into Jira tickets where they drift out of date.
2. **Operational Baselines (`Operate -> Discover`):** Production volumes, latency baselines, and recurring incident history ground capacity and deployment guardrails.
3. **Feature-Specific Business & Policy Decisions (Human Gate):** Dollar thresholds for "high-value" alerts, regional compliance retention windows, and FX rate date rules belong to Product, Risk, and Compliance—surfaced as `open_question`, never silently invented by an LLM.

## The Four Epics: Traps vs. Clean Requirements

![The Four Epics: Planted Traps vs. Clean Requirements](images/exp7_visual4_traps_vs_clean.png)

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
| **Raw / Post-Hoc Adjudicated Precision** | `56.2%` / `68.8%` | `64.3%` / `85.7%` | **`87.5%` / `93.8%`** |
| **Invented Requirements / Constraint Violations** | `1` / `0` | `0` / `0` | `0` / `1` |
| **Avg Traceability Coverage** | `0.812` | **`0.938`** | `0.581` |
| **Arch / Tech Layer Completeness (`/8`)** | `8/8` / `2/8` | `8/8` / `2/8` | `7/8` / `1/8` |
| **Total Input / Output Tokens** | `6,219` / `9,317` | `16,235` / `10,011` | `19,003` / `10,344` |

### What the Data Actually Shows (Including Where `Design-Ready` Did *Not* Win)

1. **AI is a force multiplier, not an autopilot.** `Design-Ready` lifted planted-issue recall from `37.5%` (`9/24`) to `58.3%` (`14/24`), at `3.06x` `Epic-Only`'s input tokens (`1.17x` `Flat-Rules`, due to Markdown headings, tables, and the ASCII lineage diagram) and modestly slower latency (~4–6% slower than `Flat-Rules` on single runs: `68.15s` vs. `64.02s` on Maverick; `61.46s` vs. `58.81s` on Llama-3.3). Crucially, it still missed **`10/24` traps**—especially subtle multi-hop omissions (such as customer erasure breaking historical Gold `unique_customers` aggregates in `FEAT-2`, or duplicate-alert idempotency in `FEAT-3`).
2. **Information access vs. structure split unexpectedly.** `Design-Ready`'s lead over `Epic-Only` was concentrated on topology traps (`5/8` vs. `1/8`). Meanwhile, `Flat-Rules` nearly closed the topology gap (`4/8` vs. `5/8`—a single trap), yet dropped on non-topology issues (`5/16` vs. `9/16` `Design-Ready` and `8/16` `Epic-Only`, concentrated in Maverick—an exploratory finding).
3. **Structured context was associated with higher flag precision (`87.5%` raw / `93.8%` post-hoc adjudicated vs. `64.3%` / `85.7%` for `Flat-Rules` and `56.2%` / `68.8%` for `Epic-Only`).** Raw precision counted only flags matching our `12`-trap key. After seeing the runs, I reviewed the `9` unmatched extra flags once with Devin (a post-hoc check) against whether each flag identified a genuine Epic omission/conflict versus an irrelevant or wrong claim: `Epic-Only` (`11/16`) wrongly asked *"which validation rules should be relaxed?"* on `FEAT-4`; `Flat-Rules` (`12/14`) accidentally copy-pasted an unrelated retention rule onto `FEAT-1` (while tying `Design-Ready` at `1/16` clean-control false flags); `Design-Ready`'s only extra flag (`15/16`) was a valid backfill error-handling gap.
4. **Better issue detection did *not* translate into high technical-layer completeness.** Architecture-layer completeness was high (`8/8`, `8/8`, `7/8`), but every arm scored low on the rubric's technical-layer completeness check (`2/8`, `2/8`, `1/8`). Models frequently referenced generic architectural layers instead of exact Delta table names. That low score may partly reflect rubric strictness requiring exact table identifiers, yet the practical distinction holds: identifying design risks is not the same as producing a complete engineering specification, so functional design, architecture, and detailed technical design need separate evaluation criteria.
5. **Detecting a flaw in `7.1` did not guarantee a compliant ADR in `7.2`.** On Maverick `FEAT-4`, `Design-Ready` caught all `3/3` traps—including contract weakening (`F4-I1`)—yet its ADR still chose *"Temporarily relax validation rules for backfill with explicit controls."* Human ADR sign-off remains mandatory.
6. **More structured context did not guarantee better traceability.** `Design-Ready` generated more requirements per feature (`4`–`5`, compared with as few as `1` in Llama-3.3 `Flat-Rules`), yet its average traceability coverage was lower (`0.581` vs. `0.938`). All four Llama-3.3 `Design-Ready` runs mapped only the first `2` of `4` requirements. One **untested hypothesis** is that traceability mapping degraded near the end of long, single-shot JSON responses. Separating defect analysis from ADR and technical-design generation, then applying a deterministic Python traceability linter, is a potential next experiment—not a demonstrated fix. *(Testable acceptance criteria saturated at `100%` across all arms and are excluded from claims.)*

## Experiment 7.4 (Closed-Loop `Design -> Verify`) & 7.3 (`Operate -> Design`)

![Experiment 7.4 Closed-Loop QA Validation and Experiment 7.3 Operate to Design Worked Example](images/exp7_visual5_exp74_and_73.png)

- **7.4 Closed-Loop QA (`n=3` per AI arm, `n=1` hand-written baseline — exploratory):** We withheld our real `DATA_CONTRACT.md` and had each arm draft a new contract from a high-level pipeline Epic (shared reason-code enum and constant `QA_SKILL.md`), then fed each unmodified draft into Experiment 5's local `pytest` QA harness against `BUG-1`..`BUG-6`. **Key confound:** Experiment 5's QA Agent also reads the repository source code and `QA_SKILL.md`, which explains why even under-specified `Epic-Only` drafts often succeeded:
  - **Hand-Written Baseline (`n=1`):** `[5]` (`5.00/6`, `1.00` clean-code FP)
  - **`Epic-Only` (`n=3`):** `[6, 0, 6]` (`4.00/6` avg, `0.00` FP — logged `sample 2` generated `6` tests with `0` clean-code false positives and `0` retries, but none exercised the edge cases triggering `BUG-1`..`BUG-6`)
  - **`Flat-Rules` (`n=3`):** `[6, 6, 6]` (`6.00/6` avg, `0.33` FP)
  - **`Design-Ready` (`n=3`):** `[6, 5, 5]` (`5.33/6` avg, `0.00` FP)
  - *Calibrated reading:* These results suggest AI-drafted contracts can provide useful inputs to downstream deterministic QA. However, with only three samples per AI-generated arm and one hand-written baseline, the results are exploratory and do not establish equivalence or superiority; differences between `Flat-Rules` and `Design-Ready` should not be treated as statistically meaningful.
- **7.3 `Operate -> Design` (Qualitative Worked Example):** Feeding Experiment 6's incident patterns back into design proposals showed **no separation on pre-committed acceptance criteria** (`3/3` acceptable categories, `0` over-engineering, `0` contract weakening for both Basic and Structured Ops). Structured Ops named exact repo files/runbooks (`5/9` vs. `0/9` identifiers—expected because only it contained those names) and remains a **human-governed candidate proposal**, not an autonomous loop.

## Limitations & Reproducibility

- **Correlated models, single runs & small `n`:** `7.1`/`7.2` used `4` synthetic features across `2` correlated Llama-family models at temperature `0` (single run per cell, no variance estimate), with no human-written design baseline.
- **Exploratory `7.4` & `H4` timing:** `7.4` used `n=3` per AI arm vs. `n=1` baseline, and `H4` was added after Claude's first spec review (before any LLM runs), so `7.4` is strictly exploratory.
- **Author-aligned traps, post-hoc adjudication & regex scoring:** Synthetic scenarios and deterministic regex rubrics were authored by the experimenter + Devin (mitigated by the pre-run review gate and independent review by Claude), the `9` unmatched flags were adjudicated post hoc, and regex detectors can miss paraphrased policy violations.
- **Token totals & cost:** Logged design-agent tokens totaled `104,214` (`61,238` input + `42,976` output across `PILOT-1`, `7.1`/`7.2`'s `71,129` tokens, `7.3`, and `7.4` drafting), plus `10` inner Experiment 5 QA calls—an estimated `~$0.10–$0.25` in pay-per-token Foundation Model Serving cost (well within our `< $0.90` budget ceiling; `$0` SQL Warehouse or Serverless Job charges).

## Repository Links

- **Frozen Experiment 7 Spec (Pre-Run Review Gate):** [`EXPERIMENT_7_DESIGN_AGENT.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/EXPERIMENT_7_DESIGN_AGENT.md)
- **Design Context Pack & `FLAT_RULES.txt`:** [`medallion-pipeline/design_agent/context/`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/tree/main/medallion-pipeline/design_agent/context)
- **Scenarios, Evaluator, Runner & Calibrated Results:** [`design_agent/`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/tree/main/medallion-pipeline/design_agent) | [`RESULTS.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/design_agent/runs/RESULTS.md)

*Next: the series finale — Closing the AI-PDLC Loop: What Seven Experiments Taught Us About Agent-Ready Engineering. We will step back from the individual experiments and examine what they collectively tell us about preparing engineering environments for agents across the software lifecycle.*
