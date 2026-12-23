# Shifting Agent-Ready Engineering Left (Part 1): Testing AI Design Agents

*What happens when we test structured design context on raw business Epics—and why AI is a force multiplier, not an autopilot.*

![Experiment 7 Cover](images/cover_exp7_linkedin.png)

> **Personal project:** Built independently using 100% synthetic features, contracts, telemetry, and placeholder IDs (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`). No employer code, proprietary architecture, or real customer data was used.
>
> **Model attribution & rigor:** `7.1`/`7.2` invoked `databricks-llama-4-maverick` and `databricks-meta-llama-3-3-70b-instruct` (temp `0`) via Databricks Foundation Model Serving (correlated Llama-family models, not 24 independent trials). `7.4` and `7.3` invoked `databricks-llama-4-maverick`. Scenarios, neutral schema, answer keys, and deterministic rubrics were independently reviewed by Claude (which was not benchmarked) and frozen under Section 13 before any LLM calls ran.

## Why Shift Left Into Discovery & Design?

In Experiments 1–6, we tested **Agent-Ready Engineering** across Coding, QA, and TechOps. Every downstream failure had an upstream root cause: when a business Epic arrives with vague compliance windows or hidden conflicts with existing table lineage, coding agents happily build clean code for the **wrong** design.

**Experiment 7** tested three ways of feeding context to a Design Agent using the exact same neutral JSON schema:
1. **`Epic-Only`:** Raw business Epic only.
2. **`Flat-Rules`:** Same Epic + all platform, lineage, ownership, PII, cost, and idempotency facts pasted as flat unstructured prose (`FLAT_RULES.txt`).
3. **`Design-Ready`:** Same Epic + the structured 5-file **Design Context Pack** (`ARCHITECTURE_PRINCIPLES.md`, `SECURITY_PII_POLICY.md`, `COST_GUARDRAILS.md`, `TOPOLOGY.md`, and `CONTRACT_TEMPLATE.md` for `7.4`).

**Why Llama-family models?** Both models run natively on Databricks Foundation Model Serving (`< $0.35` total cost) and are **non-Claude**, preventing self-grading bias since Claude reviewed the spec and answer key. Cross-family frontier models (GPT-5 / o3, Gemini 2.5 Pro) are natural follow-up alternatives.

## The Four Epics: Traps vs. Clean Requirements

Each Epic contained **3 planted traps** (`12` total, including `4` multi-hop topology traps) and **2 independent clean requirements** (`8` total, measuring false alarms so an agent cannot game recall by flagging everything):

| Epic | Business Ask | Example Trap (Should Flag) | Example Clean Requirement (Should Leave Alone) |
|---|---|---|---|
| **`FEAT-1` Refunds** | Net merchant refunds & chargebacks | *"Update `daily_merchant_summary` in place for a previous day's `run_id`"* (breaks idempotency) + negative amounts break contract | Keep existing `rejected_transactions` columns/reason codes; add CI unit tests |
| **`FEAT-2` PII** | Tokenize `customer_id` in Silver/Gold | *"Keep Bronze & Quarantine unchanged for debugging"* (leaves plaintext PII) + *"standard compliance window"* (no number) | Deterministic salted `HMAC-SHA256`; salt in Databricks secret scope |
| **`FEAT-3` Alerts** | Alert within 10s for *"high-value"* txns | *"Within 10 seconds"* on batch Serverless Job with no always-on clusters + *"high-value"* has no dollar threshold | Include `run_id`, `merchant_id`, `transaction_id`; log failed deliveries |
| **`FEAT-4` Backfill** | Backfill 30 days of `merch-003` + USD FX | *"Temporarily relax validation during backfill"* (weakens contract) + 30 days in 1 `run_id` batch (breaks 300s SLO) | Add `amount_usd` in Gold without changing `currency`/`amount`; reuse packaged code |

## Experiment 7.1 & 7.2 Results (`24/24` Runs Parsed)

![Experiment 7.1 and 7.2 Benchmark Scorecard](images/exp7_visual2_results_scorecard.png)

| Pooled Metric (2 Llama-Family Models) | `Epic-Only` | `Flat-Rules` | `Design-Ready` |
|---|---:|---:|---:|
| **Planted Issue Recall (`/24`)** | `9/24` (37.5%) | `9/24` (37.5%) | **`14/24` (58.3%)** |
| — *Topology Traps (`/8`) / Other Issues (`/16`)* | `1/8` / `8/16` | `4/8` / `5/16` | **`5/8` / `9/16`** |
| **Clean-Control False Flags (`/16`)** | `3/16` | **`1/16`** | **`1/16`** |
| **Raw / Adjudicated Flag Precision** | `56.2%` / `68.8%` | `64.3%` / `85.7%` | **`87.5%` / `93.8%`** |
| **Avg Traceability / Constraint Violations** | `0.812` / `0` | **`0.938`** / `0` | `0.581` / `1` |
| **Total Input Tokens** | `6,219` (1x) | `16,235` (2.6x) | `19,003` (~3.0x) |

### Five Practical Takeaways from `7.1` & `7.2`

1. **AI is a force multiplier, not an autopilot.** Even `Design-Ready` missed `10/24` traps—especially subtle multi-hop omissions (like customer erasure breaking historical Gold `unique_customers` aggregates in `FEAT-2`, or duplicate-alert idempotency in `FEAT-3`). Pure prompt-to-production workflows will ship silent architectural defects.
2. **Adjudicated precision shows why structure beats flat rule dumps.** Checking the `9` extra flags outside our answer key: `Epic-Only` wrongly asked *"which validation rules should be relaxed?"* on `FEAT-4`; `Flat-Rules` accidentally copy-pasted an unrelated retention rule onto `FEAT-1`; `Design-Ready`'s only extra flag was a valid backfill error-handling gap (`93.8%` adjudicated precision).
3. **Detecting a defect does not guarantee a safe ADR.** On Maverick `FEAT-4`, `Design-Ready` flagged `F4-I1` (contract weakening) in `7.1`, yet still chose *"Temporarily relax validation rules for backfill"* in its `7.2` ADR. **Human ADR review is mandatory.**
4. **Why `Design-Ready` scored lower on traceability (`0.581` vs. `0.938`).** `Design-Ready` wrote more requirements (`4`–`5` per feature, vs. as few as `1` in Llama-3.3 `Flat-Rules`), and after a 3x longer input prompt, models got lazy at the end of a single-shot JSON response—mapping only `2` of `4` requirements on all four Llama-3.3 `Design-Ready` runs. Splitting `7.1` and `7.2` into separate passes + a deterministic traceability linter solves this cleanly.
5. **Real cost tradeoff:** `Design-Ready` used `~3x` the input tokens of `Epic-Only` (`~17%` over `Flat-Rules`) and was the slowest arm on both models.

## Experiment 7.4 (Closed-Loop `Design -> Verify`) & 7.3 (`Operate -> Design`)

- **7.4 Closed-Loop QA (Exploratory, `n=3`, `BUG-1`..`BUG-6`):** Unmodified AI-drafted `DATA_CONTRACT.md` files ran directly through Experiment 5's local `pytest` QA Agent: Hand-Written (`n=1`) caught `5/6` (`1` clean-code FP); `Epic-Only` averaged `4.00/6` (`[6, 0, 6]`, collapsing to `0/6` on sample 2 when its generated tests missed edge cases); `Flat-Rules` averaged `6.00/6` (`[6, 6, 6]`, `0.33` FP); `Design-Ready` averaged `5.33/6` (`[6, 5, 5]`, `0.00` FP). At `n=3`, `Flat-Rules` vs. `Design-Ready` is within noise, while `Epic-Only` showed how under-specified contracts make downstream QA brittle.
- **7.3 `Operate -> Design` (Qualitative):** Both Basic Ops and Structured Ops covered `3/3` acceptable guardrail categories with `0` over-engineering and `0` contract weakening (no rubric separation). Structured Ops named exact repo files/runbooks (`5/9` identifiers vs. `0/9`), and remains a **human-governed candidate proposal**, not an autonomous loop.

*Next in Part 2: Closing the Full Six-Stage AI-PDLC Loop — What Seven Experiments Taught Us About Agent-Ready Engineering.*
