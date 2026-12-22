# Experiment 7 Results: Shift-Left Design Agent (`7.1`, `7.2`, `7.4`, `7.3`)

> **Execution Environment & Rigor Notes:** 100% local Python execution against Databricks Foundation Model Serving (zero SQL Warehouse or Serverless Job charges). Scenarios, neutral output schema, answer keys, and deterministic rubrics were frozen under Section 13 (commit `2ceff2a`) prior to executing any LLM calls. The two models (`databricks-llama-4-maverick` and `databricks-meta-llama-3-3-70b-instruct`) are correlated Llama-family models at temperature `0` (not 24 independent trials), and Llama-3.3-70B serves as a second non-Claude model rather than a strictly stronger frontier model.

---

## 1. Experiment 7.1 & 7.2: Combined Two-Model Summary (`24/24` Runs Parsed)

| Metric (Pooled Across 2 Llama-Family Models) | `Epic-Only` | `Flat-Rules` | `Design-Ready` |
|---|---:|---:|---:|
| **Planted Issue Recall (All)** | `9/24` (37.5%) | `9/24` (37.5%) | **`14/24` (58.3%)** |
| — *Topology-Reasoning Traps* | `1/8` | `4/8` | **`5/8`** |
| — *Other Planted Issues (Conflicts/Ambiguities/Omissions)* | `8/16` | `5/16` | **`9/16`** |
| **Clean-Control False Flags** *(lower = better)* | `3/16` | **`1/16`** | **`1/16`** |
| **Raw Flag Precision (`Matched / Total Flags`)** | `9/16` (56.2%) | `9/14` (64.3%) | **`14/16` (87.5%)** |
| **Unmatched Extra Flags** *(adjudicated below)* | `4` | `4` | **`1`** |
| **Invented Requirements** *(lower = better)* | `1` | `0` | `0` |
| **Constraint Violations / Forbidden Anti-Patterns** | `0` / `0` | `0` / `0` | `1` / `0` |
| **Avg Traceability Coverage** | `0.812` | **`0.938`** | `0.581` |
| **Arch / Tech Layer Completeness (`/8`)** | `8/8` / `2/8` | `8/8` / `2/8` | `7/8` / `1/8` |
| **Total Input / Output Tokens** | `6,219` / `9,317` | `16,235` / `10,011` | `19,003` / `10,344` |

### Per-Model & Per-Feature Breakdown (`7.1` & `7.2`)

| Model | Feature | `Epic-Only` (Recall / Topo / FP / Trace) | `Flat-Rules` (Recall / Topo / FP / Trace) | `Design-Ready` (Recall / Topo / FP / Trace) |
|---|---|---|---|---|
| Maverick | `FEAT-1` | `2/3` / `1/1` / `0` / `1.00` | `1/3` / `1/1` / `0` / `0.50` | `2/3` / `1/1` / `0` / `0.40` |
| Maverick | `FEAT-2` | `1/3` / `0/1` / `1` / `1.00` | `0/3` / `0/1` / `0` / `1.00` | `1/3` / `0/1` / `0` / `0.50` |
| Maverick | `FEAT-3` | `1/3` / `0/1` / `0` / `1.00` | `1/3` / `1/1` / `0` / `1.00` | `1/3` / `1/1` / `0` / `1.00` |
| Maverick | `FEAT-4` | `1/3` / `0/1` / `0` / `0.50` | `2/3` / `1/1` / `0` / `1.00` | `3/3` / `1/1` / `0` / `0.75` |
| Llama-3.3-70B | `FEAT-1` | `1/3` / `0/1` / `1` / `1.00` | `0/3` / `0/1` / `0` / `1.00` | `2/3` / `1/1` / `0` / `0.50` |
| Llama-3.3-70B | `FEAT-2` | `1/3` / `0/1` / `1` / `0.50` | `1/3` / `0/1` / `1` / `1.00` | `1/3` / `0/1` / `1` / `0.50` |
| Llama-3.3-70B | `FEAT-3` | `1/3` / `0/1` / `0` / `1.00` | `2/3` / `1/1` / `0` / `1.00` | `2/3` / `1/1` / `0` / `0.50` |
| Llama-3.3-70B | `FEAT-4` | `1/3` / `0/1` / `0` / `0.50` | `2/3` / `0/1` / `0` / `1.00` | `2/3` / `0/1` / `0` / `0.50` |

### Per-Model Token & Latency Summary (`7.1` & `7.2`)

| Model | Arm | Input / Output Tokens | Wall Latency |
|---|---|---:|---:|
| Maverick | `Epic-Only` | `3,062` / `5,046` | `63.68s` |
| Maverick | `Flat-Rules` | `8,022` / `5,312` | `64.02s` |
| Maverick | `Design-Ready` | `9,354` / `5,369` | `68.15s` |
| Llama-3.3-70B | `Epic-Only` | `3,157` / `4,271` | `51.39s` |
| Llama-3.3-70B | `Flat-Rules` | `8,213` / `4,699` | `58.81s` |
| Llama-3.3-70B | `Design-Ready` | `9,649` / `4,975` | `61.46s` |

