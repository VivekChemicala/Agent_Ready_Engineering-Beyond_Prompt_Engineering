"""Seeded data-pipeline defects for Experiment 5 (A/B QA benchmark).

Each seeded bug is an isolated, realistic mutation of the medallion pipeline
used solely to measure QA test-suite bug-detection rate. Production code in
`src/medallion_pipeline/` is never modified.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from medallion_pipeline.config import load_approved_currencies
from medallion_pipeline.consumption import build_daily_merchant_summary, build_run_metrics
from medallion_pipeline.ingestion import PARTITION_FILENAME_RE, ingest_raw_events
from medallion_pipeline.local_runner import run_local_pipeline
from medallion_pipeline.models import (
    DailyMerchantSummary,
    QuarantinedTransaction,
    RawEvent,
    ValidTransaction,
)
from medallion_pipeline.transformation import (
    _is_non_blank_str,
    _is_non_negative_int,
    _is_valid_amount,
    _is_valid_utc_event_time,
    transform_events,
)


@dataclass(frozen=True)
class SeededBugSpec:
    bug_id: str
    layer: str
    title: str
    description: str


SEEDED_BUGS: tuple[SeededBugSpec, ...] = (
    SeededBugSpec(
        bug_id="BUG-1",
        layer="ingestion",
        title="lexicographic_partition_order",
        description=(
            "Sorts partition-<N>.jsonl lexicographically (partition-10 before partition-2)."
        ),
    ),
    SeededBugSpec(
        bug_id="BUG-2",
        layer="transformation",
        title="case_insensitive_currency",
        description="Uppercases currency before checking approved list, accepting lowercase 'usd'.",
    ),
    SeededBugSpec(
        bug_id="BUG-3",
        layer="transformation",
        title="reject_reserves_txn_id",
        description="Records transaction_id in seen set before currency/schema checks fail.",
    ),
    SeededBugSpec(
        bug_id="BUG-4",
        layer="transformation",
        title="wrong_rule_precedence",
        description="Checks INVALID_CURRENCY before NULL_CUSTOMER_ID on compound-fault records.",
    ),
    SeededBugSpec(
        bug_id="BUG-5",
        layer="consumption",
        title="missing_unique_customer_dedup",
        description=(
            "Counts total transactions instead of distinct customer_ids in unique_customers."
        ),
    ),
    SeededBugSpec(
        bug_id="BUG-6",
        layer="transformation",
        title="boolean_amount_accepted",
        description="Omits bool exclusion on amount, allowing JSON `true` into Silver as 1.0.",
    ),
)

SEEDED_BUG_IDS = tuple(b.bug_id for b in SEEDED_BUGS)


def _ingest_lexicographic(input_dir: Path, run_id: str) -> list[RawEvent]:
    """BUG-1: sort partition files alphabetically instead of numerically."""
    files: list[tuple[int, Path]] = []
    for entry in sorted(input_dir.iterdir(), key=lambda p: p.name):
        if not entry.is_file():
            continue
        match = PARTITION_FILENAME_RE.match(entry.name)
        if match:
            files.append((int(match.group(1)), entry))

    events: list[RawEvent] = []
    for partition_num, file_path in files:
        with file_path.open("rb") as handle:
            for line_number, raw_bytes in enumerate(handle, start=1):
                stripped = raw_bytes.rstrip(b"\r\n")
                if not stripped.strip():
                    continue
                try:
                    raw_line = stripped.decode("utf-8")
                    enc_err = False
                except UnicodeDecodeError:
                    raw_line = stripped.decode("utf-8", errors="replace")
                    enc_err = True
                events.append(
                    RawEvent(
                        run_id=run_id,
                        source_partition=partition_num,
                        line_number=line_number,
                        raw_line=raw_line,
                        encoding_error=enc_err,
                    )
                )
    return events


def _transform_with_bug(
    raw_events: list[RawEvent],
    approved_currencies: frozenset[str],
    bug_id: str,
) -> tuple[list[ValidTransaction], list[QuarantinedTransaction], dict[str, dict[str, int]]]:
    valid: list[ValidTransaction] = []
    quarantined: list[QuarantinedTransaction] = []
    seen_ids: set[str] = set()
    partition_stats: dict[str, dict[str, int]] = {}

    for event in raw_events:
        p_key = str(event.source_partition)
        stats = partition_stats.setdefault(
            p_key, {"input_records": 0, "valid_records": 0, "rejected_records": 0}
        )
        stats["input_records"] += 1

        outcome = _validate_mutated(event, approved_currencies, seen_ids, bug_id)
        if isinstance(outcome, ValidTransaction):
            valid.append(outcome)
            stats["valid_records"] += 1
        else:
            quarantined.append(outcome)
            stats["rejected_records"] += 1

    return valid, quarantined, partition_stats


def _validate_mutated(
    event: RawEvent,
    approved_currencies: frozenset[str],
    seen_ids: set[str],
    bug_id: str,
) -> ValidTransaction | QuarantinedTransaction:
    if event.encoding_error:
        return QuarantinedTransaction(
            event.run_id, event.source_partition, None,
            "MALFORMED_EVENT", "Invalid UTF-8 byte sequence", event.raw_line,
        )
    try:
        parsed = json.loads(event.raw_line)
    except json.JSONDecodeError as exc:
        return QuarantinedTransaction(
            event.run_id, event.source_partition, None,
            "MALFORMED_EVENT", f"Invalid JSON: {exc.msg}", event.raw_line,
        )
    if not isinstance(parsed, dict):
        return QuarantinedTransaction(
            event.run_id, event.source_partition, None,
            "MALFORMED_EVENT", "Top-level JSON value must be an object", event.raw_line,
        )

    raw_offset = parsed.get("offset")
    offset = raw_offset if _is_non_negative_int(raw_offset) else None
    raw_value = parsed.get("value")
    if offset is None:
        return QuarantinedTransaction(
            event.run_id, event.source_partition, None,
            "MALFORMED_EVENT", "offset must be a non-negative integer", event.raw_line,
        )
    if not isinstance(raw_value, dict):
        return QuarantinedTransaction(
            event.run_id, event.source_partition, offset,
            "MALFORMED_EVENT", "value must be a JSON object", event.raw_line,
        )

    txn_id = raw_value.get("transaction_id")
    # BUG-3: reserve transaction_id before validation completes
    if bug_id == "BUG-3" and _is_non_blank_str(txn_id):
        if txn_id in seen_ids:
            return QuarantinedTransaction(
                event.run_id, event.source_partition, offset,
                "DUPLICATE_TRANSACTION", f"Duplicate transaction_id: {txn_id}", event.raw_line,
            )
        seen_ids.add(txn_id)

    customer_id = raw_value.get("customer_id")
    currency = raw_value.get("currency")

    # BUG-4: check INVALID_CURRENCY before NULL_CUSTOMER_ID
    if bug_id == "BUG-4":
        if isinstance(currency, str) and currency not in approved_currencies:
            return QuarantinedTransaction(
                event.run_id, event.source_partition, offset,
                "INVALID_CURRENCY", f"Unsupported currency: {currency}", event.raw_line,
            )

    if customer_id is None or (isinstance(customer_id, str) and not customer_id.strip()):
        return QuarantinedTransaction(
            event.run_id, event.source_partition, offset,
            "NULL_CUSTOMER_ID", "customer_id is missing, null, or blank", event.raw_line,
        )

    if not isinstance(customer_id, str):
        return QuarantinedTransaction(
            event.run_id, event.source_partition, offset,
            "SCHEMA_VIOLATION", "customer_id must be a string", event.raw_line,
        )
    if not _is_non_blank_str(txn_id):
        return QuarantinedTransaction(
            event.run_id, event.source_partition, offset,
            "SCHEMA_VIOLATION", "transaction_id must be a non-blank string", event.raw_line,
        )
    merchant_id = raw_value.get("merchant_id")
    if not _is_non_blank_str(merchant_id):
        return QuarantinedTransaction(
            event.run_id, event.source_partition, offset,
            "SCHEMA_VIOLATION", "merchant_id must be a non-blank string", event.raw_line,
        )

    amount = raw_value.get("amount")
    if bug_id == "BUG-6":
        valid_amt = isinstance(amount, (int, float)) and math.isfinite(amount) and amount > 0
    else:
        valid_amt = _is_valid_amount(amount)
    if not valid_amt:
        return QuarantinedTransaction(
            event.run_id, event.source_partition, offset,
            "SCHEMA_VIOLATION", "amount must be a finite positive number", event.raw_line,
        )

    if not isinstance(currency, str):
        return QuarantinedTransaction(
            event.run_id, event.source_partition, offset,
            "SCHEMA_VIOLATION", "currency must be a string", event.raw_line,
        )

    event_time = raw_value.get("event_time")
    if not _is_valid_utc_event_time(event_time):
        return QuarantinedTransaction(
            event.run_id, event.source_partition, offset,
            "SCHEMA_VIOLATION", "event_time invalid", event.raw_line,
        )

    # BUG-2: case-insensitive currency check
    currency_check = currency.upper() if bug_id == "BUG-2" else currency
    if currency_check not in approved_currencies:
        return QuarantinedTransaction(
            event.run_id, event.source_partition, offset,
            "INVALID_CURRENCY", f"Unsupported currency: {currency}", event.raw_line,
        )

    if bug_id != "BUG-3":
        if txn_id in seen_ids:
            return QuarantinedTransaction(
                event.run_id, event.source_partition, offset,
                "DUPLICATE_TRANSACTION", f"Duplicate transaction_id: {txn_id}", event.raw_line,
            )
        seen_ids.add(txn_id)

    return ValidTransaction(
        run_id=event.run_id,
        transaction_id=txn_id,
        customer_id=customer_id,
        amount=float(amount),
        currency=currency,
        event_time=event_time,
        event_date=event_time[:10],
        merchant_id=merchant_id,
        source_partition=event.source_partition,
        source_offset=offset,
    )


def _build_summary_with_bug5(
    valid_txns: list[ValidTransaction], run_id: str
) -> list[DailyMerchantSummary]:
    """BUG-5: count total txns instead of distinct customer_ids."""
    summaries = build_daily_merchant_summary(valid_txns, run_id=run_id)
    return [
        DailyMerchantSummary(
            run_id=s.run_id,
            event_date=s.event_date,
            merchant_id=s.merchant_id,
            currency=s.currency,
            txn_count=s.txn_count,
            total_amount=s.total_amount,
            avg_amount=s.avg_amount,
            unique_customers=s.txn_count,
        )
        for s in summaries
    ]


def run_local_with_optional_bug(
    input_dir: str | Path,
    output_dir: str | Path,
    run_id: str,
    bug_id: str | None = None,
) -> dict[str, Any]:
    """Run the medallion pipeline locally (clean if bug_id is None, or with a seeded bug)."""
    if bug_id is None:
        metrics = run_local_pipeline(input_dir, output_dir, run_id=run_id)
        out = Path(output_dir)
        return {
            "metrics": metrics,
            "valid_transactions": _read_jsonl(out / "transformation" / "valid_transactions.jsonl"),
            "rejected_transactions": _read_jsonl(
                out / "quarantine" / "rejected_transactions.jsonl"
            ),
            "daily_merchant_summary": _read_jsonl(
                out / "consumption" / "daily_merchant_summary.jsonl"
            ),
        }

    if bug_id not in SEEDED_BUG_IDS:
        raise ValueError(f"Unknown seeded bug_id: {bug_id!r}")

    approved = load_approved_currencies()
    in_path = Path(input_dir)
    if bug_id == "BUG-1":
        raw_events = _ingest_lexicographic(in_path, run_id=run_id)
    else:
        raw_events = ingest_raw_events(in_path, run_id=run_id)

    if bug_id in ("BUG-2", "BUG-3", "BUG-4", "BUG-6"):
        valid, rejected, stats = _transform_with_bug(raw_events, approved, bug_id)
    else:
        valid, rejected, stats = transform_events(raw_events, approved)

    if bug_id == "BUG-5":
        summaries = _build_summary_with_bug5(valid, run_id=run_id)
    else:
        summaries = build_daily_merchant_summary(valid, run_id=run_id)

    metrics_obj = build_run_metrics(run_id, valid, rejected, stats)
    return {
        "metrics": metrics_obj.to_dict(),
        "valid_transactions": [v.to_dict() for v in valid],
        "rejected_transactions": [r.to_dict() for r in rejected],
        "daily_merchant_summary": [s.to_dict() for s in summaries],
    }


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows
