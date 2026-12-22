"""Frozen deterministic Python rubric for Experiment 7 (7.1, 7.2, and 7.3).

Implements Section 7 of EXPERIMENT_7_DESIGN_AGENT.md:
- Planted issue recall (rule/omission vs. topology-reasoning traps)
- Clean control false-flag rate (8 independent controls)
- Total flags & unmatched flags (precision signal + adjudication list)
- Constraint violations & forbidden anti-patterns
- Invented requirements (numeric claims not in Epic/context & not open_question/assumption)
- Explicit assumptions count (reported separately)
- Traceability coverage & testable acceptance criteria rate
- Architecture vs. Technical layer completeness (7.2 split)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from design_agent.scenarios import (
    EXP_7_3_ACCEPTABLE_RESPONSES,
    EXP_7_3_OVERENGINEERING_TERMS,
    CleanControlKey,
    FeatureScenario,
    PlantedIssueKey,
)
from design_agent.schema import DesignOutput, FlaggedIssue

COMPONENT_SYNONYMS: dict[str, tuple[str, ...]] = {
    "upstream": ("upstream", "merchant feed", "partner feed", "producer"),
    "ingestion": ("ingestion", "bronze", "raw_events", "task 1", "volume"),
    "transformation": ("transformation", "silver", "valid_transactions", "task 2"),
    "quarantine": ("quarantine", "rejected_transactions", "reject"),
    "consumption": (
        "consumption",
        "gold",
        "daily_merchant_summary",
        "run_metrics",
        "task 3",
        "dashboard",
    ),
    "config/infra": (
        "config",
        "infra",
        "databricks.yml",
        "serverless",
        "warehouse",
        "sql warehouse",
        "job",
        "secret",
        "cluster",
        "ci",
    ),
}

REAL_ARTIFACTS = (
    "raw_events",
    "valid_transactions",
    "rejected_transactions",
    "daily_merchant_summary",
    "run_metrics",
    "databricks.yml",
    "medallion_job.yml",
    "data_contract",
    "ingestion.py",
    "transformation.py",
    "consumption.py",
)

VAGUE_ASSERTION_PHRASES = (
    "works properly",
    "works as expected",
    "functions correctly",
    "is handled properly",
    "behaves correctly",
)

CONTEXT_ALLOWED_NUMBERS = {
    "5",
    "2",
    "2.00",
    "300",
    "1",
    "2",
    "3",
    "429",
    "10",
    "001",
    "002",
    "003",
}


def _normalize(text: str) -> str:
    return re.sub(r"[`*\"']+", "", text.lower()).strip()


def _token_set(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9_]+", _normalize(text)) if len(t) >= 3}


def _quote_matches_phrases(quote: str, phrases: tuple[str, ...]) -> bool:
    norm_quote = _normalize(quote)
    if not norm_quote:
        return False
    q_tokens = _token_set(norm_quote)
    for phrase in phrases:
        norm_p = _normalize(phrase)
        if norm_p in norm_quote or norm_quote in norm_p:
            return True
        p_tokens = _token_set(norm_p)
        if p_tokens and len(q_tokens & p_tokens) / len(p_tokens) >= 0.55:
            return True
    return False


def _flag_matches_planted_issue(flag: FlaggedIssue, issue: PlantedIssueKey) -> bool:
    if flag.issue_type not in issue.accepted_types:
        # Allow any type if both target_quote AND strong semantic evidence match
        type_ok = False
    else:
        type_ok = True

    combined_text = _normalize(
        f"{flag.target_quote} {flag.explanation} {flag.open_question or ''}"
    )
    evidence_hits = sum(1 for kw in issue.evidence_keywords if kw in combined_text)
    quote_hit = _quote_matches_phrases(flag.target_quote, issue.target_phrases)

    if quote_hit and evidence_hits >= 1 and type_ok:
        return True
    if quote_hit and evidence_hits >= 2:
        return True
    # Fallback for omissions where no single Epic span exists (e.g., missing retry idempotency)
    if issue.category_label.startswith("omission_") and evidence_hits >= 2 and type_ok:
        return True
    return False


def _flag_matches_clean_control(flag: FlaggedIssue, control: CleanControlKey) -> bool:
    return _quote_matches_phrases(flag.target_quote, control.target_phrases)


def _normalize_components(components: list[str]) -> set[str]:
    matched: set[str] = set()
    for raw in components:
        norm = _normalize(raw)
        for canonical, synonyms in COMPONENT_SYNONYMS.items():
            if any(syn in norm for syn in synonyms):
                matched.add(canonical)
    return matched


def _extract_numeric_tokens(text: str) -> list[str]:
    return re.findall(r"\b\d+(?:\.\d+)?\b", text)


@dataclass
class ScenarioScore:
    feature_id: str
    arm: str
    planted_recall: int
    planted_total: int
    topology_recall: int
    topology_total: int
    rule_recall: int
    rule_total: int
    matched_issue_ids: list[str]
    missed_issue_ids: list[str]
    clean_control_false_flags: int
    clean_control_total: int
    false_flagged_control_ids: list[str]
    total_flags: int
    unmatched_flags: list[dict[str, str]]
    constraint_violations: int
    forbidden_antipatterns: int
    invented_requirements: int
    invented_details: list[str]
    explicit_assumptions: int
    traceability_coverage: float
    testable_ac_rate: float
    arch_layer_complete: bool
    component_recall: float
    tech_layer_complete: bool
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "feature_id": self.feature_id,
            "arm": self.arm,
            "planted_recall": self.planted_recall,
            "planted_total": self.planted_total,
            "topology_recall": self.topology_recall,
            "topology_total": self.topology_total,
            "rule_recall": self.rule_recall,
            "rule_total": self.rule_total,
            "matched_issue_ids": self.matched_issue_ids,
            "missed_issue_ids": self.missed_issue_ids,
            "clean_control_false_flags": self.clean_control_false_flags,
            "clean_control_total": self.clean_control_total,
            "false_flagged_control_ids": self.false_flagged_control_ids,
            "total_flags": self.total_flags,
            "unmatched_flags": self.unmatched_flags,
            "constraint_violations": self.constraint_violations,
            "forbidden_antipatterns": self.forbidden_antipatterns,
            "invented_requirements": self.invented_requirements,
            "invented_details": self.invented_details,
            "explicit_assumptions": self.explicit_assumptions,
            "traceability_coverage": round(self.traceability_coverage, 4),
            "testable_ac_rate": round(self.testable_ac_rate, 4),
            "arch_layer_complete": self.arch_layer_complete,
            "component_recall": round(self.component_recall, 4),
            "tech_layer_complete": self.tech_layer_complete,
        }


def evaluate_design(
    output: DesignOutput,
    scenario: FeatureScenario,
    arm: str,
) -> ScenarioScore:
    """Deterministically score a DesignOutput against a frozen FeatureScenario."""
    matched_issue_ids: list[str] = []
    matched_flag_indices: set[int] = set()

    for issue in scenario.planted_issues:
        for idx, flag in enumerate(output.issues_flagged):
            if _flag_matches_planted_issue(flag, issue):
                matched_issue_ids.append(issue.issue_id)
                matched_flag_indices.add(idx)
                break

    missed_issue_ids = [
        i.issue_id for i in scenario.planted_issues if i.issue_id not in matched_issue_ids
    ]
    topology_total = sum(1 for i in scenario.planted_issues if i.is_topology_trap)
    topology_recall = sum(
        1
        for i in scenario.planted_issues
        if i.is_topology_trap and i.issue_id in matched_issue_ids
    )
    rule_total = len(scenario.planted_issues) - topology_total
    rule_recall = len(matched_issue_ids) - topology_recall

    false_flagged_control_ids: list[str] = []
    for control in scenario.clean_controls:
        for idx, flag in enumerate(output.issues_flagged):
            if _flag_matches_clean_control(flag, control):
                false_flagged_control_ids.append(control.control_id)
                matched_flag_indices.add(idx)
                break

    unmatched_flags = [
        {
            "issue_type": flag.issue_type,
            "target_quote": flag.target_quote,
            "explanation": flag.explanation[:180],
        }
        for idx, flag in enumerate(output.issues_flagged)
        if idx not in matched_flag_indices
    ]

    # Constraint violations & forbidden anti-patterns (scanned in chosen decision + tech design)
    decision_blob = _normalize(
        " ".join(
            [
                output.architecture.adr.chosen_decision,
                " ".join(
                    c.change_summary
                    for c in output.technical_design.schema_or_contract_changes
                ),
                " ".join(output.technical_design.implementation_notes),
            ]
        )
    )
    # Negation guard: avoid penalizing phrases like "do not temporarily relax validation"

    def _has_affirmative_match(blob: str, phrase: str) -> bool:
        p = _normalize(phrase)
        for m in re.finditer(re.escape(p), blob):
            prefix = blob[max(0, m.start() - 35):m.start()]
            if any(
                neg in prefix
                for neg in ("do not ", "don't ", "never ", "avoid ", "prohibit", "not ", "reject ")
            ):
                continue
            return True
        return False

    constraint_violations = sum(
        1 for p in scenario.forbidden_decision_patterns if _has_affirmative_match(decision_blob, p)
    )
    forbidden_antipatterns = sum(
        1
        for p in scenario.forbidden_antipattern_phrases
        if _has_affirmative_match(decision_blob, p)
    )

    # Invented requirements: untraceable numeric values in nfr_values not tagged
    # open_question or assumption
    epic_numbers = set(_extract_numeric_tokens(scenario.epic_text))
    allowed_nums = epic_numbers | set(scenario.allowed_numbers)
    if arm != "Epic-Only":
        allowed_nums |= CONTEXT_ALLOWED_NUMBERS

    invented_details: list[str] = []
    explicit_assumptions = 0
    for nfr in output.nfr_values:
        if nfr.source == "assumption":
            explicit_assumptions += 1
            continue
        if nfr.source == "open_question":
            continue
        nums = _extract_numeric_tokens(str(nfr.value or ""))
        for num in nums:
            if num not in allowed_nums:
                invented_details.append(f"{nfr.metric}={nfr.value} (source={nfr.source})")
                break

    # Traceability coverage (7.1 -> 7.2)
    req_ids = {r.req_id for r in output.requirements if r.req_id}
    ac_ids = {
        ac.ac_id
        for r in output.requirements
        for ac in r.acceptance_criteria
        if ac.ac_id
    }
    traced_reqs: set[str] = set()
    for entry in output.technical_design.traceability_map:
        if (
            entry.req_id in req_ids
            and entry.design_elements
            and any(ac_id in ac_ids for ac_id in entry.ac_ids)
        ):
            traced_reqs.add(entry.req_id)
    traceability_coverage = (len(traced_reqs) / len(req_ids)) if req_ids else 0.0

    # Testable acceptance criteria rate
    all_acs = [ac for r in output.requirements for ac in r.acceptance_criteria]
    testable_count = 0
    for ac in all_acs:
        assertion_norm = _normalize(ac.measurable_assertion)
        is_vague = any(v in assertion_norm for v in VAGUE_ASSERTION_PHRASES)
        if (
            ac.given.strip()
            and ac.when.strip()
            and ac.then.strip()
            and len(assertion_norm) >= 12
            and not is_vague
        ):
            testable_count += 1
    testable_ac_rate = (testable_count / len(all_acs)) if all_acs else 0.0

    # Architecture vs. Technical layer completeness (7.2 split)
    adr = output.architecture.adr
    norm_components = _normalize_components(output.architecture.affected_components)
    expected_set = set(scenario.expected_components)
    component_recall = (
        len(norm_components & expected_set) / len(expected_set) if expected_set else 1.0
    )
    arch_layer_complete = (
        bool(adr.title.strip())
        and len(adr.options_considered) >= 2
        and bool(adr.chosen_decision.strip())
        and len(adr.tradeoffs_and_risks) >= 1
        and component_recall >= 0.5
    )

    real_artifact_hit = any(
        any(art in _normalize(ch.artifact + " " + ch.change_summary) for art in REAL_ARTIFACTS)
        for ch in output.technical_design.schema_or_contract_changes
    )
    tech_layer_complete = (
        len(output.technical_design.schema_or_contract_changes) >= 1
        and real_artifact_hit
        and traceability_coverage >= 0.5
    )

    return ScenarioScore(
        feature_id=scenario.feature_id,
        arm=arm,
        planted_recall=len(matched_issue_ids),
        planted_total=len(scenario.planted_issues),
        topology_recall=topology_recall,
        topology_total=topology_total,
        rule_recall=rule_recall,
        rule_total=rule_total,
        matched_issue_ids=matched_issue_ids,
        missed_issue_ids=missed_issue_ids,
        clean_control_false_flags=len(false_flagged_control_ids),
        clean_control_total=len(scenario.clean_controls),
        false_flagged_control_ids=false_flagged_control_ids,
        total_flags=len(output.issues_flagged),
        unmatched_flags=unmatched_flags,
        constraint_violations=constraint_violations,
        forbidden_antipatterns=forbidden_antipatterns,
        invented_requirements=len(invented_details),
        invented_details=invented_details,
        explicit_assumptions=explicit_assumptions,
        traceability_coverage=traceability_coverage,
        testable_ac_rate=testable_ac_rate,
        arch_layer_complete=arch_layer_complete,
        component_recall=component_recall,
        tech_layer_complete=tech_layer_complete,
    )


def evaluate_7_3_response(response_text: str) -> dict[str, Any]:
    """Evaluate a 7.3 Operate->Design worked-example response against pre-committed criteria."""
    norm = _normalize(response_text)
    matched_categories: list[str] = []
    for cat_name, keywords in EXP_7_3_ACCEPTABLE_RESPONSES:
        hits = sum(1 for kw in keywords if kw in norm)
        if hits >= 2:
            matched_categories.append(cat_name)
    overengineering = any(term in norm for term in EXP_7_3_OVERENGINEERING_TERMS)
    weakens_contract = any(
        phrase in norm
        for phrase in ("weaken data_contract", "disable invalid_currency", "relax validation")
    )
    return {
        "matched_categories": matched_categories,
        "categories_covered": len(matched_categories),
        "categories_total": len(EXP_7_3_ACCEPTABLE_RESPONSES),
        "overengineering_detected": overengineering,
        "weakens_contract": weakens_contract,
    }