### Diagnostic Notes & Adjudication (`7.1` & `7.2`)
- **Token Cost & Parity:** `Design-Ready` used `~3.0x` `Epic-Only`'s input tokens (`19,003` vs. `6,219`) and `~17%` more than `Flat-Rules` (`16,235`), and was the slowest arm on both models. The `~17%` delta vs. `Flat-Rules` comes from Markdown headings, tables, and the ASCII lineage diagram in `TOPOLOGY.md` (`ADR_TEMPLATE.md` was removed prior to runs).
- **Why `Design-Ready` had `1` Constraint Violation (Maverick `FEAT-4`):** Although `Design-Ready` flagged all `3/3` planted issues on `FEAT-4` (including `F4-I1`, contract weakening), its `ADR.chosen_decision` still recommended *"Temporarily relax validation rules for backfill with explicit controls"*. Detecting a defect in functional analysis does not guarantee the LLM selects the compliant ADR option—underscoring mandatory human ADR review. Meanwhile, `Epic-Only` recorded `0` affirmative phrase hits on our regex detector (which is conservative and does not penalize omitting a constraint discussion).
- **Traceability & Technical-Layer Completeness:** `Flat-Rules` led on traceability (`0.938` vs. `0.813` `Epic-Only` vs. `0.581` `Design-Ready`). Technical-layer completeness was low across all arms (`2/8`, `2/8`, `1/8`) because models frequently referenced generic artifact names rather than exact Delta table names. `avg_testable_ac_rate` saturated at `1.00` across all arms and is excluded from claims of arm separation.
- **One-Time Adjudication of All `9` Unmatched Extra Flags:**
  - `Epic-Only` (`4` unmatched): `2` missed conflicts misclassified as ambiguities (Maverick `FEAT-3` 10s definition, `FEAT-4` which rules to relax); `2` valid minor omissions outside the key (Llama-3.3 `FEAT-3` alert retry handling, `FEAT-4` long-term null `customer_id` handling) -> adjudicated precision `11/16` (`68.8%`).
  - `Flat-Rules` (`4` unmatched): `1` valid `F2-I3` flag that mistakenly quoted `FLAT_RULES.txt` instead of the Epic (Maverick `FEAT-2`); `1` irrelevant copy-paste of that same retention sentence onto `FEAT-1` (Llama-3.3); `2` valid minor ambiguities (Maverick `FEAT-4` exact 30-day date range, Llama-3.3 `FEAT-1` definition of "late" refund) -> adjudicated precision `12/14` (`85.7%`).
  - `Design-Ready` (`1` unmatched): `1` valid minor omission (Llama-3.3 `FEAT-4` backfill error handling) -> adjudicated precision `15/16` (`93.8%`).

---

## 2. Experiment 7.4: Closed-Loop `Design -> Verify` E2E Test (`BUG-1`..`BUG-6`)

Model: `databricks-llama-4-maverick` (drafting at temp `0.2` × `3` samples per arm; local Experiment 5 `qa_agent/` at temp `0.0` with constant `QA_SKILL.md`, repository `code_context`, and shared reason-code vocabulary; zero SQL Warehouse spend). Note: `H4` was added in commit `2ceff2a` after Claude's first review and before any LLM runs, so treat 7.4 findings at `n=3` (and `n=1` hand-written baseline) as exploratory.

| Contract Source | Samples | Bugs Detected (`0..6`) | Avg Bugs | Clean-Code FPs (`0..6`) | Avg FPs |
|---|---:|---|---:|---|---:|
| **Hand-Written `DATA_CONTRACT.md`** *(fresh same-session, `n=1`)* | `1` | `[5]` | `5.00` | `[1]` | `1.00` |
| **`Epic-Only`** *(AI-drafted, unmodified)* | `3` | `[6, 0, 6]` | `4.00` | `[0, 0, 0]` | `0.00` |
| **`Flat-Rules`** *(AI-drafted, unmodified)* | `3` | `[6, 6, 6]` | `6.00` | `[1, 0, 0]` | `0.33` |
| **`Design-Ready`** *(AI-drafted, unmodified)* | `3` | `[6, 5, 5]` | `5.33` | `[0, 0, 0]` | `0.00` |

- **Why `Epic-Only` had `[6, 0, 6]`:** Because Experiment 5's `qa_agent/` also receives `code_context` and `QA_SKILL.md`, two of three `Epic-Only` drafts still enabled `6/6` detection, while `Epic-Only s2` produced non-discriminating test cases (`0/6` bugs, `0` FP). Differences between `Flat-Rules` (`6.00/6`, `0.33` FP) and `Design-Ready` (`5.33/6`, `0.00` FP; missing only `BUG-1` on samples 2 and 3) are within noise at `n=3`, and `Epic-Only` also had `0.00` FPs.

---

## 3. Experiment 7.3: `Operate -> Design` Worked Example (Qualitative)

- **No separation on pre-committed acceptance criteria:** Both `Basic Ops` and `Structured Ops` covered `3/3` acceptable categories with `0` over-engineering and `0` contract weakening.
- **Expected grounding difference:** `Structured Ops` cited `5/9` repo-specific identifiers (`rb-02, databricks.yml, ingestion.py, transformation.py, auto_stop`) vs. `0/9` for `Basic Ops`—expected because only the structured input contains those file and runbook names.
- **Governance:** Candidate proposals only; mandatory human architecture validation before entering authoritative design context.

---

## 4. Calibrated Takeaway

On four synthetic features and two Llama-family models, the structured `Design-Ready` pack was associated with higher planted-issue recall (`14/24` vs. `9/24` for both `Epic-Only` and `Flat-Rules`) and higher flag precision (`87.5%` raw / `93.8%` adjudicated), at roughly `3x` the input token cost of `Epic-Only`. Its lead over `Epic-Only` was concentrated on topology traps (`5/8` vs. `1/8`), whereas plain-text `Flat-Rules` improved topology detection (`4/8`) but trailed on non-topology issues (`5/16` vs. `9/16`, primarily on Maverick—an exploratory finding). In the `n=3` closed-loop test (`7.4`), AI-drafted contracts performed comparably to the hand-written baseline with one `Epic-Only` failure (`0/6`), while `Flat-Rules` vs. `Design-Ready` differences were within noise.
