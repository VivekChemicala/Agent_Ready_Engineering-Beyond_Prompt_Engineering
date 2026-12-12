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

## The AI-PDLC Testing Maturity Journey: From Maker-Checker Scripts to Autonomous Agentic QA

In a personal sandbox, it is easy to wire up a runtime LangGraph agent with live Databricks Model Serving credentials and full job-execution permissions. **Most corporate engineering organizations cannot start there on Day 1.**

In enterprise environments:
- Teams typically have access to **coding and chat LLMs** (Devin, GitHub Copilot, Claude) long before Infosec approves a new runtime LangGraph + LLM execution framework inside QA/CI.
- **Coding agents often cannot execute end-to-end integration steps autonomously** when testing requires pushing data into external or locked-down systems — publishing messages to authenticated **Kafka** topics, uploading files to governed **Unity Catalog Volumes**, triggering **Databricks/Airflow** jobs across environments, filling **internal UI forms**, or validating multi-module integrations.
- Asking the **same coding agent** that wrote the feature to also generate its own functional tests creates a **maker-checker blind spot**: the agent tends to test *what it implemented* rather than *what the Epic and contract required*.

Rather than jumping straight to full autonomy (or falling back to manual testing), organizations can adopt AI-driven QA as a **three-stage maturity journey** that simulates real **Developer and QA roles** first and gradually automates the loop.

---

### Stage 1 (Start Here): Cross-Model Maker-Checker + Automated Workflows + Human-in-the-Loop

This is **not manual testing** — it is **human-approved, human-triggered test automation** using two separate LLMs to enforce true Developer/QA separation:

```text
1. [Developer Role — Maker LLM (e.g., Devin)]
      Builds pipeline code + unit tests and deploys to QA
            │
            ▼
2. [QA Role — Checker LLM (e.g., Claude / Copilot)]
      Reads EPIC acceptance criteria + DATA_CONTRACT.md + QA_SKILL.md
      Generates independent functional test cases
            │
            ▼
3. [Human Review & Approval Gate]
      Engineer / QA reviews and approves the test cases
            │
            ▼
4. [Script & Ordered Workflow Generation — Checker LLM]
      Turns approved test cases into deterministic automation scripts
      (pytest, SQL checks, Volume/Kafka helpers) and chains them into
      an ordered execution workflow
            │
            ▼
5. [Human-Triggered Execution + Deterministic Evaluators]
      Human executes the automated workflow (bridging external systems:
      UC Volumes, Databricks Jobs, Kafka, UI forms); deterministic
      evaluators persist structured pass/fail results to an operational DB
      or report
            │
            ▼
6. [Closed Feedback Loop -> Maker LLM (e.g., Devin)]
      Failure report is shared back with the Maker LLM to fix, refine,
      and redeploy — then execution restarts from Step 5
```

Why Stage 1 works immediately in corporate environments:
- **True Maker-Checker with two different LLMs**: Test cases come from **Epic requirements + Data Contract** via an independent LLM, eliminating single-model blind spots.
- **Automated scripts, not manual QA**: The Checker LLM generates both the individual scripts (like `medallion-pipeline/tests/test_databricks_e2e.py`) and the **ordered workflow** combining them (upload -> trigger job -> query -> assert).
- **Structured feedback loop**: Storing deterministic pass/fail results in an operational DB or report gives the Maker LLM concrete evidence to fix defects and redeploy without guesswork.
- **Zero new runtime AI infrastructure**: Uses developer tools already approved by Infosec, while the human bridges locked-down external integrations.

### Stage 2 (Grow Maturity): CI/CD-Automated Execution of Approved Workflows

Once the team trusts the generated scripts, contracts, and deterministic evaluators — and provisions scoped service principals for QA environments — the ordered test workflows move out of human-triggered runs into **automated CI/CD pipelines** (GitHub Actions, Jenkins, or Databricks Workflows). Humans remain in the loop for **test-case approval** and high-risk releases, while execution, result persistence, and feedback-report generation run automatically on every PR.

