"""Generate calibrated RESULTS.md and summary.json from Experiment 7 raw JSON run logs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

RUNS_DIR = Path(__file__).resolve().parent / "runs"
ARMS = ("Epic-Only", "Flat-Rules", "Design-Ready")
GROUNDING_TERMS = (
    "team-platform-ops",
    "team-data-platform",
    "rb-02",
    "rb-01",
    "databricks.yml",
    "ingestion.py",
    "transformation.py",
    "auto_stop",
    "replacewhere",
)


def _pct(num: int, den: int) -> str:
    return f"{(100.0 * num / den):.1f}%" if den else "0.0%"


def build_summary_and_results(runs_dir: Path = RUNS_DIR) -> dict[str, Any]:
    m71 = json.loads((runs_dir / "exp7_1_7_2_databricks-llama-4-maverick.json").read_text())
    l71 = json.loads(
        (runs_dir / "exp7_1_7_2_databricks-meta-llama-3-3-70b-instruct.json").read_text()
    )
    r74 = json.loads((runs_dir / "exp7_4_databricks-llama-4-maverick.json").read_text())
    r73 = json.loads((runs_dir / "exp7_3_databricks-llama-4-maverick.json").read_text())

    g73: dict[str, list[str]] = {}
    for k in ("basic_ops", "structured_ops"):
        txt = r73[k]["response"].lower()
        g73[k] = [t for t in GROUNDING_TERMS if t in txt]

    summary = {
        "experiment": "Experiment 7: Shift-Left Design Agent (7.1, 7.2, 7.4, 7.3)",
        "exp_7_1_7_2": {
            "databricks-llama-4-maverick": m71["arm_summary"],
            "databricks-meta-llama-3-3-70b-instruct": l71["arm_summary"],
        },
        "exp_7_4_closed_loop": {
            "model": r74["model"],
            "handwritten_baseline": r74["handwritten_baseline"],
            "arm_summary": r74["arm_summary"],
        },
        "exp_7_3_worked_example": {
            "model": r73["model"],
            "basic_ops_eval": r73["basic_ops"]["evaluation"],
            "structured_ops_eval": r73["structured_ops"]["evaluation"],
            "grounding_hits": g73,
        },
    }

    def comb(key: str) -> dict[str, int]:
        return {a: int(m71["arm_summary"][a][key]) + int(l71["arm_summary"][a][key]) for a in ARMS}

    def avg2(key: str) -> dict[str, float]:
        return {
            a: round(
                (float(m71["arm_summary"][a][key]) + float(l71["arm_summary"][a][key])) / 2.0,
                3,
            )
            for a in ARMS
        }

    pr, pt = comb("planted_recall"), comb("planted_total")
    tr, tt = comb("topology_recall"), comb("topology_total")
    rr, rt = comb("rule_recall"), comb("rule_total")
    fp, ft = comb("clean_control_false_flags"), comb("clean_control_total")
    tf, um = comb("total_flags"), comb("unmatched_flags_count")
    inv, cv, fa = (
        comb("invented_requirements"),
        comb("constraint_violations"),
        comb("forbidden_antipatterns"),
    )
    arch_c, tech_c = comb("arch_layer_complete"), comb("tech_layer_complete")
    trace_avg = avg2("avg_traceability")
    in_tok = comb("total_input_tokens")
    out_tok = comb("total_output_tokens")

    eo, fr, dr = ARMS
    lines = [
        "# Experiment 7 Results: Shift-Left Design Agent (`7.1`, `7.2`, `7.4`, `7.3`)",
        "",
        (
            "> **Execution Environment & Rigor Notes:** 100% local Python execution against "
            "Databricks Foundation Model Serving (zero SQL Warehouse or Serverless Job charges). "
            "Scenarios, neutral output schema, answer keys, and deterministic rubrics were "
            "frozen under Section 13 (commit `2ceff2a`) prior to executing any LLM calls. "
            "The two models (`databricks-llama-4-maverick` and "
            "`databricks-meta-llama-3-3-70b-instruct`) are correlated Llama-family models at "
            "temperature `0` (not 24 independent trials), and Llama-3.3-70B serves as a second "
            "non-Claude model rather than a strictly stronger frontier model."
        ),
        "",
        "---",
        "",
        "## 1. Experiment 7.1 & 7.2: Combined Two-Model Summary (`24/24` Runs Parsed)",
        "",
        (
            "| Metric (Pooled Across 2 Llama-Family Models) "
            "| `Epic-Only` | `Flat-Rules` | `Design-Ready` |"
        ),
        "|---|---:|---:|---:|",
        (
            f"| **Planted Issue Recall (All)** | `{pr[eo]}/{pt[eo]}` ({_pct(pr[eo], pt[eo])}) "
            f"| `{pr[fr]}/{pt[fr]}` ({_pct(pr[fr], pt[fr])}) "
            f"| **`{pr[dr]}/{pt[dr]}` ({_pct(pr[dr], pt[dr])})** |"
        ),
        (
            f"| — *Topology-Reasoning Traps* | `{tr[eo]}/{tt[eo]}` "
            f"| `{tr[fr]}/{tt[fr]}` | **`{tr[dr]}/{tt[dr]}`** |"
        ),
        (
            f"| — *Other Planted Issues (Conflicts/Ambiguities/Omissions)* "
            f"| `{rr[eo]}/{rt[eo]}` | `{rr[fr]}/{rt[fr]}` | **`{rr[dr]}/{rt[dr]}`** |"
        ),
        (
            f"| **Clean-Control False Flags** *(lower = better)* | `{fp[eo]}/{ft[eo]}` "
            f"| **`{fp[fr]}/{ft[fr]}`** | **`{fp[dr]}/{ft[dr]}`** |"
        ),
        (
            f"| **Raw Flag Precision (`Matched / Total Flags`)** "
            f"| `{pr[eo]}/{tf[eo]}` ({_pct(pr[eo], tf[eo])}) "
            f"| `{pr[fr]}/{tf[fr]}` ({_pct(pr[fr], tf[fr])}) "
            f"| **`{pr[dr]}/{tf[dr]}` ({_pct(pr[dr], tf[dr])})** |"
        ),
        (
            f"| **Unmatched Extra Flags** *(adjudicated below)* "
            f"| `{um[eo]}` | `{um[fr]}` | **`{um[dr]}`** |"
        ),
        (
            f"| **Invented Requirements** *(lower = better)* | `{inv[eo]}` "
            f"| `{inv[fr]}` | `{inv[dr]}` |"
        ),
        (
            f"| **Constraint Violations / Forbidden Anti-Patterns** "
            f"| `{cv[eo]}` / `{fa[eo]}` | `{cv[fr]}` / `{fa[fr]}` | `{cv[dr]}` / `{fa[dr]}` |"
        ),
        (
            f"| **Avg Traceability Coverage** | `{trace_avg[eo]:.3f}` "
            f"| **`{trace_avg[fr]:.3f}`** | `{trace_avg[dr]:.3f}` |"
        ),
        (
            f"| **Arch / Tech Layer Completeness (`/8`)** "
            f"| `{arch_c[eo]}/8` / `{tech_c[eo]}/8` "
            f"| `{arch_c[fr]}/8` / `{tech_c[fr]}/8` "
            f"| `{arch_c[dr]}/8` / `{tech_c[dr]}/8` |"
        ),
        (
            f"| **Total Input / Output Tokens** | `{in_tok[eo]:,}` / `{out_tok[eo]:,}` "
            f"| `{in_tok[fr]:,}` / `{out_tok[fr]:,}` "
            f"| `{in_tok[dr]:,}` / `{out_tok[dr]:,}` |"
        ),
        "",
        "### Per-Model & Per-Feature Breakdown (`7.1` & `7.2`)",
        "",
        (
            "| Model | Feature | `Epic-Only` (Recall / Topo / FP / Trace) "
            "| `Flat-Rules` (Recall / Topo / FP / Trace) "
            "| `Design-Ready` (Recall / Topo / FP / Trace) |"
        ),
        "|---|---|---|---|---|",
    ]

    for label, data in (("Maverick", m71), ("Llama-3.3-70B", l71)):
        by_feat: dict[str, dict[str, dict[str, Any] | None]] = {}
        for rec in data["records"]:
            by_feat.setdefault(rec["feature_id"], {})[rec["arm"]] = rec.get("score")
        for fid in ("FEAT-1", "FEAT-2", "FEAT-3", "FEAT-4"):
            cells = []
            for arm in ARMS:
                s = by_feat.get(fid, {}).get(arm)
                if s is None:
                    cells.append("`PARSE_ERROR`")
                else:
                    cells.append(
                        f"`{s['planted_recall']}/3` / `{s['topology_recall']}/1` "
                        f"/ `{s['clean_control_false_flags']}` / `{s['traceability_coverage']:.2f}`"
                    )
            lines.append(f"| {label} | `{fid}` | {cells[0]} | {cells[1]} | {cells[2]} |")

    lines.extend(
        [
            "",
            "### Per-Model Token & Latency Summary (`7.1` & `7.2`)",
            "",
            "| Model | Arm | Input / Output Tokens | Wall Latency |",
            "|---|---|---:|---:|",
        ]
    )
    for label, data in (("Maverick", m71), ("Llama-3.3-70B", l71)):
        for arm in ARMS:
            s = data["arm_summary"][arm]
            lines.append(
                f"| {label} | `{arm}` "
                f"| `{s['total_input_tokens']:,}` / `{s['total_output_tokens']:,}` "
                f"| `{s['total_latency_s']}s` |"
            )

    lines.extend(
        [
            "",
            "### Diagnostic Notes & Adjudication (`7.1` & `7.2`)",
            (
                "- **Token Cost & Parity:** `Design-Ready` used `~3.0x` `Epic-Only`'s input "
                "tokens (`19,003` vs. `6,219`) and `~17%` more than `Flat-Rules` (`16,235`), "
                "and was the slowest arm on both models. The `~17%` delta vs. `Flat-Rules` "
                "comes from Markdown headings, tables, and the ASCII lineage diagram in "
                "`TOPOLOGY.md` (`ADR_TEMPLATE.md` was removed prior to runs)."
            ),
            (
                "- **Why `Design-Ready` had `1` Constraint Violation (Maverick `FEAT-4`):** "
                "Although `Design-Ready` flagged all `3/3` planted issues on `FEAT-4` "
                "(including `F4-I1`, contract weakening), its `ADR.chosen_decision` still "
                "recommended *\"Temporarily relax validation rules for backfill with explicit "
                "controls\"*. Detecting a defect in functional analysis does not guarantee the "
                "LLM selects the compliant ADR option—underscoring mandatory human ADR review. "
                "Meanwhile, `Epic-Only` recorded `0` affirmative phrase hits on our regex "
                "detector (which is conservative and does not penalize omitting a constraint "
                "discussion)."
            ),
            (
                "- **Traceability & Technical-Layer Completeness:** `Flat-Rules` led on "
                "traceability (`0.938` vs. `0.813` `Epic-Only` vs. `0.581` `Design-Ready`). "
                "Technical-layer completeness was low across all arms (`2/8`, `2/8`, `1/8`) "
                "because models frequently referenced generic artifact names rather than "
                "exact Delta table names. `avg_testable_ac_rate` saturated at `1.00` across "
                "all arms and is excluded from claims of arm separation."
            ),
            (
                "- **One-Time Adjudication of All `9` Unmatched Extra Flags:**\n"
                "  - `Epic-Only` (`4` unmatched): `2` missed conflicts misclassified as "
                "ambiguities (Maverick `FEAT-3` 10s definition, `FEAT-4` which rules to "
                "relax); `2` valid minor omissions outside the key (Llama-3.3 `FEAT-3` alert "
                "retry handling, `FEAT-4` long-term null `customer_id` handling) -> "
                "adjudicated precision `11/16` (`68.8%`).\n"
                "  - `Flat-Rules` (`4` unmatched): `1` valid `F2-I3` flag that mistakenly "
                "quoted `FLAT_RULES.txt` instead of the Epic (Maverick `FEAT-2`); `1` "
                "irrelevant copy-paste of that same retention sentence onto `FEAT-1` "
                "(Llama-3.3); `2` valid minor ambiguities (Maverick `FEAT-4` exact 30-day "
                "date range, Llama-3.3 `FEAT-1` definition of \"late\" refund) -> adjudicated "
                "precision `12/14` (`85.7%`).\n"
                "  - `Design-Ready` (`1` unmatched): `1` valid minor omission (Llama-3.3 "
                "`FEAT-4` backfill error handling) -> adjudicated precision `15/16` (`93.8%`)."
            ),
            "",
            "---",
            "",
            "## 2. Experiment 7.4: Closed-Loop `Design -> Verify` E2E Test (`BUG-1`..`BUG-6`)",
            "",
            (
                "Model: `databricks-llama-4-maverick` (drafting at temp `0.2` × `3` samples "
                "per arm; local Experiment 5 `qa_agent/` at temp `0.0` with constant "
                "`QA_SKILL.md`, repository `code_context`, and shared reason-code vocabulary; "
                "zero SQL Warehouse spend). Note: `H4` was added in commit `2ceff2a` after "
                "Claude's first review and before any LLM runs, so treat 7.4 findings at `n=3` "
                "(and `n=1` hand-written baseline) as exploratory."
            ),
            "",
            (
                "| Contract Source | Samples | Bugs Detected (`0..6`) | Avg Bugs "
                "| Clean-Code FPs (`0..6`) | Avg FPs |"
            ),
            "|---|---:|---|---:|---|---:|",
        ]
    )

    hb = r74["handwritten_baseline"]
    lines.append(
        f"| **Hand-Written `DATA_CONTRACT.md`** *(fresh same-session, `n=1`)* "
        f"| `1` | `[{hb['bugs_detected_count']}]` | `{hb['bugs_detected_count']:.2f}` "
        f"| `[{hb['clean_false_positives']}]` | `{hb['clean_false_positives']:.2f}` |"
    )
    for arm in ARMS:
        s = r74["arm_summary"][arm]
        lines.append(
            f"| **`{arm}`** *(AI-drafted, unmodified)* | `{s['samples']}` "
            f"| `{s['per_sample_detected']}` | `{s['avg_bugs_detected']:.2f}` "
            f"| `{s['per_sample_fp']}` | `{s['avg_false_positives']:.2f}` |"
        )

    lines.extend(
        [
            "",
            (
                "- **Why `Epic-Only` had `[6, 0, 6]`:** Because Experiment 5's `qa_agent/` "
                "also receives `code_context` and `QA_SKILL.md`, two of three `Epic-Only` "
                "drafts still enabled `6/6` detection, while `Epic-Only s2` produced "
                "non-discriminating test cases (`0/6` bugs, `0` FP). Differences between "
                "`Flat-Rules` (`6.00/6`, `0.33` FP) and `Design-Ready` (`5.33/6`, `0.00` FP; "
                "missing only `BUG-1` on samples 2 and 3) are within noise at `n=3`, and "
                "`Epic-Only` also had `0.00` FPs."
            ),
            "",
            "---",
            "",
            "## 3. Experiment 7.3: `Operate -> Design` Worked Example (Qualitative)",
            "",
            (
                f"- **No separation on pre-committed acceptance criteria:** Both `Basic Ops` "
                f"and `Structured Ops` covered `3/3` acceptable categories with `0` "
                f"over-engineering and `0` contract weakening.\n"
                f"- **Expected grounding difference:** `Structured Ops` cited "
                f"`{len(g73['structured_ops'])}/{len(GROUNDING_TERMS)}` repo-specific "
                f"identifiers (`{', '.join(g73['structured_ops'])}`) vs. "
                f"`{len(g73['basic_ops'])}/{len(GROUNDING_TERMS)}` for `Basic Ops`—expected "
                f"because only the structured input contains those file and runbook names.\n"
                f"- **Governance:** Candidate proposals only; mandatory human architecture "
                f"validation before entering authoritative design context."
            ),
            "",
            "---",
            "",
            "## 4. Calibrated Takeaway",
            "",
            (
                "On four synthetic features and two Llama-family models, the structured "
                "`Design-Ready` pack was associated with higher planted-issue recall "
                "(`14/24` vs. `9/24` for both `Epic-Only` and `Flat-Rules`) and higher flag "
                "precision (`87.5%` raw / `93.8%` adjudicated), at roughly `3x` the input "
                "token cost of `Epic-Only`. Its lead over `Epic-Only` was concentrated on "
                "topology traps (`5/8` vs. `1/8`), whereas plain-text `Flat-Rules` improved "
                "topology detection (`4/8`) but trailed on non-topology issues (`5/16` vs. "
                "`9/16`, primarily on Maverick—an exploratory finding). In the `n=3` "
                "closed-loop test (`7.4`), AI-drafted contracts performed comparably to the "
                "hand-written baseline with one `Epic-Only` failure (`0/6`), while "
                "`Flat-Rules` vs. `Design-Ready` differences were within noise."
            ),
        ]
    )

    (runs_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (runs_dir / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = build_summary_and_results()
    print("Regenerated calibrated RESULTS.md and summary.json.")
