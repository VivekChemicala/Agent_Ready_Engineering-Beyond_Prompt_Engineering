# Beyond Coding Agents: Deploying a Databricks Medallion App and Introducing AI into QA Without Making Execution Dependent on AI

> **Personal project & synthetic data disclaimer:** This project was built independently on personal cloud accounts using 100% synthetic data (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`). It contains no employer code, proprietary architecture, or real customer data.
> **Model attribution:** All QA agent generations and triage calls in Experiment 5 directly invoked `databricks-llama-4-maverick` (temperature `0`) through Databricks Foundation Model Serving.

---

## The Core Idea: Separate AI Test Design from Deterministic Test Execution

In [Experiments 1–4](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering), I explored how written context — rules, contracts, and domain skills — improves AI coding reliability. Coding, however, is only one phase of the software delivery lifecycle (**AI-PDLC**).

For **Experiment 5**, I promoted the synthetic transaction pipeline into a real deployed **Databricks medallion application** and explored how engineering teams can introduce AI into **functional QA**. The most practical architectural takeaway from this work is not a specific agent framework — it is a clean separation of responsibilities:

- **LLM responsibilities**: Read requirements and data contracts, identify edge cases, generate test cases and automation scripts, and assist with failure analysis.
- **Deterministic automation responsibilities**: Execute tests, validate expected outputs, enforce data-quality and reconciliation invariants, and produce authoritative pass/fail results.
- **Human responsibilities**: Approve test intent and generated executable code, resolve ambiguous requirements, and govern releases.

Especially in regulated and data-intensive environments, **organizations can adopt AI across the QA lifecycle without making test execution or pass/fail evaluation dependent on AI.**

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

- **Unity Catalog Volumes**: Landing synthetic JSONL partitions directly into a UC Volume via the Databricks Files API (`/api/2.0/fs/files`) avoided extra AWS S3 IAM / External Location setup while keeping storage governed inside Unity Catalog.
- **Serverless Jobs & Serverless SQL**: No continuously running cluster is required (serverless jobs, SQL queries, and storage still incur per-use cloud charges).
- **Databricks Asset Bundles (DABs) + GitHub Actions**: `databricks.yml` defines `dev` and `qa` targets, and `.github/workflows/medallion-ci-cd.yml` runs `flake8`, `pytest` (`12` local unit/contract tests in `0.44s`), a local smoke test, wheel build, and `databricks bundle deploy`.

On the live `dev` deployment, the initial smoke run processed `36` synthetic input records into `31` valid transactions and `5` quarantined records (one per rejection reason code), with `reconciliation_ok = true` confirmed via the Serverless SQL Statement Execution API.

---

## What Happens in a Live Functional E2E Test (and Where It Fits in the Testing Pyramid)

Following the standard **testing pyramid**, fast local unit and contract tests (`12` tests in `0.44s`) remain the bulk of the suite, while a small, focused set of live E2E tests verifies real cloud deployment behavior.

Whether triggered by a developer, CI/CD, or a runtime agent, a live functional E2E test of the deployed pipeline runs four deterministic steps:

1. **Publish isolated synthetic fixtures** (`partition-<N>.jsonl`) to the Unity Catalog Volume under a unique `<run_id>`.
2. **Trigger the deployed Databricks Serverless Job** (`/api/2.1/jobs/run-now`) and wait for all three tasks (`ingestion` -> `transformation` -> `consumption`) to succeed.
3. **Query output Delta tables** (`run_metrics`, `valid_transactions`, `rejected_transactions`, `daily_merchant_summary`) via the Serverless SQL Warehouse (`/api/2.0/sql/statements`).
4. **Assert contract invariants deterministically** in Python/SQL — exact counts, reconciliation (`input == valid + rejected`), rejection reason codes, numeric partition ordering, retry semantics, and Gold aggregates.

None of those four steps require an LLM at runtime. We verified this directly with a plain `pytest` E2E test (`medallion-pipeline/tests/test_databricks_e2e.py`) that passed live against Databricks in `111.9s` (`1m 51s`) with zero LLM calls — almost all of which was Serverless Job and SQL Warehouse startup/polling overhead rather than processing 8 synthetic rows.

---

## Brief Benchmark: Explicit Contracts and QA Skills Matter in Testing Too

To test whether written engineering context improves AI-generated QA suites, I built a 4-node **LangGraph QA Agent** (`design_tests` -> `stage_and_execute` -> `assert_and_triage` -> `report`) and compared two arms against clean code plus 6 isolated seeded defects (`BUG-1`..`BUG-6`: lexicographic partition sort, lowercase currency acceptance, rejected retry reserving `transaction_id`, wrong validation precedence, missing `unique_customers` deduplication, and boolean `amount: true` accepted as numeric).

Here, `DATA_CONTRACT.md` serves as the **source of truth** for business invariants, while `QA_SKILL.md` provides the **testing procedure** and triage conventions.

> **Methodological boundary (live vs. local & scoring rule):** The clean application was verified live against the deployed Databricks Serverless Job and Serverless SQL Warehouse for both arms. To control cloud execution costs, seeded-defect detection (`BUG-1`..`BUG-6`) was evaluated locally against the identical Python transformation logic rather than by deploying six separate mutated versions to Databricks. A seeded bug counts as **detected** only when a generated test case **passes on clean code and fails on the mutated code**.

### Initial Live Trial (`databricks-llama-4-maverick`, temp 0)

| Metric | Basic Arm (Code + Prompt) | Agent-Ready Arm (+ `DATA_CONTRACT.md` + `QA_SKILL.md`) |
|---|---:|---:|
| Trials (initial benchmark) | 1 | 1 |
| Test cases generated | 6 | 6 |
| False positives on clean code | 0 | 1 |
| Seeded bugs caught locally (of 6) | **0 / 6** | **5 / 6** |
| Live Databricks Serverless + SQL verification (clean) | PASS (122s) | PASS (134s) |

#### Per-Bug Detection Breakdown

| Bug | Layer | Seeded Defect | Basic Arm | Agent-Ready Arm |
|---|---|---|---|---|
| `BUG-1` | `ingestion` | Lexicographic partition sort (`partition-10` before `partition-2`) | Missed | **Detected** |
| `BUG-2` | `transformation` | Case-insensitive currency acceptance (`"usd"`) | Missed | Missed* |
| `BUG-3` | `transformation` | Rejected event prematurely reserves `transaction_id` | Missed | **Detected** |
| `BUG-4` | `transformation` | Wrong validation precedence (`INVALID_CURRENCY` before `NULL_CUSTOMER_ID`) | Missed | **Detected** |
| `BUG-5` | `consumption` | `unique_customers` fails to deduplicate repeated customer IDs | Missed | **Detected** |
| `BUG-6` | `transformation` | Boolean `amount: true` accepted as numeric `1.0` | Missed | **Detected** |

*\*`BUG-2` was the single missed bug under strict scoring: the Agent-Ready arm's `tc_currency_validation` case did include the lowercase `"usd"` input, but failed on clean code due to an LLM arithmetic typo (`total_amount: 100.0` instead of `10.0`), so it was not credited as a clean-to-mutant detection.*

> **How much to trust this result:** This is an initial `n = 1` paired trial at temperature `0` on `databricks-llama-4-maverick`, with `DATA_CONTRACT.md` and `QA_SKILL.md` bundled together and contract invariants that map closely onto the six seeded bugs. Part of the `0/6` -> `5/6` gap therefore reflects testing with an explicit spec versus without one — consistent with Experiments 1–4, but not enough to make a broad performance claim without the multi-trial ablation outlined below. Nor does this run measure Claude or Copilot (used only as illustrative corporate tools in Stage 1).

Two early takeaways from this run:
1. **Explicit contracts and QA skills show the same directional benefit in testing as in coding**, because they make non-obvious business invariants testable instead of leaving the model to guess from source code alone.
2. **Don't rely on LLMs for expected arithmetic — keep evaluation deterministic.** Beyond catching the `100.0` vs `10.0` typo reactively with a clean-baseline gate, a stronger design has the **LLM propose test inputs and target invariants while deterministic code computes expected outputs from the contract**, removing this error class altogether.

---

## A Proposed 3-Stage Operating Model for Enterprise AI-Assisted QA

In a personal sandbox, wiring up a runtime LangGraph agent with live model-serving credentials and job-execution permissions is straightforward. **Most corporate teams cannot — and do not need to — start there.**

Rather than claiming a new industry standard, the progression below is a **proposed operating model** grounded in established QA practices (independent testing per ISTQB, the testing pyramid, and Databricks CI/CD best practices). It simulates familiar **Developer and QA roles** first and introduces automation incrementally.

### Stage 1 (Start Here): Independent AI-Assisted Maker-Checker + Human-Gated Workflows

This is **human-gated automated execution** — not manual testing — that enforces Developer/QA separation:

```text
1. [Developer Role — Maker LLM (e.g., Claude)]
      Builds pipeline code + unit tests and deploys to QA
            │
            ▼
2. [QA Role — Checker LLM (e.g., GitHub Copilot)]
      Reads original EPIC acceptance criteria + DATA_CONTRACT.md + QA_SKILL.md
      (without relying on the Maker's implementation summary)
      Generates independent functional test cases with requirement traceability
            │
            ▼
3. [Human Review & Approval Gate #1 — Test Intent]
      Engineer / QA reviews and approves the test cases
            │
            ▼
4. [Script & Ordered Workflow Generation — Checker LLM]
      Converts approved cases into version-controlled automation scripts
      (pytest, SQL checks, Volume/Kafka helpers) chained in execution order
            │
            ▼
5. [Human Review & Approval Gate #2 — Executable Code + Trigger]
      Human reviews generated scripts (security & scope), then executes the
      automated workflow (bridging locked-down systems: UC Volumes, Databricks
      Jobs, Kafka topics, internal UI forms); deterministic evaluators write
      structured run artifacts (JSON / JUnit XML / report, or operational DB)
            │
            ▼
6. [Closed Feedback Loop -> Maker LLM (e.g., Claude)]
      Structured failure report is shared back with the Maker LLM to fix,
      refine, and redeploy — then execution restarts from Step 5
```

Two important design principles for Stage 1:
- **Independence comes from the process and contract ownership, not just swapping tools.** `DATA_CONTRACT.md` must be **derived from the Epic and human-approved** — if the Maker LLM authors the contract alone, Checker independence is compromised. Starting the Checker from the approved Epic + contract (rather than the Maker's code summary) is what reduces shared cognitive bias. Using a different model family adds a useful extra layer, though teams should verify which underlying model tools like Copilot actually route to (since Copilot can run Claude underneath).
- **Review generated code, not only test cases.** LLM-generated scripts can contain unintended SQL, file operations, or API calls. Commit generated scripts to Git, require human code review, and run only against an **isolated QA catalog** with least-privilege permissions, disposable `run_id`s, and zero production credentials.

### Stage 2 (Standard Enterprise Maturity): CI/CD-Automated Execution of Approved Workflows

Once scripts, contracts, and deterministic evaluators are trusted — and a scoped QA service principal is provisioned — approved workflows run automatically in **CI/CD** (GitHub Actions, Jenkins, or Databricks Workflows). Humans still approve test cases, script PRs, and releases, while execution and structured reporting run deterministically on every change.

> **Autonomy is not necessarily maturity.** For many regulated enterprises, **Stage 2 is a strong permanent operating model** — deterministic, auditable, lower cost, and easier to govern than a continuously autonomous QA agent.

### Stage 3 (Advanced Option): Runtime 4-Node LangGraph Agentic QA

For organizations with dedicated QA sandboxes, scoped service principals, and approved runtime LLM infrastructure, the **4-node LangGraph QA Agent** (`medallion-pipeline/qa_agent/`) offers an advanced option for dynamic exploratory QA and automated failure triage — while still keeping assertion evaluation 100% deterministic.

---

## What We Verified, Pros/Cons, and What to Watch Out For

To keep evidence distinct from proposals, the table below separates **what we actually measured** in this repo from what remains a proposed workflow:

| Stage | What we actually verified (measured numbers) | Pros | Cons & What to Watch Out For |
|---|---|---|---|
| **Stage 1: Independent Maker-Checker + Human-Governed Scripts** | **Script execution verified live**: `tests/test_databricks_e2e.py` passed in **`111.9s`** on Databricks (`8` records -> `3` valid + `5` quarantined, all 6 contract invariants checked, `0` runtime LLM calls). *Full Claude-vs-Copilot Maker-Checker loop is proposed, not yet formally benchmarked.* | Lowest enterprise friction; zero runtime LLM/Infosec bar in QA; handles locked-down external systems (Kafka, UC Volumes, Jobs, UIs). | Reviewing only test cases without reviewing generated executable scripts; shared misunderstandings if Checker reads Maker's summary instead of raw Epic + contract; our first live E2E run caught a contract reason-code mismatch (`INVALID_AMOUNT` vs `SCHEMA_VIOLATION`). |
| **Stage 2: CI/CD-Automated Deterministic Workflows** | **Verified live in GitHub Actions** (`.github/workflows/medallion-ci-cd.yml`): `flake8` + `12` unit/contract tests (**`0.44s`**), local smoke run, wheel build, and bundle validation/deploy (**`~20s`** CI); live post-deploy E2E script (**`111.9s`**). | 100% deterministic pass/fail; zero runtime LLM cost; Git-reviewed and auditable; ideal steady-state for regulated teams. | Keep live E2E runs small per the testing pyramid (avoid routing every test through cloud jobs); enforce least-privilege QA service principals; use unique `run_id`s so reruns never ingest stale Volume files. |
| **Stage 3: Runtime 4-Node LangGraph QA Agent** | **Verified live (`n=1`, `databricks-llama-4-maverick`, temp 0)**: Basic arm **`0/6`** seeded bugs (`122s` live clean verify); Agent-Ready arm **`5/6`** seeded bugs + **`1`** clean-code false positive (`134s` live clean verify). *Seeded-bug mutations ran locally.* | Dynamically designs adversarial edge cases and triages failures by layer when given `DATA_CONTRACT.md` + `QA_SKILL.md`. | LLM arithmetic typos in expected outputs (`1` false positive: `100.0` vs `10.0`); observed triage misattribution in the Agent-Ready arm (`BUG-3` attributed to `ingestion` instead of `transformation`); path-traversal risk on model-generated filenames (fixed via strict filename validation); prompt-injection surface if triage reads real table data or error text; runtime LLM + cloud cost per run. |

---

## Actual Databricks Spend (Dec 6–9, 2026)

To ground the cloud-cost discussion in real numbers, here is the actual Databricks usage billed for deploying the medallion pipeline, running live Serverless jobs, executing SQL verification queries, and running the Foundation Model Serving trial:

| Period / Product | DBUs | Cost (USD) |
|---|---:|---:|
| Serverless SQL warehouse (Dec 6) | 9.22 | $6.45 |
| Serverless notebooks (Dec 6) | 1.49 | $1.12 |
| Serverless jobs (Dec 6) | 1.03 | $0.36 |
| Predictive optimization (Dec 6–9) | 0.39 | $0.14 |
| Genie, model serving, storage* | ~1.40 | $0.07 |
| **Databricks subtotal (Dec 6–9)** | | **$8.14** |

*\*Genie usage reflects brief workspace exploration; storage bills by capacity rather than DBUs, and this subtotal covers Dec 6–9 Databricks usage only (excluding AWS/GitHub).*

Notice that the **Serverless SQL warehouse accounted for ~79% of total spend ($6.45 of $8.14)** — driven primarily by warehouse startup and idle time around a small number of verification queries rather than query volume. Setting an aggressive SQL warehouse auto-stop timer (e.g., 5 minutes) and running high-volume mutation loops locally keeps cloud spend under $10.

---

## Repository & Artifact Links

All code, deployment bundles, CI/CD workflows, contracts, test suites, and raw Experiment 5 run artifacts are public in [`VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering):

| Artifact | Link |
|---|---|
| Medallion app & setup guide | [`medallion-pipeline/README.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/README.md) |
| Databricks bundle & 3-task Serverless job | [`databricks.yml`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/databricks.yml) · [`resources/medallion_job.yml`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/resources/medallion_job.yml) |
| GitHub Actions CI/CD workflow | [`.github/workflows/medallion-ci-cd.yml`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/.github/workflows/medallion-ci-cd.yml) |
| Formal Data Contract & QA Skill | [`docs/DATA_CONTRACT.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/docs/DATA_CONTRACT.md) · [`qa_agent/skills/QA_SKILL.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/qa_agent/skills/QA_SKILL.md) |
| Plain `pytest` live Databricks E2E & local unit tests | [`tests/test_databricks_e2e.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/tests/test_databricks_e2e.py) · [`tests/test_medallion_pipeline.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/tests/test_medallion_pipeline.py) |
| 4-Node LangGraph QA Agent & REST/SQL client | [`qa_agent/graph.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/qa_agent/graph.py) · [`qa_agent/databricks_client.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/qa_agent/databricks_client.py) · [`qa_agent/assertions.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/qa_agent/assertions.py) |
| Six seeded bugs & Experiment 5 A/B results | [`qa_agent/seeded_bugs.py`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/qa_agent/seeded_bugs.py) · [`qa_agent/runs/RESULTS.md`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/qa_agent/runs/RESULTS.md) · [`qa_agent/runs/summary.json`](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering/blob/main/medallion-pipeline/qa_agent/runs/summary.json) |

---

## Limitations & Planned Next Iteration

- **Sample size & ablation:** Experiment 5 currently reports a single paired trial (`n = 1`) on `databricks-llama-4-maverick` and bundles `DATA_CONTRACT.md` + `QA_SKILL.md` together. A more rigorous next iteration should run **3–5 trials** across **4 arms** (Basic, Contract-only, QA-Skill-only, Both), add a **human-written test baseline**, and formally benchmark the Stage 1 Claude-vs-Copilot Maker-Checker loop.
- **Infrastructure failure classification:** Future trials should also inject infrastructure faults (failed Databricks job, SQL query error, missing input partition) to measure whether triage distinguishes `infra_bug` from `code_bug`.

---

## Closing Thought

Here is one practical path for introducing AI-assisted testing into enterprise engineering teams: start with explicit data contracts and deterministic automation, add independent AI-assisted test design with human review of both test cases and generated scripts, automate approved workflows in CI/CD, and treat full runtime agentic QA as an optional next step rather than a mandatory starting point.
