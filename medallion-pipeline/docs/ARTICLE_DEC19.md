# Beyond Coding Agents: Deploying a Databricks Medallion App with LangGraph Agentic QA

> **Personal project & synthetic data disclaimer:** This project was built independently on personal cloud accounts using 100% synthetic data (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`). It contains no employer code, proprietary architecture, or real customer data.
> **Model attribution:** All QA agent generations and triage calls in Experiment 5 directly invoked `databricks-llama-4-maverick` (temperature `0`) through Databricks Foundation Model Serving.

---

## Moving Past Coding Experiments into the Full AI-PDLC

In [Experiments 1–4](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering), I tested how engineering context — skills, contracts, and repo structure — changes coding-agent reliability. The consistent takeaway was that **prompt wording matters far less than making the repository itself agent-ready**.

Coding is only one slice of the software delivery lifecycle. For **Experiment 5**, I wanted to stop running isolated local coding benchmarks and push into the next stages of the **AI-PDLC**:

1. **Build & Deploy**: Promote the synthetic transaction pipeline into a real deployed **Databricks medallion application** with CI/CD.
2. **Agentic Test Design**: Use a **LangGraph** agent to read the pipeline and generate synthetic edge-case test suites.
3. **Agentic Execution & Triage**: Stage synthetic fixtures into Databricks, trigger real Serverless Jobs, query Unity Catalog Delta tables over Serverless SQL, run deterministic assertions, and triage failures by medallion layer.
4. **Controlled Evaluation**: Seed 6 realistic data-pipeline bugs and compare a **Basic QA Agent** (source code + prompt) against an **Agent-Ready QA Agent** (source code + formal `DATA_CONTRACT.md` + `QA_SKILL.md`).

---

## Architecture: Databricks Medallion App + CI/CD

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

### Pragmatic Cloud Decisions
- **Unity Catalog Volumes over standalone S3 External Locations:** Landing synthetic JSONL partitions directly into a Unity Catalog Volume via the Databricks Files API (`/api/2.0/fs/files`) avoided extra AWS IAM / External Location setup while keeping storage governed inside Unity Catalog.
- **Serverless Jobs + Serverless SQL Warehouse:** Zero idle cluster cost — compute spins up on demand per job run and SQL query.
- **Databricks Asset Bundles (DABs) + GitHub Actions:** `databricks.yml` defines `dev` and `qa` targets, and `.github/workflows/medallion-ci-cd.yml` runs `flake8`, `pytest`, a local end-to-end smoke test, wheel packaging, and `databricks bundle deploy`.

On the live `dev` deployment, the initial smoke run processed `36` synthetic input records into `31` valid transactions and `5` quarantined records (one for each defined rejection reason code), with `reconciliation_ok = true` confirmed via the Serverless SQL Statement Execution API.

---

## The LangGraph 4-Node Agentic QA Loop

Rather than asking a single LLM call to "test the pipeline," the QA framework (`medallion-pipeline/qa_agent/`) is a typed four-node **LangGraph `StateGraph`**:

```text
START -> design_tests -> stage_and_execute -> assert_and_triage -> report -> END
```

1. **`design_tests`**: Calls `databricks-llama-4-maverick` to generate a structured Pydantic `TestSuitePlan` containing synthetic `partition-<N>.jsonl` fixtures and exact expected outcomes (counts, rejection reason codes, winning `transaction_id` assertions, and Gold `daily_merchant_summary` aggregates).
2. **`stage_and_execute`**:
   - In **local mode**, runs the generated fixtures against clean code and each isolated seeded-bug mutant.
   - In **live Databricks mode**, uploads each fixture to a unique Unity Catalog Volume run directory, triggers the deployed Serverless Job via `/api/2.1/jobs/run-now`, polls `/api/2.1/jobs/runs/get`, and queries Silver, Quarantine, and Gold Delta tables via `/api/2.0/sql/statements`.
3. **`assert_and_triage`**: Evaluates outputs with a **deterministic Python assertion engine** (`assertions.py`), then passes only failing evidence to the Triage Agent to classify the defect (`code_bug`, `data_contract_bug`, `infra_bug`, or `test_expectation_bug`) and pinpoint the medallion layer.
4. **`report`**: Emits machine-readable JSON reports and a Markdown comparison table.

---

## Experiment 5: Six Seeded Data-Pipeline Bugs

To measure whether QA agents actually catch subtle data-engineering defects (not just happy-path regressions), I introduced six isolated mutations in `qa_agent/seeded_bugs.py`:

| Bug ID | Medallion Layer | Realistic Defect |
|---|---|---|
| `BUG-1` | `ingestion` | Lexicographic partition sort (`partition-10.jsonl` processed before `partition-2.jsonl`), breaking cross-partition deduplication order |
| `BUG-2` | `transformation` | Case-insensitive currency check (accepts `"usd"` instead of rejecting non-uppercase ISO codes) |
| `BUG-3` | `transformation` | Rejected event prematurely reserves `transaction_id`, causing a valid retry to be quarantined as `DUPLICATE_TRANSACTION` |
| `BUG-4` | `transformation` | Wrong validation precedence (`INVALID_CURRENCY` checked before `NULL_CUSTOMER_ID`) |
| `BUG-5` | `consumption` | `unique_customers` computed as `len(rows)` instead of `len(set(customer_ids))` |
| `BUG-6` | `transformation` | Python type pitfall: `isinstance(True, (int, float))` accepts boolean `amount` as `1.0` |

### Two Experimental Arms
- **Basic Arm:** Receives the pipeline source code (`ingestion.py`, `transformation.py`, `consumption.py`, JSON schema, approved currencies) and a standard QA prompt.
- **Agent-Ready Arm:** Receives the exact same source code **plus** `docs/DATA_CONTRACT.md` (formal invariants, precedence order, retry semantics) and `qa_agent/skills/QA_SKILL.md` (targeted data-quality test design and triage guidance).

---

## Initial Live Trial Results (`databricks-llama-4-maverick`, temp 0)

| Metric | Basic Arm | Agent-Ready Arm (Contract + QA Skill) |
|---|---:|---:|
| Trials (initial benchmark) | 1 | 1 |
| Test cases generated | 6 | 6 |
| False positives on clean code | 0 | 1 |
| Seeded bugs caught (strict clean-passing baseline) | **0 / 6** | **5 / 6** |
| Live Databricks Serverless + SQL verification | PASS (122s) | PASS (134s) |

### Per-Bug Detection Breakdown

| Bug | Layer | Defect | Basic Arm | Agent-Ready Arm |
|---|---|---|---:|---:|
| `BUG-1` | `ingestion` | Lexicographic partition ordering | 0/1 | **1/1** |
| `BUG-2` | `transformation` | Case-insensitive currency acceptance | 0/1 | 0/1* |
| `BUG-3` | `transformation` | Rejected event reserves `transaction_id` | 0/1 | **1/1** |
| `BUG-4` | `transformation` | Wrong validation precedence | 0/1 | **1/1** |
| `BUG-5` | `consumption` | `unique_customers` fails to deduplicate | 0/1 | **1/1** |
| `BUG-6` | `transformation` | Boolean `amount` accepted as numeric | 0/1 | **1/1** |

*\*Important nuance on `BUG-2` and the 1 false positive below.*

---

## Three Lessons That Only Show Up in a Real Run

### 1. Code Alone Produces Happy-Path QA Tests (`0/6` vs `5/6`)
Even though the Basic Arm had full access to the pipeline source code, all 6 of its generated tests covered generic scenarios (valid transactions, basic negative amounts, obvious missing fields). None of them constructed a multi-partition ordering collision (`partition-2` vs `partition-10`), a boolean `amount: true`, a composite precedence violation, or a retry after rejection.

Adding a formal `DATA_CONTRACT.md` and `QA_SKILL.md` shifted the exact same model (`databricks-llama-4-maverick`, temperature `0`) from **0/6** to **5/6** seeded bugs caught on the first pass.

### 2. Why the 1 False Positive Happened — and Why Baseline Gating Matters
Inspecting the Agent-Ready arm's single clean-code false positive (`tc_currency_validation`) revealed a subtle, instructive failure mode:

- The agent **did** design the exact right test for `BUG-2`: it included a lowercase `"currency": "usd"` record (`amount: 20.0`) alongside a valid `"USD"` record (`amount: 10.0`) and asserted `INVALID_CURRENCY: 2`.
- However, in `merchant_summary_assertions`, the LLM wrote `total_amount: 100.0` and `avg_amount: 100.0` for that `10.0` valid transaction — a plain arithmetic typo.
- Because the test case failed on clean code, the strict baseline scorer refused to credit it for catching `BUG-2` (even though under `BUG-2` it also failed on `valid_records`, `rejected_records`, and `INVALID_CURRENCY`).

**Takeaway:** LLMs are strong at designing adversarial edge-case inputs when given a formal contract, but they can still make arithmetic slips in expected outputs. In production agentic QA, you should:
1. Run generated test suites against a **clean baseline** as a false-positive gate before trusting them in CI.
2. Keep **assertion evaluation deterministic** (Python/SQL), never LLM-judged.
3. Track assertion-level diffs (not just whole-case pass/fail) when scoring mutation tests.

### 3. Triage Accuracy Needs Guardrails Too
During post-run code review, I also caught a subtle evaluation bug in our own benchmark harness: when a test case already failed on clean code, its triage output was being merged with the newly failing mutant's triage output, inflating `triage_layer_hits` (and similarly, in `BUG-3`, the triage agent attributed the retry failure to `ingestion` rather than `transformation`). Scoping triage strictly to newly failing test cases — and enforcing safe filename validation so model-generated paths cannot escape the staging directory — turned a prototype harness into something safe enough to run in CI.

---

## Enterprise Reality Check: Design-Time Coding-Agent Tests vs. Runtime LangGraph QA Agents

A practical question for corporate engineering teams: **most developers have access to a coding agent (such as Devin, Copilot, or Cursor), not necessarily Infosec approval to deploy a new runtime LangGraph + LLM framework into QA/CI.**

Notice that in the live Databricks E2E flow, **uploading synthetic partitions to Unity Catalog Volumes, triggering the Serverless Job, querying Silver/Quarantine/Gold via Serverless SQL, and asserting invariants require zero LLM calls at runtime.** Those steps are plain Python (`tests/test_databricks_e2e.py`, verified live in `1m 51s` against the deployed Serverless Job).

That splits agentic QA into two practical patterns:

| Dimension | Design-Time Coding Agent -> `pytest` E2E Suite | Runtime LangGraph QA Agent |
|---|---|---|
| **Enterprise friction** | Low — uses the coding agent developers already have | Higher — needs runtime LLM endpoint + QA Infosec approval |
| **CI determinism** | 100% deterministic — tests are committed & code-reviewed in git | Non-deterministic — LLM regenerates cases at runtime (risk of false positives) |
| **Runtime cost** | Zero LLM cost in CI; only Databricks Job + SQL spend | LLM inference cost on every QA run |
| **Best fit** | Functional & regression E2E suites in corporate CI/CD today | Exploratory QA or automated failure triage |

In both patterns, the leverage comes from the same place: **giving the agent a formal `DATA_CONTRACT.md` and `QA_SKILL.md`**, not just raw source code. For most corporate teams, the fastest, lowest-risk adoption path is **using a coding agent at design time to author deterministic `pytest` E2E functional tests** (like `medallion-pipeline/tests/test_databricks_e2e.py`) and executing them in standard CI/CD.

---

## Limitations & Reproducibility

- **Sample size:** The numbers above are from an initial `n = 1` paired trial on `databricks-llama-4-maverick` (temperature `0`). Running `--trials 3` or comparing additional Databricks-hosted endpoints (such as `databricks-meta-llama-3-3-70b-instruct`) is supported directly via the CLI.
- **Live vs. local execution:** Live Databricks Serverless + SQL execution was verified end-to-end for both arms on clean code; the 6 seeded-bug mutation loops ran locally against the identical Python transformation logic to keep cloud spend low during benchmarking.
- **Code & artifacts:** Full source code, `DATA_CONTRACT.md`, `QA_SKILL.md`, Databricks Asset Bundle, and run artifacts live in the public repository: [VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering](https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering).

---

## Closing Thought

Prompting an LLM to "write QA tests for this pipeline" gives you plausible-looking tests that pass CI and miss real data bugs. Giving that same model a **formal data contract**, a **domain QA skill**, **deterministic evaluators**, and **live execution tools** turns agentic QA into a practical engineering layer across the AI-PDLC — provided you still gate the agent's own test expectations against a clean baseline.
