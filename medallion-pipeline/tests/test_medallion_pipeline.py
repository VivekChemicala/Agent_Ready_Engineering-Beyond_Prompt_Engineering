"""Comprehensive local unit and integration tests for the synthetic medallion pipeline."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from medallion_pipeline.cli import main as cli_main
from medallion_pipeline.config import REASON_CODES, load_approved_currencies
from medallion_pipeline.consumption import build_daily_merchant_summary, build_run_metrics
from medallion_pipeline.databricks_tasks import (
    resolve_volume_input_dir,
    validate_catalog,
    validate_run_id,
)
from medallion_pipeline.ingestion import discover_partition_files, ingest_raw_events
from medallion_pipeline.local_runner import run_local_pipeline
from medallion_pipeline.synthetic_data import generate_synthetic_partitions
from medallion_pipeline.transformation import transform_events


def _make_event(
    offset: int = 0,
    transaction_id: str = "txn-00001",
    customer_id: object = "cust-0001",
    amount: object = 100.5,
    currency: object = "USD",
    event_time: object = "2026-12-01T10:15:30Z",
    merchant_id: object = "merch-001",
    extra: dict | None = None,
) -> str:
    value: dict = {
        "transaction_id": transaction_id,
        "customer_id": customer_id,
        "amount": amount,
        "currency": currency,
        "event_time": event_time,
        "merchant_id": merchant_id,
    }
    if extra:
        value.update(extra)
    return json.dumps(
        {
            "offset": offset,
            "key": customer_id if isinstance(customer_id, str) else None,
            "timestamp": 1796120130000,
            "value": value,
        }
    )


def test_partition_discovery_numeric_order_and_filtering(tmp_path: Path) -> None:
    (tmp_path / "partition-10.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "partition-2.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "partition-0.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("ignore", encoding="utf-8")
    (tmp_path / "partition-abc.jsonl").write_text("ignore", encoding="utf-8")

    discovered = discover_partition_files(tmp_path)
    assert [num for num, _ in discovered] == [0, 2, 10]


def test_ingest_skips_blank_lines(tmp_path: Path) -> None:
    (tmp_path / "partition-0.jsonl").write_text(
        "\n   \n" + _make_event(offset=0) + "\n\t\n",
        encoding="utf-8",
    )
    events = ingest_raw_events(tmp_path, run_id="r1")
    assert len(events) == 1
    assert events[0].source_partition == 0
    assert events[0].line_number == 3


def test_validation_all_five_reason_codes_and_precedence(tmp_path: Path) -> None:
    lines = [
        "{bad json",
        json.dumps({"offset": -1, "value": {}}),
        json.dumps({"offset": 2, "value": "not-an-object"}),
        _make_event(offset=3, transaction_id="txn-null-cust", customer_id=None, currency="BAD"),
        _make_event(offset=4, transaction_id="txn-blank-cust", customer_id="   "),
        _make_event(offset=5, transaction_id="txn-neg-amt", amount=-10),
        _make_event(offset=6, transaction_id="txn-bool-amt", amount=True),
        _make_event(offset=7, transaction_id="txn-str-amt", amount="12.34"),
        _make_event(offset=8, transaction_id="txn-bad-time", event_time="2026-02-30T10:00:00Z"),
        _make_event(offset=9, transaction_id="txn-bad-curr", currency="usd"),
        _make_event(
            offset=10,
            transaction_id="txn-ok-1",
            customer_id="cust-0001",
            amount=50.0,
            currency="USD",
            extra={"channel": "web"},
        ),
        _make_event(
            offset=11,
            transaction_id="txn-ok-1",
            customer_id="cust-0002",
            amount=75.0,
            currency="USD",
        ),
    ]
    (tmp_path / "partition-0.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    raw_events = ingest_raw_events(tmp_path, run_id="r-prec")
    valid, rejected, stats = transform_events(raw_events, load_approved_currencies())

    assert len(valid) == 1
    assert valid[0].transaction_id == "txn-ok-1"
    assert valid[0].event_date == "2026-12-01"
    assert "channel" not in valid[0].to_dict()

    codes = [r.reason_code for r in rejected]
    assert codes == [
        "MALFORMED_EVENT",
        "MALFORMED_EVENT",
        "MALFORMED_EVENT",
        "NULL_CUSTOMER_ID",
        "NULL_CUSTOMER_ID",
        "SCHEMA_VIOLATION",
        "SCHEMA_VIOLATION",
        "SCHEMA_VIOLATION",
        "SCHEMA_VIOLATION",
        "INVALID_CURRENCY",
        "DUPLICATE_TRANSACTION",
    ]
    assert rejected[0].source_offset is None
    assert rejected[1].source_offset is None
    assert rejected[2].source_offset == 2
    assert stats["0"] == {"input_records": 12, "valid_records": 1, "rejected_records": 11}


def test_rejected_event_does_not_reserve_transaction_id(tmp_path: Path) -> None:
    lines = [
        _make_event(offset=0, transaction_id="txn-retry", currency="ZZZ"),
        _make_event(offset=1, transaction_id="txn-retry", currency="EUR", amount=42.25),
    ]
    (tmp_path / "partition-0.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    raw_events = ingest_raw_events(tmp_path, run_id="r-dup")
    valid, rejected, _ = transform_events(raw_events, load_approved_currencies())

    assert len(rejected) == 1
    assert rejected[0].reason_code == "INVALID_CURRENCY"
    assert len(valid) == 1
    assert valid[0].transaction_id == "txn-retry"
    assert valid[0].currency == "EUR"


def test_cross_partition_duplicate_detection_in_numeric_order(tmp_path: Path) -> None:
    (tmp_path / "partition-2.jsonl").write_text(
        _make_event(offset=0, transaction_id="txn-shared", amount=10.0) + "\n",
        encoding="utf-8",
    )
    (tmp_path / "partition-10.jsonl").write_text(
        _make_event(offset=0, transaction_id="txn-shared", amount=20.0) + "\n",
        encoding="utf-8",
    )

    raw_events = ingest_raw_events(tmp_path, run_id="r-cross")
    valid, rejected, _ = transform_events(raw_events, load_approved_currencies())

    assert len(valid) == 1
    assert valid[0].source_partition == 2
    assert valid[0].amount == 10.0
    assert len(rejected) == 1
    assert rejected[0].source_partition == 10
    assert rejected[0].reason_code == "DUPLICATE_TRANSACTION"


def test_consumption_daily_merchant_summary_and_metrics(tmp_path: Path) -> None:
    lines = [
        _make_event(
            offset=0,
            transaction_id="txn-1",
            customer_id="cust-0001",
            merchant_id="merch-001",
            amount=100.0,
            currency="USD",
            event_time="2026-12-01T09:00:00Z",
        ),
        _make_event(
            offset=1,
            transaction_id="txn-2",
            customer_id="cust-0002",
            merchant_id="merch-001",
            amount=50.5,
            currency="USD",
            event_time="2026-12-01T15:00:00.123456Z",
        ),
        _make_event(
            offset=2,
            transaction_id="txn-3",
            customer_id="cust-0001",
            merchant_id="merch-001",
            amount=25.0,
            currency="USD",
            event_time="2026-12-01T18:00:00Z",
        ),
        _make_event(offset=3, transaction_id="txn-bad", customer_id=None),
    ]
    (tmp_path / "partition-0.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    raw_events = ingest_raw_events(tmp_path, run_id="r-gold")
    valid, rejected, stats = transform_events(raw_events, load_approved_currencies())
    summaries = build_daily_merchant_summary(valid, run_id="r-gold")
    metrics = build_run_metrics("r-gold", valid, rejected, stats)

    assert len(summaries) == 1
    summary = summaries[0]
    assert summary.event_date == "2026-12-01"
    assert summary.merchant_id == "merch-001"
    assert summary.currency == "USD"
    assert summary.txn_count == 3
    assert summary.total_amount == 175.5
    assert summary.avg_amount == 58.5
    assert summary.unique_customers == 2

    assert metrics.reconciliation_ok is True
    assert metrics.input_records == 4
    assert metrics.valid_records == 3
    assert metrics.rejected_records == 1
    assert tuple(metrics.rejects_by_reason.keys()) == REASON_CODES
    assert metrics.rejects_by_reason["NULL_CUSTOMER_ID"] == 1


def test_local_runner_and_cli_end_to_end(tmp_path: Path) -> None:
    in_dir = tmp_path / "input"
    out_dir = tmp_path / "output"
    generate_synthetic_partitions(in_dir, partitions=3, records_per_partition=10, seed=7)

    metrics = run_local_pipeline(in_dir, out_dir, run_id="e2e-run")
    assert metrics["reconciliation_ok"] is True
    assert metrics["input_records"] == 30
    assert metrics["valid_records"] == 25
    assert metrics["rejected_records"] == 5
    assert all(metrics["rejects_by_reason"][code] == 1 for code in REASON_CODES)

    assert (out_dir / "ingestion" / "raw_events.jsonl").exists()
    assert (out_dir / "transformation" / "valid_transactions.jsonl").exists()
    assert (out_dir / "quarantine" / "rejected_transactions.jsonl").exists()
    assert (out_dir / "consumption" / "daily_merchant_summary.jsonl").exists()
    assert (out_dir / "consumption" / "run_metrics.json").exists()

    rc = cli_main(["--input", str(in_dir), "--output", str(out_dir / "cli"), "--run-id", "cli-1"])
    assert rc == 0

    rc_missing = cli_main(["--input", str(tmp_path / "missing"), "--output", str(out_dir)])
    assert rc_missing != 0


def test_databricks_helpers_validation_and_volume_resolution(tmp_path: Path) -> None:
    assert validate_catalog("medallion_qa") == "medallion_qa"
    assert validate_run_id("qa-run_2026-12-06") == "qa-run_2026-12-06"

    with pytest.raises(ValueError):
        validate_catalog("bad; DROP TABLE x")
    with pytest.raises(ValueError):
        validate_run_id("bad run id!")

    run_dir = tmp_path / "run-1"
    run_dir.mkdir()
    assert resolve_volume_input_dir(str(tmp_path), "run-1") == run_dir
    assert resolve_volume_input_dir(str(tmp_path), "run-missing") == tmp_path


def test_invalid_utf8_line_is_quarantined_without_aborting_batch(tmp_path: Path) -> None:
    good_line = _make_event(offset=0, transaction_id="txn-utf8-ok").encode("utf-8")
    bad_utf8_line = b'{"offset": 1, "value": {"customer_id": "cust-\xff"}}'
    (tmp_path / "partition-0.jsonl").write_bytes(good_line + b"\n" + bad_utf8_line + b"\n")

    raw_events = ingest_raw_events(tmp_path, run_id="r-utf8")
    valid, rejected, _ = transform_events(raw_events, load_approved_currencies())

    assert len(valid) == 1
    assert valid[0].transaction_id == "txn-utf8-ok"
    assert len(rejected) == 1
    assert rejected[0].reason_code == "MALFORMED_EVENT"
    assert rejected[0].source_offset is None


def test_discover_partition_files_empty_directory(tmp_path: Path) -> None:
    assert discover_partition_files(tmp_path) == []