### Stage 3 (Target End-State): Full Runtime 4-Node LangGraph Agentic QA Loop

At full maturity — with a dedicated QA sandbox, scoped service principals, and approved runtime LLM serving — the entire loop can run autonomously inside the **4-node LangGraph QA Agent** we built in `medallion-pipeline/qa_agent/` (`design_tests` -> `stage_and_execute` -> `assert_and_triage` -> `report`), automatically designing edge-case suites, staging fixtures, executing live jobs, asserting deterministically, and triaging failures by layer with minimal human intervention.

---

### Side-by-Side Comparison Across the Maturity Journey

| Dimension | Stage 1: Cross-Model Maker-Checker + HITL Workflows | Stage 2: CI/CD-Automated Checker Workflows | Stage 3: Runtime 4-Node LangGraph QA Agent |
|---|---|---|---|
| **Developer vs. QA separation** | **Maker** (Devin) builds; **Checker** (Claude/Copilot) designs cases, scripts & ordered workflows | Same cross-model Maker-Checker separation | Coding agent builds; LangGraph QA agent designs, executes & triages |
| **Human role** | Approves test cases; triggers automated script workflow; routes report back to Maker | Approves test cases & release gates; CI triggers execution | Reviews escalated defects & policy/contract updates |
| **External integrations (Kafka, Volumes, Jobs, UI)** | **Strong** — automated scripts executed with human-scoped access | **Strong** — CI executes with scoped service principals | Strong *once* QA sandbox grants runtime service-principal access |
| **Runtime LLM / Infosec bar** | **None in QA/CI** — uses existing approved LLMs | **None in QA/CI** — deterministic scripts only | High — requires runtime LLM endpoint + QA Infosec sign-off |
| **Result persistence & feedback loop** | Operational DB / structured report fed back to Maker LLM to refine & redeploy | Automated CI artifact / operational DB fed back to PR / Maker LLM | Automated JSON/Markdown triage report + layer classification |
| **Evaluation mechanism** | **Deterministic evaluators** (Python/SQL contract assertions) | **Deterministic evaluators** (Python/SQL contract assertions) | Deterministic evaluators + LLM failure triage |
| **When to use** | **Day 1 in corporate teams** with strict integration boundaries | Standard regression & functional E2E in maturing CI/CD | Mature sandboxes, exploratory QA & autonomous failure triage |

---

## Practical Takeaway

An organization's AI-PDLC testing journey does not have to be "all-or-nothing":

1. **Start with `DATA_CONTRACT.md` and `QA_SKILL.md`** — our Experiment 5 trial (`0/6` -> `5/6`) confirms that explicit contracts and QA skills drive test quality at every maturity stage.
2. **Adopt Stage 1 immediately**: Pair two different LLMs as **Maker** (code) and **Checker** (Epic-driven test cases -> human approval -> automated scripts & ordered workflow -> human-triggered execution -> operational DB/report -> Maker refinement loop).
3. **Keep evaluators deterministic** across all three stages — never rely on an LLM alone to decide pass/fail on financial or data-quality invariants.
4. **Automate incrementally toward Stage 3**: Move approved workflows into CI/CD first, and graduate to a runtime **4-node LangGraph Agentic QA loop** once sandbox permissions, contracts, and organizational trust are ready.

---

## Reproducibility & Limitations

- **Sample size:** The Experiment 5 LangGraph benchmark reflects an initial `n = 1` paired trial on `databricks-llama-4-maverick` (temperature `0`). Multi-trial runs (`--trials 3`) and alternate endpoints are supported via `qa_agent/cli.py`.
- **Execution scope:** Both arms passed live Databricks Serverless + SQL verification on clean code; the 6 seeded-bug mutations ran locally against identical Python transformation logic to keep cloud spend low. The plain `pytest` E2E script (`tests/test_databricks_e2e.py`) was verified end-to-end live on Databricks (`1m 51s`).
- **Repository:** Full source code, `DATA_CONTRACT.md`, `QA_SKILL.md`, Databricks Asset Bundle, plain `pytest` E2E test, and LangGraph QA agent live at [VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering).
