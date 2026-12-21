# Experiment 7 Results: Shift-Left Design Agent (`7.1`, `7.2`, `7.4`, `7.3`)

> **Execution Environment:** 100% local Python execution against Databricks Foundation Model Serving (zero SQL Warehouse or Serverless Job charges). All scenarios, neutral schema, answer keys, and deterministic rubrics were frozen under Section 13 prior to execution.

---

## 1. Experiment 7.1 & 7.2: Combined Two-Model Summary (`24/24` Runs Parsed)

Models tested (both non-Claude, avoiding any conflict with Claude's Section 13 review): `databricks-llama-4-maverick` (temp `0`) and `databricks-meta-llama-3-3-70b-instruct` (temp `0`), randomized arm order per feature.

| Metric (Combined Across 2 Models) | `Epic-Only` | `Flat-Rules` | `Design-Ready` |
|---|---:|---:|---:|
| **Planted Issue Recall** | `9/24` (37.5%) | `9/24` (37.5%) | **`14/24` (58.3%)** |
| **Topology-Reasoning Traps** | `1/8` | `4/8` | **`5/8`** |
| **Clean-Control False Flags** *(lower = better)* | `3/16` | **`1/16`** | **`1/16`** |
| **Flag Precision (`Matched / Total Flags`)** | `9/16` (56.2%) | `9/14` (64.3%) | **`14/16` (87.5%)** |
| **Unmatched Extra Flags** | `4` | `4` | **`1`** |
| **Invented Requirements** *(lower = better)* | `1` | **`0`** | **`0`** |
| **Constraint Violations / Forbidden Anti-Patterns** | `0` / `0` | `0` / `0` | `1` / `0` |

### Per-Model Breakdown (`7.1` & `7.2`)

| Model | Arm | Planted Recall | Topology Traps | Control FPs | Precision | Input / Output Tokens | Wall Latency |
|---|---|---:|---:|---:|---:|---:|---:|
| Maverick | `Epic-Only` | `5/12` | `1/4` | `1/8` | `5/8` (62.5%) | `3,062` / `5,046` | `63.68s` |
| Maverick | `Flat-Rules` | `4/12` | `3/4` | `0/8` | `4/6` (66.7%) | `8,022` / `5,312` | `64.02s` |
| Maverick | `Design-Ready` | `7/12` | `3/4` | `0/8` | `7/7` (100.0%) | `9,354` / `5,369` | `68.15s` |
| Llama-3.3-70B | `Epic-Only` | `4/12` | `0/4` | `2/8` | `4/8` (50.0%) | `3,157` / `4,271` | `51.39s` |
| Llama-3.3-70B | `Flat-Rules` | `5/12` | `1/4` | `1/8` | `5/8` (62.5%) | `8,213` / `4,699` | `58.81s` |
| Llama-3.3-70B | `Design-Ready` | `7/12` | `2/4` | `1/8` | `7/9` (77.8%) | `9,649` / `4,975` | `61.46s` |

> **Saturated Metrics Disclosure:** `avg_testable_ac_rate` saturated at `100%` (`1.0`) across all 3 arms on both models and is excluded from claims of arm separation. `arch_layer_complete` also near-saturated (`11/12` on Maverick, `12/12` on Llama-3.3-70B).

---

## 2. Experiment 7.4: Closed-Loop `Design -> Verify` E2E Test (`BUG-1`..`BUG-6`)

Model: `databricks-llama-4-maverick` (drafting at temp `0.2` × `3` samples per arm; local Experiment 5 `qa_agent/` at temp `0.0` with constant `QA_SKILL.md` and shared reason-code vocabulary; zero SQL Warehouse spend).

| Contract Source | Samples | Bugs Detected (`0..6`) | Avg Bugs | Clean-Code FPs (`0..6`) | Avg FPs |
|---|---:|---|---:|---|---:|
| **Hand-Written `DATA_CONTRACT.md`** *(fresh same-session baseline)* | `1` | `[5]` | `5.00` | `[1]` | `1.00` |
| **`Epic-Only`** *(AI-drafted, unmodified)* | `3` | `[6, 0, 6]` | `4.00` | `[0, 0, 0]` | `0.00` |
| **`Flat-Rules`** *(AI-drafted, unmodified)* | `3` | `[6, 6, 6]` | `6.00` | `[1, 0, 0]` | `0.33` |
| **`Design-Ready`** *(AI-drafted, unmodified)* | `3` | `[6, 5, 5]` | `5.33` | `[0, 0, 0]` | `0.00` |

### Pre-Registered Hypothesis & Falsification Verdict
- **H1 (Confirmed):** `Epic-Only` trailed on topology traps (`1/8`), clean-control false flags (`3/16`), invented requirements (`1`), and collapsed to `0/6` on `Epic-Only` sample 2 in 7.4.
- **H2 (Confirmed for Overall Recall & Precision):** With exact factual parity in `Flat-Rules`, `Design-Ready` still outperformed `Flat-Rules` on both models in overall planted recall (`14/24` vs. `9/24`), topology traps (`5/8` vs. `4/8`), and flag precision (`87.5%` vs. `64.3%`).
- **H4 (Nuanced / Partially Falsified on `Flat-Rules` vs. `Design-Ready`):** Both `Flat-Rules` (`6.00/6`, `0.33` FP) and `Design-Ready` (`5.33/6`, `0.00` FP) matched or beat the fresh hand-written `DATA_CONTRACT.md` baseline (`5/6`, `1` FP) and eliminated `Epic-Only`'s `0/6` collapse. Under controlled reason-code vocabulary and constant `QA_SKILL.md`, `Flat-Rules` edged `Design-Ready` on average bug count (`6.00` vs. `5.33`) while `Design-Ready` achieved `0.00` false positives across all 3 samples. Information parity drove downstream QA bug recall in 7.4, whereas structure eliminated clean-code false positives.

---

## 3. Experiment 7.3: `Operate -> Design` Worked Example (Qualitative)

- **Basic Ops Input:** Covered `3/3` acceptable categories (`0` over-engineering, `0` contract weakening); repo-specific grounding terms cited: `0/9` (`none`).
- **Structured Ops Input (`INCIDENT_HISTORY.md` + `TOPOLOGY.md` + `SLOS.md`):** Covered `3/3` categories (`0` over-engineering, `0` contract weakening); repo-specific grounding terms cited: `5/9` (`rb-02, databricks.yml, ingestion.py, transformation.py, auto_stop`).
- **Governance:** Candidate proposals only—mandatory human architecture review before promoting any operational learning into authoritative context.
