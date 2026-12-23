# Closing the AI-PDLC Loop (Part 2): What Seven Experiments Taught Us About Agent-Ready Engineering

*Synthesizing seven hands-on experiments across Discover, Design, Build, Verify, and Operate—and four enduring rules for engineering teams.*

![Full Six-Stage AI-PDLC Architecture](images/exp7_visual1_lifecycle_loop.png)

> **Personal project:** All seven experiments in [`Agent_Ready_Engineering-Beyond_Prompt_Engineering`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering) used 100% synthetic datasets, synthetic business rules, and placeholder identifiers (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`) on personal cloud accounts.

## From Prompt Engineering to Full-Lifecycle Agent-Ready Engineering

In [Part 1](ARTICLE_EXP7_PART1_SHIFT_LEFT_DESIGN.md), we shifted left into **Discover & Design** (`Experiment 7`) and saw both the upside of structured context (`14/24` recall, `93.8%` adjudicated precision) and the real limits of AI-first workflows (missed multi-hop omissions, end-of-prompt traceability decay, and a contract-weakening ADR despite catching the flaw).

Stepping back across all **seven experiments**, the entire six-stage AI-PDLC (`Discover -> Design -> Build -> Verify -> Operate -> Learn`) tells one consistent story:

![Closed-Loop 7.4 and Seven-Experiment Series Synthesis](images/exp7_visual3_closed_loop_and_series.png)

| Exp | Stage | What Was Tested | Key Measured Result | Model Attribution |
|---|---|---|---|---|
| **1** | Build (Single Repo) | Plain prompt vs. `AGENTS.md` + rules + fix loop | First-pass acceptance `0/3` -> `3/3`; contract `4–7/10` -> `10/10` | `claude-sonnet-4-6` |
| **2** | Build (Single Repo) | Plain prompt vs. `SKILL.md` conventions | First-pass acceptance `0/3` -> `3/3`; contract `3–4/19` -> `19/19`; cycle `5m42s` -> `3m39s` | Devin (`normal` mode; model not exposed) |
| **3** | Build (Polyrepo Plan) | 1 repo vs. catalog + graph vs. contracts & arch docs | Plan score `9.0` -> `16.0/16`; decommissioned-repo errors `3/3` -> `0/3` | Devin (`normal` mode) |
| **4** | Build (Polyrepo Change) | Parallel agents vs. planner + agents vs. orchestrator | First-pass acceptance `2/3` -> `3/3`; human interventions `1.33` -> `0` | Devin (`normal` mode) |
| **5** | Verify (Agentic QA) | Code + prompt vs. `DATA_CONTRACT.md` + `QA_SKILL.md` | Seeded bugs caught `0/6` -> `5/6`; live Databricks Serverless E2E pass | `databricks-llama-4-maverick` |
| **6** | Operate (TechOps) | Det. scripts vs. Basic Ops Agent vs. Ops-Ready Agent | Broad RCA `12/18` -> `18/18`; safe routing `9/18` -> `15/18`; exact deploy pinpoint | `databricks-llama-4-maverick` |
| **7** | Discover & Design | `Epic-Only` vs. `Flat-Rules` vs. `Design-Ready` (`7.1–7.4`) | Recall `9/24` -> `14/24`; adjudicated precision `68.8%` -> `93.8%` (`~3x` tokens); `7.4` closed-loop comparable to hand-written | `databricks-llama-4-maverick` & `databricks-meta-llama-3-3-70b-instruct` |

## Where NFRs Actually Come From in an Enterprise AI-PDLC

A recurring question across the series is: *if Product Owners wrote perfect Epics, would context packs still matter?* No—because NFRs enter an enterprise lifecycle from **three distinct sources**:
1. **Enterprise Guardrails (Versioned Context Packs):** Platform SLOs, Serverless cost limits, PII boundaries, and table lineage live in Git, not copy-pasted into Jira tickets.
2. **Operational Baselines (`Operate -> Discover`):** Production volumes, latency baselines, and recurring incident patterns ground capacity and deploy guardrails in reality.
3. **Feature-Specific Business Decisions (Human Gate):** Dollar thresholds, regional compliance windows, and FX rules belong to Product/Risk/Compliance—surfaced as `open_question`, never silently guessed by an LLM.

## Four Enduring Principles for Engineering Teams

1. **Contracts and guardrails beat clever prompts at every stage.** Across coding, QA, TechOps, and design, the largest reliability gains came from writing down exact interfaces, topology, SLOs, and non-negotiable rules in versioned repository files.
2. **Pair LLM judgment with deterministic verification.** LLMs excel at drafting specs, designing test cases, and correlating cross-layer evidence—and fail as sole verifiers. Deterministic `pytest` suites, schema linters, SLO detectors, and known-pattern runbooks remain the backbone of safe automation.
3. **AI is a force multiplier, not an autopilot.** Even our strongest structured context still missed subtle multi-hop omissions and produced a contract-weakening ADR on `FEAT-4` after flagging the defect. Human approval gates on ADRs, PR merges, and context-pack updates are permanent architecture, not temporary training wheels.
4. **Agent-Ready Engineering is an environment discipline.** Teams winning with AI across the PDLC are not hunting for magic prompts—they are building clean contracts, accurate topology maps, boundary observability, and reviewable governance gates that make *both* humans and agents dramatically more reliable.

## Repository Links

- **Full Combined Article:** [`ARTICLE_EXP7_SHIFT_LEFT_DESIGN.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_EXP7_SHIFT_LEFT_DESIGN.md)
- **Part 1 (Experiment 7 Deep Dive):** [`ARTICLE_EXP7_PART1_SHIFT_LEFT_DESIGN.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_EXP7_PART1_SHIFT_LEFT_DESIGN.md)
- **Experiment 7 Spec & Results:** [`EXPERIMENT_7_DESIGN_AGENT.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/EXPERIMENT_7_DESIGN_AGENT.md) | [`RESULTS.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/design_agent/runs/RESULTS.md)
- **Earlier Series Articles:** [Experiment 5 (QA Agent)](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_DEC19.md) | [Experiment 6 (Agentic TechOps)](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_EXP6_TECH_OPS.md)
