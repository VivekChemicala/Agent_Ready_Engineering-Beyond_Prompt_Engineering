"""Typed records for the medallion layers (ingestion, transformation, quarantine, consumption)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class RawEvent:
    run_id: str
    source_partition: int
    line_number: int
    raw_line: str
    encoding_error: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ValidTransaction:
    run_id: str
    transaction_id: str
    customer_id: str
    amount: float
    currency: str
    event_time: str
    event_date: str
    merchant_id: str
    source_partition: int
    source_offset: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QuarantinedTransaction:
    run_id: str
    source_partition: int
    source_offset: int | None
    reason_code: str
    reason_detail: str
    raw: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DailyMerchantSummary:
    run_id: str
    event_date: str
    merchant_id: str
    currency: str
    txn_count: int
    total_amount: float
    avg_amount: float
    unique_customers: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RunMetrics:
    schema_version: str
    run_id: str
    dataset_label: str
    input_records: int
    valid_records: int
    rejected_records: int
    reconciliation_ok: bool
    rejects_by_reason: dict[str, int]
    partitions: dict[str, dict[str, int]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
