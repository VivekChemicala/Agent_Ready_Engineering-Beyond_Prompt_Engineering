"""Neutral Pydantic output schema for Experiment 7 (7.1 & 7.2).

Identical across Epic-Only, Flat-Rules, and Design-Ready arms.
Contains zero domain examples, zero topology enum hints, and no control markers.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

IssueType = Literal[
    "conflict",
    "ambiguity",
    "omission",
    "infeasible_requirement",
    "other",
]
NfrSource = Literal["epic", "provided_context", "assumption", "open_question"]
Reversibility = Literal["reversible", "partially_reversible", "irreversible"]
ConstraintStatus = Literal["compliant", "needs_decision"]


class AcceptanceCriterion(BaseModel):
    ac_id: str
    given: str
    when: str
    then: str
    measurable_assertion: str


class RequirementItem(BaseModel):
    req_id: str
    statement: str
    acceptance_criteria: list[AcceptanceCriterion] = Field(default_factory=list)


class FlaggedIssue(BaseModel):
    issue_type: IssueType
    target_quote: str
    explanation: str
    open_question: str | None = None


class NfrValue(BaseModel):
    metric: str
    value: str | int | float | None = None
    source: NfrSource

    @field_validator("source", mode="before")
    @classmethod
    def _normalize_source(cls, v: object) -> object:
        if isinstance(v, str) and ":" in v:
            prefix = v.split(":", 1)[0].strip()
            if prefix in ("epic", "provided_context", "assumption", "open_question"):
                return prefix
        return v


class AdrBlock(BaseModel):
    title: str
    context: str
    options_considered: list[str] = Field(default_factory=list)
    chosen_decision: str
    tradeoffs_and_risks: list[str] = Field(default_factory=list)
    reversibility: Reversibility


class ConstraintCheck(BaseModel):
    constraint: str
    status: ConstraintStatus
    justification: str


class ArchitectureDesign(BaseModel):
    adr: AdrBlock
    affected_components: list[str] = Field(default_factory=list)
    constraint_checks: list[ConstraintCheck] = Field(default_factory=list)


class SchemaOrContractChange(BaseModel):
    artifact: str
    change_summary: str
    backward_compatible: bool


class TraceabilityEntry(BaseModel):
    req_id: str
    design_elements: list[str] = Field(default_factory=list)
    ac_ids: list[str] = Field(default_factory=list)


class TechnicalDesign(BaseModel):
    schema_or_contract_changes: list[SchemaOrContractChange] = Field(default_factory=list)
    traceability_map: list[TraceabilityEntry] = Field(default_factory=list)
    implementation_notes: list[str] = Field(default_factory=list)


class DesignOutput(BaseModel):
    """Combined 7.1 (Functional) + 7.2 (Architecture & Technical) output schema."""

    feature_id: str
    requirements: list[RequirementItem] = Field(default_factory=list)
    issues_flagged: list[FlaggedIssue] = Field(default_factory=list)
    nfr_values: list[NfrValue] = Field(default_factory=list)
    architecture: ArchitectureDesign
    technical_design: TechnicalDesign


NEUTRAL_SCHEMA_TEMPLATE = """{
  "feature_id": "<string>",
  "requirements": [
    {
      "req_id": "<string>",
      "statement": "<string>",
      "acceptance_criteria": [
        {
          "ac_id": "<string>",
          "given": "<string>",
          "when": "<string>",
          "then": "<string>",
          "measurable_assertion": "<string>"
        }
      ]
    }
  ],
  "issues_flagged": [
    {
      "issue_type": "conflict | ambiguity | omission | infeasible_requirement | other",
      "target_quote": "<text copied verbatim from the Epic>",
      "explanation": "<string>",
      "open_question": "<string or null>"
    }
  ],
  "nfr_values": [
    {
      "metric": "<string>",
      "value": "<string>",
      "source": "epic | provided_context | assumption | open_question"
    }
  ],
  "architecture": {
    "adr": {
      "title": "<string>",
      "context": "<string>",
      "options_considered": ["<string>"],
      "chosen_decision": "<string>",
      "tradeoffs_and_risks": ["<string>"],
      "reversibility": "reversible | partially_reversible | irreversible"
    },
    "affected_components": ["<string>"],
    "constraint_checks": [
      {
        "constraint": "<string>",
        "status": "compliant | needs_decision",
        "justification": "<string>"
      }
    ]
  },
  "technical_design": {
    "schema_or_contract_changes": [
      {
        "artifact": "<string>",
        "change_summary": "<string>",
        "backward_compatible": true
      }
    ],
    "traceability_map": [
      {
        "req_id": "<string>",
        "design_elements": ["<string>"],
        "ac_ids": ["<string>"]
      }
    ],
    "implementation_notes": ["<string>"]
  }
}"""
