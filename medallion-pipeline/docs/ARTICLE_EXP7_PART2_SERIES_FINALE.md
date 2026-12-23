# Closing the AI-PDLC Loop: What Seven Experiments Taught Us About Agent-Ready Engineering

*Synthesizing seven hands-on experiments across Discover, Design, Build, Verify, Operate, and Learn—what actually worked, what didn't, and where to start.*

![Proposed Six-Stage AI-PDLC Architecture](images/exp7_visual1_lifecycle_loop.png)

> **Personal project:** All seven experiments in [`Agent_Ready_Engineering-Beyond_Prompt_Engineering`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering) used 100% synthetic datasets, synthetic business rules, and placeholder identifiers (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`) on personal cloud accounts.

In the [Experiment 7 deep dive](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_EXP7_PART1_SHIFT_LEFT_DESIGN.md) *(replace with published LinkedIn URL once live)*, we tested AI Design Agents and saw both the upside of structured context (`14/24` recall, `87.5%` raw / `93.8%` post-hoc adjudicated precision) and the real boundaries of AI-first design (low technical-layer completeness, traceability decay, and a contract-weakening ADR even after catching the flaw).

Stepping back, this series tested **five stages** of software delivery—**Discover, Design, Build, Verify, and Operate**—and **proposed a sixth (`Learn`)** as a human-governed feedback loop. The six-stage lifecycle shown above is a conceptual model synthesized from our experiments and established software engineering practices, not a prescribed industry standard.

## Seven Experiments at a Glance

![Closed-Loop 7.4 and Seven-Experiment Series Synthesis](images/exp7_visual3_closed_loop_and_series.png)

| Exp | Stage | What Was Tested | Key Measured Result & Caveat | Model Attribution |
|---|---|---|---|---|
| **1** | Build (Single Repo) | Plain prompt vs. `AGENTS.md` + rules + fix loop | First-pass acceptance `0/3` -> `3/3`; contract `4–7/10` -> `10/10` (`3` trials/arm) | `claude-sonnet-4-6` |
| **2** | Build (Single Repo) | Plain prompt vs. `SKILL.md` domain conventions | First-pass acceptance `0/3` -> `3/3`; contract `3–4/19` -> `19/19`; cycle `5m42s` -> `3m39s` | Devin (`normal` mode; model not exposed) |
| **3** | Build (Polyrepo Plan) | 1 repo vs. catalog + graph vs. contracts & arch docs | Plan score `9.0` -> `16.0/16`; decommissioned-repo errors `3/3` -> `0/3` | Devin (`normal` mode) |
| **4** | Build (Polyrepo Change) | Parallel agents vs. planner + agents vs. orchestrator | First-pass acceptance `2/3` -> `3/3`; human interventions `1.33` -> `0` | Devin (`normal` mode) |
| **5** | Verify (Agentic QA) | Code + prompt vs. `DATA_CONTRACT.md` + `QA_SKILL.md` | Seeded bugs caught `0/6` -> `5/6`; live Databricks E2E pass (`n=1` per arm) | `databricks-llama-4-maverick` |
| **6** | Operate (TechOps) | Det. scripts vs. Basic Ops vs. Ops-Ready Agent | Broad RCA `12/18` -> `18/18`; safe routing `9/18` -> `15/18` *(confounded with `deploy_history.json` access)* | `databricks-llama-4-maverick` |
| **7** | Discover & Design | `Epic-Only` vs. `Flat-Rules` vs. `Design-Ready` (`7.1–7.4`) | Recall `9/24` -> `14/24`; adjudicated precision `68.8%` -> `93.8%` (`4` features, `2` correlated models; tech completeness `1–2/8`; exploratory `n=3` in `7.4` — see Part 1) | `databricks-llama-4-maverick` & `databricks-meta-llama-3-3-70b-instruct` |

## Four Enduring Principles

1. **Explicit contracts and guardrails outperform prompt-only approaches on structured delivery tasks.** Across coding (`Exp 1–4`), QA (`Exp 5`), and defect-surfacing in design (`Exp 7.1`), writing down exact schemas, reason codes, topology, and non-negotiable rules in versioned repository files produced the largest reliability gains—even though simpler tasks (`Exp 7.3` high-level proposals, `2` of `3` `Epic-Only` runs in `7.4`) showed that raw prompts can sometimes get partway there.
2. **Pair LLM judgment with deterministic verification.** LLMs excel at drafting specs, generating test cases, and correlating cross-layer incident evidence, but they are unreliable as sole verifiers. Deterministic `pytest` suites, schema linters, SLO detectors, and known-pattern runbooks remain the backbone of safe automation.
3. **Information access helps, structure sharpens precision, and neither replaces human gates.** Experiment 7 showed that flat rules closed most of the topology gap (`4/8` vs. `5/8`), structured context was associated with higher precision (`93.8%` vs. `85.7%`), and *neither* stopped Maverick from recommending a contract-weakening ADR after flagging the exact defect. Human sign-off on ADRs, PR merges, and context updates is permanent architecture.
4. **Agent-Ready Engineering is an environment discipline.** Preparing clean contracts, topology maps, boundary observability, and reviewable gates makes *both* human engineers and AI agents more reliable.

## The Proposed Feedback Loop (`Operate -> Design`)

In Experiment `7.3`, we modeled how recurring production incidents (schema drift, partition-sort deploy regressions, SQL warehouse auto-stop drift) can feed back into upstream design guardrails. That loop is explicitly **proposed, not demonstrated** as an automated system: production postmortems should generate *candidate* context-pack PRs that require human architecture approval before becoming authoritative rules.

## What This Series Does Not Prove

To separate demonstrated evidence from open questions:
- **Synthetic & small-`n` scope:** Every dataset, bug, incident, and Epic was synthetic, with small sample sizes (`n=1` in Exp 5; `n=3` in Exps 1–4, 6, and 7.4; `4` features × `2` correlated Llama-family models in Exp 7.1/7.2).
- **Different models across experiments:** Experiments 1–4 ran on `claude-sonnet-4-6` and Devin (`normal` mode), whereas Experiments 5–7 ran on Llama-family models via Databricks Foundation Model Serving; results should not be pooled into a single cross-model benchmark.
- **Author-aligned evaluation:** Scenarios and rubrics were authored by the same experimenter/tooling (mitigated in Experiment 7 via Section 13 pre-registration and independent review by Claude, but not eliminated).
- **No human design baseline & proposed `Learn` loop:** Experiment `7.1`/`7.2` did not benchmark against human-written designs, and the `Operate -> Design` loop remains a human-governed proposal.

## Where to Start on Monday Morning

You do not need a multi-agent platform to begin. Pick **one critical pipeline or service**, write three versioned Markdown files in its repository—**`DATA_CONTRACT.md`** (exact schemas, enums, invariants), **`TOPOLOGY.md`** (lineage, owners, blast radius), and **`RUNBOOKS.md`** / **`AGENTS.md`** (hard safety rules and verification commands)—and wire one deterministic test or lint gate into CI. Once that environment is clean for humans, every coding, QA, TechOps, and design agent you plug into it gets immediately safer and more useful.

---

**Agent-Ready Engineering is not about making AI agents better at writing code. It is about preparing the entire engineering environment so agents can participate responsibly across the software lifecycle.**

From understanding business intent and defining requirements, to designing architecture, building software, verifying outcomes, and operating systems, agents need more than prompts and tools. They need accurate context, explicit contracts, domain-specific skills, deterministic validation, and human-governed decision boundaries.

The models will continue to evolve. The engineering discipline required to use them responsibly remains essential.

## Repository Links

- **Series Repository:** [`Agent_Ready_Engineering-Beyond_Prompt_Engineering`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering)
- **Part 1 (Experiment 7 Deep Dive):** [`ARTICLE_EXP7_PART1_SHIFT_LEFT_DESIGN.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_EXP7_PART1_SHIFT_LEFT_DESIGN.md)
- **Consolidated Master Doc:** [`ARTICLE_EXP7_SHIFT_LEFT_DESIGN.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_EXP7_SHIFT_LEFT_DESIGN.md)
- **Earlier Articles:** [Experiment 5 (QA Agent)](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_DEC19.md) | [Experiment 6 (Agentic TechOps)](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/ARTICLE_EXP6_TECH_OPS.md)
