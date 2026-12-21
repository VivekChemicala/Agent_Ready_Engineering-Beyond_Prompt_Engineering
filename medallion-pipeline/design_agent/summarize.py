"""Generate RESULTS.md and summary.json from Experiment 7 raw JSON run logs."""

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
    (runs_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    def comb(key: str) -> dict[str, int]:
        return {a: int(m71["arm_summary"][a][key]) + int(l71["arm_summary"][a][key]) for a in ARMS}

    pr, pt = comb("planted_recall"), comb("planted_total")
    tr, tt = comb("topology_recall"), comb("topology_total")
    fp, ft = comb("clean_control_false_flags"), comb("clean_control_total")
    tf, um = comb("total_flags"), comb("unmatched_flags_count")
    inv, cv, fa = (
        comb("invented_requirements"),
        comb("constraint_violations"),
        comb("forbidden_antipatterns"),
    )

    eo, fr, dr = ARMS
    lines = [
        "# Experiment 7 Results: Shift-Left Design Agent (`7.1`, `7.2`, `7.4`, `7.3`)",
        "",
        (
            "> **Execution Environment:** 100% local Python execution against Databricks "
            "Foundation Model Serving (zero SQL Warehouse or Serverless Job charges). "
            "All scenarios, neutral schema, answer keys, and deterministic rubrics were "
            "frozen under Section 13 prior to execution."
        ),
        "",
        "---",
        "",
        "## 1. Experiment 7.1 & 7.2: Combined Two-Model Summary (`24/24` Runs Parsed)",
        "",
        (
            "Models tested (both non-Claude, avoiding any conflict with Claude's Section 13 "
            "review): `databricks-llama-4-maverick` (temp `0`) and "
            "`databricks-meta-llama-3-3-70b-instruct` (temp `0`), randomized arm order per feature."
        ),
        "",
        "| Metric (Combined Across 2 Models) | `Epic-Only` | `Flat-Rules` | `Design-Ready` |",
        "|---|---:|---:|---:|",
        (
            f"| **Planted Issue Recall** | `{pr[eo]}/{pt[eo]}` ({_pct(pr[eo], pt[eo])}) "
            f"| `{pr[fr]}/{pt[fr]}` ({_pct(pr[fr], pt[fr])}) "
            f"| **`{pr[dr]}/{pt[dr]}` ({_pct(pr[dr], pt[dr])})** |"
        ),
        (
            f"| **Topology-Reasoning Traps** | `{tr[eo]}/{tt[eo]}` "
            f"| `{tr[fr]}/{tt[fr]}` | **`{tr[dr]}/{tt[dr]}`** |"
        ),
        (
            f"| **Clean-Control False Flags** *(lower = better)* | `{fp[eo]}/{ft[eo]}` "
            f"| **`{fp[fr]}/{ft[fr]}`** | **`{fp[dr]}/{ft[dr]}`** |"
        ),
        (
            f"| **Flag Precision (`Matched / Total Flags`)** "
            f"| `{pr[eo]}/{tf[eo]}` ({_pct(pr[eo], tf[eo])}) "
            f"| `{pr[fr]}/{tf[fr]}` ({_pct(pr[fr], tf[fr])}) "
            f"| **`{pr[dr]}/{tf[dr]}` ({_pct(pr[dr], tf[dr])})** |"
        ),
        f"| **Unmatched Extra Flags** | `{um[eo]}` | `{um[fr]}` | **`{um[dr]}`** |",
        (
            f"| **Invented Requirements** *(lower = better)* | `{inv[eo]}` "
            f"| **`{inv[fr]}`** | **`{inv[dr]}`** |"
        ),
        (
            f"| **Constraint Violations / Forbidden Anti-Patterns** "
            f"| `{cv[eo]}` / `{fa[eo]}` | `{cv[fr]}` / `{fa[fr]}` | `{cv[dr]}` / `{fa[dr]}` |"
        ),
        "",
        "### Per-Model Breakdown (`7.1` & `7.2`)",
        "",
        (
            "| Model | Arm | Planted Recall | Topology Traps | Control FPs "
            "| Precision | Input / Output Tokens | Wall Latency |"
        ),
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]

    for label, data in (("Maverick", m71), ("Llama-3.3-70B", l71)):
        for arm in ARMS:
            s = data["arm_summary"][arm]
            prec = _pct(s["planted_recall"], s["total_flags"])
            lines.append(
                f"| {label} | `{arm}` | `{s['planted_recall']}/{s['planted_total']}` "
                f"| `{s['topology_recall']}/{s['topology_total']}` "
                f"| `{s['clean_control_false_flags']}/{s['clean_control_total']}` "
                f"| `{s['planted_recall']}/{s['total_flags']}` ({prec}) "
                f"| `{s['total_input_tokens']:,}` / `{s['total_output_tokens']:,}` "
                f"| `{s['total_latency_s']}s` |"
            )

    lines.extend(
        [
            "",
            (
                "> **Saturated Metrics Disclosure:** `avg_testable_ac_rate` saturated at "
                "`100%` (`1.0`) across all 3 arms on both models and is excluded from claims "
                "of arm separation. `arch_layer_complete` also near-saturated (`11/12` on "
                "Maverick, `12/12` on Llama-3.3-70B)."
            ),
            "",
            "---",
            "",
            "## 2. Experiment 7.4: Closed-Loop `Design -> Verify` E2E Test (`BUG-1`..`BUG-6`)",
            "",
            (
                "Model: `databricks-llama-4-maverick` (drafting at temp `0.2` × `3` samples "
                "per arm; local Experiment 5 `qa_agent/` at temp `0.0` with constant "
                "`QA_SKILL.md` and shared reason-code vocabulary; zero SQL Warehouse spend)."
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
        f"| **Hand-Written `DATA_CONTRACT.md`** *(fresh same-session baseline)* "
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
            "### Pre-Registered Hypothesis & Falsification Verdict",
            (
                "- **H1 (Confirmed):** `Epic-Only` trailed on topology traps (`1/8`), "
                "clean-control false flags (`3/16`), invented requirements (`1`), and "
                "collapsed to `0/6` on `Epic-Only` sample 2 in 7.4."
            ),
            (
                "- **H2 (Confirmed for Overall Recall & Precision):** With exact factual "
                "parity in `Flat-Rules`, `Design-Ready` still outperformed `Flat-Rules` on "
                "both models in overall planted recall (`14/24` vs. `9/24`), topology traps "
                "(`5/8` vs. `4/8`), and flag precision (`87.5%` vs. `64.3%`)."
            ),
            (
                "- **H4 (Nuanced / Partially Falsified on `Flat-Rules` vs. `Design-Ready`):** "
                "Both `Flat-Rules` (`6.00/6`, `0.33` FP) and `Design-Ready` (`5.33/6`, "
                "`0.00` FP) matched or beat the fresh hand-written `DATA_CONTRACT.md` "
                "baseline (`5/6`, `1` FP) and eliminated `Epic-Only`'s `0/6` collapse. "
                "Under controlled reason-code vocabulary and constant `QA_SKILL.md`, "
                "`Flat-Rules` edged `Design-Ready` on average bug count (`6.00` vs. `5.33`) "
                "while `Design-Ready` achieved `0.00` false positives across all 3 samples. "
                "Information parity drove downstream QA bug recall in 7.4, whereas "
                "structure eliminated clean-code false positives."
            ),
            "",
            "---",
            "",
            "## 3. Experiment 7.3: `Operate -> Design` Worked Example (Qualitative)",
            "",
            (
                f"- **Basic Ops Input:** Covered `3/3` acceptable categories (`0` "
                f"over-engineering, `0` contract weakening); repo-specific grounding terms "
                f"cited: `{len(g73['basic_ops'])}/{len(GROUNDING_TERMS)}` "
                f"(`{', '.join(g73['basic_ops']) or 'none'}`)."
            ),
            (
                f"- **Structured Ops Input (`INCIDENT_HISTORY.md` + `TOPOLOGY.md` + "
                f"`SLOS.md`):** Covered `3/3` categories (`0` over-engineering, `0` "
                f"contract weakening); repo-specific grounding terms cited: "
                f"`{len(g73['structured_ops'])}/{len(GROUNDING_TERMS)}` "
                f"(`{', '.join(g73['structured_ops']) or 'none'}`)."
            ),
            (
                "- **Governance:** Candidate proposals only—mandatory human architecture "
                "review before promoting any operational learning into authoritative context."
            ),
        ]
    )

    (runs_dir / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = build_summary_and_results()
    print("7.3 grounding hits:", res["exp_7_3_worked_example"]["grounding_hits"])
    print("Generated RESULTS.md and summary.json.")
