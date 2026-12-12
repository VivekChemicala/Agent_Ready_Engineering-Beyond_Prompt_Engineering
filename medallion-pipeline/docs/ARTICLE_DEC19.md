# Beyond Coding Agents: Deploying a Databricks Medallion App and Comparing Practical AI QA Patterns

> **Personal project & synthetic data disclaimer:** This project was built independently on personal cloud accounts using 100% synthetic data (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`). It contains no employer code, proprietary architecture, or real customer data.
> **Model attribution:** All QA agent generations and triage calls in Experiment 5 directly invoked `databricks-llama-4-maverick` (temperature `0`) through Databricks Foundation Model Serving.

---

## Moving Past Coding Experiments into Build, Deploy, and Functional QA

In [Experiments 1–4](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering), I tested how written context — rules, contracts, and domain skills — improves coding-agent reliability. Coding, however, is only one phase of the **AI-PDLC**.

For **Experiment 5**, I promoted the synthetic transaction pipeline into a real deployed **Databricks medallion application** and explored how to automate **functional test generation and end-to-end execution** — both with a runtime **LangGraph QA Agent** and with a more realistic **corporate-ready pattern** using deterministic scripts, cross-model maker-checker review, and a human-in-the-loop.

---

## The Deployed Application: Databricks Medallion App + CI/CD

The application (`medallion-pipeline/`) implements a three-layer medallion flow using generic layer names:

```text
Unity Catalog Volume (/Volumes/<catalog>/synthetic_medallion/raw/<run_id>/)
   │
   ▼
[1] ingestion       -> <catalog>.ingestion.raw_events
   │                   (numeric partition ordering, binary read for UTF-8 safety)
   ▼
[2] transformation  -> <catalog>.transformation.valid_transactions
   │                -> <catalog>.quarantine.rejected_transactions
   │                   (ordered validation precedence, exact reason codes, dedup)
   ▼
[3] consumption     -> <catalog>.consumption.daily_merchant_summary
                    -> <catalog>.consumption.run_metrics (reconciliation invariant)
```

- **Unity Catalog Volumes**: Landing synthetic JSONL partitions directly into a UC Volume via the Databricks Files API (`/api/2.0/fs/files`) avoided extra AWS S3 IAM / External Location plumbing while keeping storage governed in Unity Catalog.
- **Serverless Jobs & Serverless SQL**: Zero idle cluster cost — compute spins up only for job runs and SQL verification queries.
- **Databricks Asset Bundles (DABs) + GitHub Actions**: `databricks.yml` defines `dev` and `qa` targets, and `.github/workflows/medallion-ci-cd.yml` runs `flake8`, `pytest`, a local smoke test, wheel build, and `databricks bundle deploy`.

On the live `dev` deployment, the smoke run processed `36` synthetic input records into `31` valid transactions and `5` quarantined records (one per rejection reason code), with `reconciliation_ok = true` confirmed via the Serverless SQL Statement Execution API.

---

## What Happens in a Real Live Functional E2E Test

Whether triggered by a LangGraph agent, a CI runner, or a developer running `pytest`, real functional testing of a deployed data pipeline follows the same four runtime steps:

1. **Publish synthetic fixtures** (`partition-<N>.jsonl`) to the Unity Catalog Volume under an isolated `<run_id>`.
2. **Trigger the deployed Databricks Serverless Job** (`/api/2.1/jobs/run-now`) and wait for all three tasks (`ingestion` -> `transformation` -> `consumption`) to succeed.
3. **Query output Delta tables** (`run_metrics`, `valid_transactions`, `rejected_transactions`, `daily_merchant_summary`) via the Serverless SQL Warehouse (`/api/2.0/sql/statements`).
4. **Evaluate assertions deterministically** in Python/SQL — checking exact counts, reconciliation (`input == valid + rejected`), rejection reason codes, cross-partition deduplication order, and Gold aggregates.

Notice an important detail: **none of those four execution steps require an LLM at runtime.** We verified this directly with a plain `pytest` E2E test (`medallion-pipeline/tests/test_databricks_e2e.py`) that passed live against Databricks in `1m 51s` with zero LangGraph or LLM calls.

---

## Brief Benchmark: Contracts and QA Skills Matter in Testing Too

To test whether agent-ready engineering carries over from coding into QA, I built a 4-node **LangGraph QA Agent** (`design_tests` -> `stage_and_execute` -> `assert_and_triage` -> `report`) and scored two arms against clean code plus 6 isolated seeded bugs (`BUG-1`..`BUG-6`: lexicographic partition sort, lowercase currency acceptance, rejected retry reserving `transaction_id`, wrong validation precedence, missing `unique_customers` deduplication, and boolean `amount: true` accepted as numeric).

### Initial Live Trial (`databricks-llama-4-maverick`, temp 0)

| Metric | Basic Arm (Code + Prompt) | Agent-Ready Arm (+ `DATA_CONTRACT.md` + `QA_SKILL.md`) |
|---|---:|---:|
| Trials (initial benchmark) | 1 | 1 |
| Test cases generated | 6 | 6 |
| False positives on clean code | 0 | 1 |
| Seeded bugs caught (of 6) | **0 / 6** | **5 / 6** |
| Live Databricks Serverless + SQL verification | PASS (122s) | PASS (134s) |

Two quick takeaways from that run:
1. **Contracts and QA skills are just as critical in testing as in coding.** Given only source code, the Basic arm generated plausible happy-path tests that missed all 6 realistic data defects (`0/6`). Adding `DATA_CONTRACT.md` and `QA_SKILL.md` lifted the exact same model to `5/6` on the first pass.
2. **Always gate generated tests against a clean baseline and keep evaluators deterministic.** The Agent-Ready arm's single false positive (`tc_currency_validation`) actually designed the *exact right* lowercase `"usd"` input for `BUG-2`, but made a plain LLM arithmetic typo in its expected Gold total (`100.0` instead of `10.0`). Deterministic Python/SQL assertions plus a clean-baseline gate caught that immediately.

---

## The Corporate Reality: Three Practical AI QA Execution Patterns

In a personal sandbox, it is easy to wire up a runtime LangGraph agent with live Databricks Model Serving credentials and full job-execution permissions. **Most corporate developers do not have that flexibility.**

In enterprise environments:
- Teams typically have access to **coding agents** (Devin, GitHub Copilot, Claude) rather than Infosec approval to deploy a new runtime LangGraph + LLM execution framework inside QA/CI.
- **Coding agents often cannot execute end-to-end integration tests directly** when testing requires pushing data into external or locked-down systems — publishing messages to authenticated **Kafka** topics, uploading files to governed **Unity Catalog Volumes**, triggering **Databricks/Airflow** jobs across environments, filling **internal UI forms**, or validating multi-module downstream integrations.
- Asking the **same coding agent** that wrote the feature to also generate and run its own functional tests creates a **maker-checker blind spot**: the agent tends to test *what it implemented* rather than *what the Epic and contract required*.

### The Cross-Model Maker-Checker + Deterministic Script + Human-in-the-Loop Pattern

A far more practical pattern for most corporate teams separates **building**, **test design**, and **execution**:

```text
[Maker: Coding Agent (e.g., Devin)]
   Implements pipeline code + unit tests from repo context
        │
        ▼  (PR / build deployed to QA)
[Checker: Independent LLM (e.g., Claude / Copilot)]
   Reads EPIC / acceptance criteria + DATA_CONTRACT.md + QA_SKILL.md
   Generates independent functional test cases + deterministic automation scripts
   (pytest / SQL assertions / Volume or Kafka producer helpers)
        │
        ▼
[Execution: CI/CD or Human-in-the-Loop (HITL)]
   Developer/QA runs the generated scripts (or triggers external steps:
   UI form submission, Kafka publish, Volume upload + Databricks Job run)
        │
        ▼
[Deterministic Evaluators (Python / SQL)]
   Exact pass/fail checks on Silver, Quarantine, Gold, or API outputs
```

Why this works so well in real organizations:
- **True Maker-Checker with two different LLMs**: Generating functional test cases from the **Epic requirements + Data Contract** using a *second* LLM (e.g., Claude or Copilot checking code written by Devin) prevents one model from repeating its own assumptions.
- **Zero runtime LLM dependency in QA**: The output is plain, version-controlled, code-reviewed automation scripts (`pytest`, SQL checks, REST/Kafka helpers like `medallion-pipeline/tests/test_databricks_e2e.py`).
- **Clean Human-in-the-Loop handoff for external systems**: When a coding agent cannot reach a locked-down Kafka broker, internal web UI, or cross-team integration environment, the human triggers the external action (or runs the generated script with their scoped credentials) while deterministic evaluators still automate all verification.

### Side-by-Side Comparison of the Three QA Patterns

| Dimension | 1. Single-Agent Self-Test | 2. Cross-Model Maker-Checker + Scripts + HITL (Corporate-Ready) | 3. Full Runtime LangGraph QA Agent |
|---|---|---|---|
| **Who builds vs. who tests** | Same coding agent writes code and tests | **Maker** (e.g., Devin) builds; **Checker** (e.g., Claude/Copilot) designs tests from Epic + Contract | Coding agent builds; runtime LangGraph agent designs, executes, and triages |
| **Blind-spot protection** | Low (tests mirror implementation) | **High** (independent model + Epic/contract source of truth) | Medium–High (contract + skill driven, separate prompt/workflow) |
| **External integrations (Kafka, Volumes, Jobs, UI)** | Weak — coding agent rarely has live credentials/access | **Strong** — generated scripts + human-in-the-loop execute against real systems | Strong *only if* QA sandbox grants runtime service-principal access |
| **Runtime LLM / Infosec bar** | None in CI | **None in CI** — uses developer tools already approved | High — requires runtime LLM endpoint + QA Infosec sign-off |
| **CI determinism** | Deterministic once committed | **100% deterministic** — scripts are committed & reviewed in git | Non-deterministic if cases are regenerated per run |
| **Evaluation mechanism** | Unit assertions | **Deterministic evaluators** (Python/SQL contract assertions) | Deterministic evaluators + LLM failure triage |
| **Best fit today** | Fast local unit tests | **Enterprise functional & integration QA across complex modules** | Dedicated QA sandboxes, exploratory QA, and automated failure triage |

---

## Practical Takeaway

You do not need a runtime LangGraph QA agent to bring AI into the testing phase of the AI-PDLC:

1. **Invest in `DATA_CONTRACT.md` and `QA_SKILL.md` first** — our Experiment 5 trial (`0/6` -> `5/6`) shows that written contracts and QA skills drive test quality regardless of which execution pattern you choose.
2. **Use a second LLM as an independent Checker** driven by **Epic acceptance criteria + the Data Contract**, rather than letting the coding agent grade its own homework.
3. **Generate deterministic automation scripts + deterministic evaluators**, and keep a **human-in-the-loop** wherever enterprise security or complex external integrations (Kafka, Volumes, Jobs, UI forms) block autonomous execution.
4. **Reserve runtime LangGraph QA agents** for environments where you have a dedicated sandbox, scoped service principals, and a need for dynamic exploratory QA or automated failure triage.

---

## Reproducibility & Limitations

- **Sample size:** The Experiment 5 LangGraph benchmark reflects an initial `n = 1` paired trial on `databricks-llama-4-maverick` (temperature `0`). Multi-trial runs (`--trials 3`) and alternate endpoints are supported via `qa_agent/cli.py`.
- **Execution scope:** Both arms passed live Databricks Serverless + SQL verification on clean code; the 6 seeded-bug mutations ran locally against identical Python transformation logic to keep cloud spend low. The plain `pytest` E2E script (`tests/test_databricks_e2e.py`) was verified end-to-end live on Databricks (`1m 51s`).
- **Repository:** Full source code, `DATA_CONTRACT.md`, `QA_SKILL.md`, Databricks Asset Bundle, plain `pytest` E2E test, and LangGraph QA agent live at [VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering).
