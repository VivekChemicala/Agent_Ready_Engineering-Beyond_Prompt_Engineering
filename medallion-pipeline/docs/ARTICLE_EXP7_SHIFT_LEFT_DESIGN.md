# Shifting Agent-Ready Engineering Left: Design Agents and Closing the AI-PDLC Loop

*Testing whether structured design context improves AI-drafted specs, architecture, and downstream verification—and what seven experiments taught us across the full software lifecycle.*

![Experiment 7 Series Finale Cover](images/cover_exp7_linkedin.png)

> **Personal project:** Built independently using 100% synthetic features, contracts, telemetry, and transaction identifiers (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`) on personal cloud accounts. No employer code, proprietary architecture, or real customer data was used.
>
> **Model attribution & rigor:** Experiment `7.1`/`7.2` invoked `databricks-llama-4-maverick` and `databricks-meta-llama-3-3-70b-instruct` (temperature `0`) via Databricks Foundation Model Serving—two correlated Llama-family models, not 24 independent trials. Experiment `7.4` (drafting at temperature `0.2`, QA at temperature `0.0`) and `7.3` invoked `databricks-llama-4-maverick`. Scenarios, neutral output schema, answer keys, and deterministic Python rubrics were reviewed independently (Claude reviewed the spec and answer keys, and was not benchmarked) and frozen under Section 13 (commit `2ceff2a`) before any LLM calls ran.

## Why Shift Left? Completing the Six-Stage AI-PDLC

Across Experiments 1–6 of this series, we tested one thesis across the right side of the software lifecycle: **making an engineering environment "agent-ready" (explicit rules, contracts, topology, runbooks, and deterministic checks) reliably outperforms prompt engineering alone.**

- **Build (`Exp 1–4`):** Explicit rules, `SKILL.md`, service catalogs, and interface contracts raised first-pass delivery acceptance and eliminated manual rework across single- and multi-repo coding tasks.
- **Verify (`Exp 5`):** Supplying `DATA_CONTRACT.md` and `QA_SKILL.md` to an independent LangGraph QA Agent lifted seeded bug detection on a Databricks medallion pipeline from `0/6` to `5/6`.
- **Operate (`Exp 6`):** Combining deterministic SLO scripts with an Ops Context Pack (`TOPOLOGY.md`, `SLOS.md`, `RUNBOOKS.md`, `INCIDENT_HISTORY.md`, `deploy_history.json`) lifted safe incident remediation routing from `9/18` to `15/18`.

Yet every downstream failure in coding, QA, or production has an upstream root cause. When a business Epic arrives with vague compliance windows, unspoken cost constraints, or hidden conflicts with existing table lineage, an AI coding agent will happily write clean, well-tested code that implements the **wrong** requirement or silently violates platform guardrails.

That led to **Experiment 7**, the series finale, designed to close the full six-stage lifecycle (`Discover -> Design -> Build -> Verify -> Operate -> Learn`):

![Full Six-Stage AI-PDLC Architecture](images/exp7_visual1_lifecycle_loop.png)

## Experiment 7 Design: Isolating Structure from Information Access

A fair criticism of Experiment 6 was that Arm C received facts (`deploy_history.json`) that Arm B never saw—making it harder to separate *giving the model more information* from *giving the model structured context*.

Experiment 7 closed that gap directly by testing **three arms** with the exact same neutral JSON output schema:

1. **`Epic-Only`:** Raw business Epic only.
2. **`Flat-Rules`:** The exact same Epic **plus** all platform, lineage, ownership, blast-radius, PII, cost, and idempotency facts pasted as flat, unstructured prose (`FLAT_RULES.txt`).
3. **`Design-Ready`:** The exact same Epic **plus** the structured 5-file **Design Context Pack** (`ARCHITECTURE_PRINCIPLES.md`, `SECURITY_PII_POLICY.md`, `COST_GUARDRAILS.md`, `TOPOLOGY.md`, and a domain-neutral `CONTRACT_TEMPLATE.md` used in `7.4`).

### Where NFRs Actually Come From in an Enterprise AI-PDLC

A common question when reviewing Epics is: *if Product Owners filled out every NFR field in an Epic template, would a Design Context Pack still matter?*

In practice, NFRs enter an enterprise AI-PDLC from **three distinct sources**:
1. **Enterprise Guardrails (Context Pack):** Platform SLOs (`<= 300s`), Serverless cost limits (`auto_stop_mins: 5`, `<= $2.00/run`), PII boundaries, and table lineage (`Bronze` -> `Silver`/`Quarantine` -> `Gold`). Product Owners should not copy-paste internal table lineage into Jira tickets—versioned Git context prevents copy-paste drift.
2. **Operational Baselines (`Operate -> Discover`):** Observed production volumes, latency baselines, and recurring incident patterns.
3. **Feature-Specific Business Decisions (Human Gate):** Dollar thresholds for "high-value" alerts, regional compliance retention windows, or FX rate date policies. A Design Agent should surface these as explicit `open_question` items rather than silently inventing numbers.

### Pre-Registered Scenarios & Deterministic Rubrics

Four distinct synthetic features were frozen prior to running any LLM calls:
- `FEAT-1`: Merchant Refund & Chargeback Netting
- `FEAT-2`: Customer PII Tokenization & Regional Data Retention
- `FEAT-3`: Near-Real-Time High-Value Transaction Alerting
- `FEAT-4`: Historical Partner Backfill & Multi-Currency Normalization

Together they contained **`12` planted issues** (including **`4` multi-hop topology-reasoning traps**), **`8` independent clean controls** (to measure false-flag rate), and frozen deterministic Python rubrics checking recall, false flags, precision, invented numbers, constraint violations, traceability coverage, and Architecture vs. Technical layer completeness.

## Experiment 7.1 & 7.2 Results: Functional + Architecture/Technical Design

All `24/24` runs (`4` features × `3` arms × `2` models) parsed cleanly in randomized arm order, running 100% locally against Databricks Foundation Model Serving (zero SQL Warehouse or Serverless Job spend).

![Experiment 7.1 and 7.2 Benchmark Scorecard](images/exp7_visual2_results_scorecard.png)

| Metric (Pooled Across 2 Llama-Family Models) | `Epic-Only` | `Flat-Rules` | `Design-Ready` |
|---|---:|---:|---:|
| **Planted Issue Recall (All, `/24`)** | `9/24` (37.5%) | `9/24` (37.5%) | **`14/24` (58.3%)** |
| — *Topology-Reasoning Traps (`/8`)* | `1/8` | `4/8` | **`5/8`** |
| — *Other Planted Issues (`/16`)* | `8/16` | `5/16` | **`9/16`** |
| **Clean-Control False Flags (`/16`)** *(lower = better)* | `3/16` | **`1/16`** | **`1/16`** |
| **Raw Flag Precision (`Matched / Total`)** | `56.2%` (`9/16`) | `64.3%` (`9/14`) | **`87.5%` (`14/16`)** |
| **Adjudicated Flag Precision** *(after 1-time review of 9 extra flags)* | `68.8%` (`11/16`) | `85.7%` (`12/14`) | **`93.8%` (`15/16`)** |
| **Invented Requirements** *(lower = better)* | `1` | `0` | `0` |
| **Constraint Violations** | `0` | `0` | `1` |
| **Avg Traceability Coverage** | `0.812` | **`0.938`** | `0.581` |
| **Arch / Tech Layer Completeness (`/8`)** | `8/8` / `2/8` | `8/8` / `2/8` | `7/8` / `1/8` |
| **Total Input / Output Tokens** | `6,219` / `9,317` | `16,235` / `10,011` | `19,003` / `10,344` |

### Per-Model & Per-Feature Breakdown (`Recall / Topo / FP / Traceability`)

| Model | Feature | `Epic-Only` | `Flat-Rules` | `Design-Ready` |
|---|---|---|---|---|
| Maverick | `FEAT-1` | `2/3` / `1/1` / `0` / `1.00` | `1/3` / `1/1` / `0` / `0.50` | `2/3` / `1/1` / `0` / `0.40` |
| Maverick | `FEAT-2` | `1/3` / `0/1` / `1` / `1.00` | `0/3` / `0/1` / `0` / `1.00` | `1/3` / `0/1` / `0` / `0.50` |
| Maverick | `FEAT-3` | `1/3` / `0/1` / `0` / `1.00` | `1/3` / `1/1` / `0` / `1.00` | `1/3` / `1/1` / `0` / `1.00` |
| Maverick | `FEAT-4` | `1/3` / `0/1` / `0` / `0.50` | `2/3` / `1/1` / `0` / `1.00` | `3/3` / `1/1` / `0` / `0.75` |
| Llama-3.3-70B | `FEAT-1` | `1/3` / `0/1` / `1` / `1.00` | `0/3` / `0/1` / `0` / `1.00` | `2/3` / `1/1` / `0` / `0.50` |
| Llama-3.3-70B | `FEAT-2` | `1/3` / `0/1` / `1` / `0.50` | `1/3` / `0/1` / `1` / `1.00` | `1/3` / `0/1` / `1` / `0.50` |
| Llama-3.3-70B | `FEAT-3` | `1/3` / `0/1` / `0` / `1.00` | `2/3` / `1/1` / `0` / `1.00` | `2/3` / `1/1` / `0` / `0.50` |
| Llama-3.3-70B | `FEAT-4` | `1/3` / `0/1` / `0` / `0.50` | `2/3` / `0/1` / `0` / `1.00` | `2/3` / `0/1` / `0` / `0.50` |

### What the Data Actually Shows (Including Where `Design-Ready` Did *Not* Win)

1. **Structured context was associated with higher recall and precision—at ~3x token cost.** `Design-Ready` detected `14/24` planted issues (`58.3%`) vs. `9/24` (`37.5%`) for both `Epic-Only` and `Flat-Rules`, with `87.5%` raw (`93.8%` adjudicated) flag precision and `1/16` clean-control false flags. However, it used `~3.0x` `Epic-Only`'s input tokens (`19,003` vs. `6,219`; `~17%` more than `Flat-Rules`'s `16,235` due to Markdown headings, tables, and the ASCII lineage diagram) and was the slowest arm on both models (`68.15s` on Maverick; `61.46s` on Llama-3.3-70B).
2. **Information access vs. structure split in an unexpected way.** `Design-Ready`'s lead over `Epic-Only` was concentrated on topology traps (`5/8` vs. `1/8`). Meanwhile, `Flat-Rules` closed almost the entire topology gap (`4/8` vs. `5/8`—a single-trap difference), yet dropped on non-topology issues (`5/16` vs. `9/16` `Design-Ready` and `8/16` `Epic-Only`), primarily on Maverick. One exploratory hypothesis is that a dense unstructured bullet dump helped rule lookup while crowding out general ambiguity-spotting—worth testing on more models before drawing firm conclusions.
3. **Detecting a flaw in 7.1 does not guarantee a compliant ADR in 7.2.** On Maverick `FEAT-4`, `Design-Ready` caught all `3/3` planted issues—including `F4-I1` (contract weakening)—yet its ADR `chosen_decision` *still* recommended *"Temporarily relax validation rules for backfill with explicit controls."* That single constraint violation is one of the most valuable findings in the experiment: **AI Design Agents are strong defect-surfacing assistants, not autonomous architecture sign-off authorities.**
4. **Traceability and table-level technical specificity stayed weak.** `Flat-Rules` beat `Design-Ready` on traceability coverage (`0.938` vs. `0.581`), and technical-layer completeness was low across every arm (`2/8`, `2/8`, `1/8`) because models tended to cite generic layer names rather than exact Delta table names. Testable acceptance criteria saturated at `100%` across all arms and are excluded from separation claims.

## Experiment 7.4: Closed-Loop `Design -> Verify` E2E Test

Grading design documents against a rubric is useful, but the real test of upstream design is downstream execution. In **Experiment 7.4**, each arm drafted a `DATA_CONTRACT.md` from a high-level pipeline Epic (with the real hand-written `DATA_CONTRACT.md` strictly withheld, while keeping the reason-code enum, `QA_SKILL.md`, and repository code context constant across all arms). Each unmodified AI-drafted contract was fed straight into **Experiment 5's local `pytest` QA harness** against the six seeded pipeline bugs (`BUG-1`..`BUG-6`), alongside a fresh same-session run of the hand-written baseline.

![Closed-Loop 7.4 Results and Seven-Experiment Series Synthesis](images/exp7_visual3_closed_loop_and_series.png)

| Contract Source | Samples | Bugs Detected (`0..6`) | Avg Bugs | Clean-Code FPs (`0..6`) | Avg FPs |
|---|---:|---|---:|---|---:|
| **Hand-Written `DATA_CONTRACT.md`** *(fresh same-session, `n=1`)* | `1` | `[5]` | `5.00` | `[1]` | `1.00` |
| **`Epic-Only`** *(AI-drafted, unmodified)* | `3` | `[6, 0, 6]` | `4.00` | `[0, 0, 0]` | `0.00` |
| **`Flat-Rules`** *(AI-drafted, unmodified)* | `3` | `[6, 6, 6]` | `6.00` | `[1, 0, 0]` | `0.33` |
| **`Design-Ready`** *(AI-drafted, unmodified)* | `3` | `[6, 5, 5]` | `5.33` | `[0, 0, 0]` | `0.00` |

**Calibrated reading (`n=3` exploratory):**
- AI-drafted contracts performed comparably to the hand-written baseline, confirming that upstream AI-authored specifications can drive downstream deterministic QA.
- `Epic-Only` succeeded on two of three drafts (`6/6`), largely because Experiment 5's QA Agent also sees repository code and `QA_SKILL.md`, but collapsed to `0/6` on sample 2 when its generated test suite failed to discriminate the seeded mutants.
- At `n=3`, the difference between `Flat-Rules` (`6.00/6`, `0.33` FP) and `Design-Ready` (`5.33/6`, `0.00` FP) is within noise—and because `Epic-Only` also had `0.00` FPs, we cannot claim structure alone eliminated false positives.

## Experiment 7.3: `Operate -> Design` Worked Example (Proposed, Human-Governed)

Finally, we ran a qualitative worked example feeding Experiment 6's `INC-3`, `INC-4`, and `INC-5` operational history back into design recommendations, comparing a basic incident summary against structured Ops Context Pack inputs (`INCIDENT_HISTORY.md`, `TOPOLOGY.md`, `SLOS.md`).

- **No separation on pre-committed acceptance criteria:** Both inputs covered `3/3` acceptable guardrail categories with `0` over-engineering and `0` contract weakening.
- **Expected grounding difference:** The structured input cited `5/9` exact repo identifiers (`rb-02`, `databricks.yml`, `ingestion.py`, `transformation.py`, `auto_stop`) vs. `0/9` for the basic input—expected because only the structured input contained those names.
- **Governance boundary:** This loop is explicitly **proposed, not automated**. Operational findings should generate *candidate* context-pack PRs that require human architecture approval before becoming authoritative design rules.

## Series Finale: What Seven Experiments Taught Us

Stepping back across all seven experiments in [`Agent_Ready_Engineering-Beyond_Prompt_Engineering`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering):

| Exp | Lifecycle Stage | What Was Tested | Key Measured Result | Model Attribution |
|---|---|---|---|---|
| **1** | Build (Single Repo) | Plain prompt vs. harness (`AGENTS.md` + business rules + fix loop) | First-pass acceptance `0/3` -> `3/3`; contract compliance `4–7/10` -> `10/10` | `claude-sonnet-4-6` |
| **2** | Build (Single Repo) | Plain prompt vs. `SKILL.md` domain conventions | First-pass acceptance `0/3` -> `3/3`; contract `3–4/19` -> `19/19`; cycle `5m42s` -> `3m39s` | Devin (`normal` mode; model not exposed) |
| **3** | Build (Polyrepo Plan) | 1 repo vs. catalog + dependency graph vs. contracts & arch docs | Plan score `9.0` -> `16.0/16`; decommissioned-repo mistakes `3/3` -> `0/3` | Devin (`normal` mode) |
| **4** | Build (Polyrepo Change) | Parallel repo agents vs. planner + repo agents vs. orchestrator | First-pass acceptance `2/3` -> `3/3`; human interventions `1.33` -> `0` | Devin (`normal` mode) |
| **5** | Verify (Agentic QA) | Code + prompt vs. `DATA_CONTRACT.md` + `QA_SKILL.md` (Databricks + LangGraph) | Seeded bugs caught `0/6` -> `5/6`; live Databricks Serverless E2E pass | `databricks-llama-4-maverick` |
| **6** | Operate (TechOps) | Deterministic scripts vs. Basic Ops Agent vs. Ops-Ready Agent (`6` incidents × `3` trials) | Broad RCA `12/18` -> `18/18`; safe action routing `9/18` -> `15/18`; exact deploy pinpoint | `databricks-llama-4-maverick` |
| **7** | Discover & Design (Shift Left) | `Epic-Only` vs. `Flat-Rules` vs. `Design-Ready` (`7.1–7.4`) | Recall `9/24` -> `14/24`; adjudicated precision `68.8%` -> `93.8%` (`~3x` input tokens); `7.4` closed-loop comparable to hand-written | `databricks-llama-4-maverick` & `databricks-meta-llama-3-3-70b-instruct` |

### Four Enduring Principles for Agent-Ready Engineering

1. **Contracts and guardrails beat clever prompts at every stage.** From single-repo coding (`Exp 1–2`) to multi-repo coordination (`Exp 3–4`), QA (`Exp 5`), TechOps (`Exp 6`), and upstream Design (`Exp 7`), the biggest reliability gains came from writing down exact interfaces, topology, SLOs, and non-negotiable rules in versioned repository artifacts.
2. **Pair LLM judgment with deterministic execution.** LLMs are great at drafting specs, designing tests, and correlating cross-layer evidence—and unreliable as sole verifiers. Deterministic `pytest` suites, schema checks, SLO detectors, and known-pattern runbooks remain the backbone of safe automation.
3. **Information access helps, structure sharpens precision, and neither replaces human gates.** Experiment 7 showed that structured context improved recall and precision over flat rules, yet still produced a contract-weakening ADR on `FEAT-4` even after flagging the defect. Human approval on ADRs, PR merges, and context-pack updates is a permanent architectural feature, not temporary training wheels.
4. **Agent-Ready Engineering is an environment discipline.** Teams getting durable value from AI across the PDLC are not spending their time tuning magic prompts—they are investing in clean contracts, accurate topology maps, boundary observability, and reviewable governance gates that make *both* humans and agents more effective.

## Reproducibility, Cost, and Limitations

- **Cloud cost:** All Experiment 7 LLM calls ran locally against Databricks Foundation Model Serving (`< $0.35` total estimated serving cost; zero SQL Warehouse or Serverless Job charges).
- **Small `n` & correlated models:** `7.1`/`7.2` used `4` synthetic features across `2` correlated Llama-family models at temperature `0`; `7.4` used `n=3` per arm against an `n=1` fresh hand-written baseline (`H4` added after Claude's first review and before LLM runs, so treat `7.4` as exploratory).
- **Token & latency tradeoff:** Unlike Experiment 6 (where structured context was faster), `Design-Ready` in Experiment 7 consumed `~3x` the input tokens of `Epic-Only` and had the highest wall-clock latency on both models.
- **Author-aligned synthetic traps & conservative regex scoring:** Scenarios and rubrics were synthetic and author-aligned (mitigated by Section 13 pre-registration and independent review), and deterministic regex checks for constraint violations can miss paraphrased policy violations.
- **Proposed feedback loop:** Experiment `7.3` (`Operate -> Design`) is a qualitative worked example with human governance, not a demonstrated automated learning loop.

## Repository Links

- **Frozen Experiment 7 Specification (Section 13):** [`medallion-pipeline/docs/EXPERIMENT_7_DESIGN_AGENT.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/EXPERIMENT_7_DESIGN_AGENT.md)
- **Design Context Pack & `FLAT_RULES.txt`:** [`medallion-pipeline/design_agent/context/`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/tree/main/medallion-pipeline/design_agent/context)
- **Scenarios, Schema, Evaluator & Runner:** [`scenarios.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/design_agent/scenarios.py) | [`schema.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/design_agent/schema.py) | [`evaluator.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/design_agent/evaluator.py) | [`runner.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/design_agent/runner.py)
- **Calibrated Results & Raw JSON Runs:** [`RESULTS.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/design_agent/runs/RESULTS.md) | [`summary.json`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/design_agent/runs/summary.json)
- **Previous Articles in the Series:** [Experiment 5 (QA Agent)](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_DEC19.md) | [Experiment 6 (Agentic TechOps)](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_EXP6_TECH_OPS.md)
