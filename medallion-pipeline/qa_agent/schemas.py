"""Typed schemas for LangGraph QA Agent state, test cases, and triage reports."""

from __future__ import annotations

import re
from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field, field_validator

PARTITION_FILENAME_RE = re.compile(r"^partition-\d+\.jsonl$")


class MerchantSummaryAssertion(BaseModel):
    event_date: str
    merchant_id: str
    currency: str
    txn_count: int
    total_amount: float
    avg_amount: float | None = None
    unique_customers: int


class ValidTransactionAssertion(BaseModel):
    transaction_id: str
    expected_amount: float | None = None
    expected_partition: int | None = None
    expected_currency: str | None = None


class ExpectedOutcome(BaseModel):
    input_records: int
    valid_records: int
    rejected_records: int
    reconciliation_ok: bool = True
    rejects_by_reason: dict[str, int] = Field(default_factory=dict)
    valid_assertions: list[ValidTransactionAssertion] = Field(default_factory=list)
    merchant_summary_assertions: list[MerchantSummaryAssertion] = Field(default_factory=list)


class TestCaseSpec(BaseModel):
    id: str = Field(..., description="Short unique slug, e.g. tc_partition_order")
    name: str
    category: str = Field(
        ..., description="e.g. ordering, precedence, types, currency, retry, gold"
    )
    partitions: dict[str, list[str]] = Field(
        ...,
        description="Mapping of filename (`partition-<N>.jsonl`) to list of JSONL lines",
    )
    expected: ExpectedOutcome

    @field_validator("partitions")
    @classmethod
    def _validate_partition_filenames(
        cls, value: dict[str, list[str]]
    ) -> dict[str, list[str]]:
        if not value:
            raise ValueError("partitions must contain at least one partition-<N>.jsonl file")
        for filename in value:
            if not PARTITION_FILENAME_RE.fullmatch(filename):
                raise ValueError(
                    f"Invalid partition filename {filename!r}; expected 'partition-<N>.jsonl'"
                )
        return value


class TestSuitePlan(BaseModel):
    test_cases: list[TestCaseSpec] = Field(..., min_length=1, max_length=12)


class AssertionFailure(BaseModel):
    check: str
    expected: Any
    actual: Any


class CaseExecutionResult(BaseModel):
    test_case_id: str
    test_case_name: str
    category: str
    run_id: str
    job_status: str
    passed: bool
    failures: list[AssertionFailure] = Field(default_factory=list)
    observed_metrics: dict[str, Any] = Field(default_factory=dict)
    observed_valid_sample: list[dict[str, Any]] = Field(default_factory=list)
    observed_rejected_sample: list[dict[str, Any]] = Field(default_factory=list)
    observed_merchant_summary: list[dict[str, Any]] = Field(default_factory=list)
    error_message: str | None = None


class DefectFinding(BaseModel):
    test_case_id: str
    severity: Literal["high", "medium", "low"]
    classification: Literal[
        "code_bug", "data_contract_bug", "infra_bug", "test_expectation_bug"
    ]
    layer: Literal["ingestion", "transformation", "quarantine", "consumption", "infra"]
    summary: str
    evidence: str


class TriageOutput(BaseModel):
    defects: list[DefectFinding] = Field(default_factory=list)


class QAState(TypedDict, total=False):
    arm: Literal["basic", "agent_ready"]
    target_mode: Literal["local", "databricks"]
    model_name: str
    run_prefix: str
    seeded_bug: str | None
    code_context: str
    contract_context: str
    skill_context: str
    test_cases: list[dict[str, Any]]
    execution_results: list[dict[str, Any]]
    defects_found: list[dict[str, Any]]
    report: dict[str, Any]
    started_at: float
