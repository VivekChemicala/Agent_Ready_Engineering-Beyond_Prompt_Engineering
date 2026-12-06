"""Silver (transformation) and quarantine validation engine."""

from __future__ import annotations

import json
import math
import re
from datetime import datetime
from typing import Iterable

from medallion_pipeline.models import QuarantinedTransaction, RawEvent, ValidTransaction

EVENT_TIME_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?Z$")


def _is_non_negative_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_non_blank_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_valid_amount(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value) and value > 0


def _is_valid_utc_event_time(value: object) -> bool:
    if not isinstance(value, str):
        return False
    match = EVENT_TIME_RE.match(value)
    if not match:
        return False
    year, month, day, hour, minute, second, frac = match.groups()
    microsecond = int(frac.ljust(6, "0")) if frac else 0
    try:
        datetime(
            int(year),
            int(month),
            int(day),
            int(hour),
            int(minute),
            int(second),
            microsecond,
        )
    except ValueError:
        return False
    return True


def _validate_single_event(
    event: RawEvent,
    approved_currencies: frozenset[str],
    seen_transaction_ids: set[str],
) -> ValidTransaction | QuarantinedTransaction:
    """Validate one raw event according to the ordered contract rules."""
    if event.encoding_error:
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=None,
            reason_code="MALFORMED_EVENT",
            reason_detail="Invalid UTF-8 byte sequence",
            raw=event.raw_line,
        )

    try:
        parsed = json.loads(event.raw_line)
    except json.JSONDecodeError as exc:
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=None,
            reason_code="MALFORMED_EVENT",
            reason_detail=f"Invalid JSON: {exc.msg}",
            raw=event.raw_line,
        )

    if not isinstance(parsed, dict):
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=None,
            reason_code="MALFORMED_EVENT",
            reason_detail="Top-level JSON value must be an object",
            raw=event.raw_line,
        )

    raw_offset = parsed.get("offset")
    offset: int | None = raw_offset if _is_non_negative_int(raw_offset) else None
    raw_value = parsed.get("value")

    if offset is None:
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=None,
            reason_code="MALFORMED_EVENT",
            reason_detail="offset must be a non-negative integer",
            raw=event.raw_line,
        )

    if not isinstance(raw_value, dict):
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=offset,
            reason_code="MALFORMED_EVENT",
            reason_detail="value must be a JSON object",
            raw=event.raw_line,
        )

    # Rule 2: NULL_CUSTOMER_ID
    customer_id = raw_value.get("customer_id")
    if customer_id is None or (isinstance(customer_id, str) and not customer_id.strip()):
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=offset,
            reason_code="NULL_CUSTOMER_ID",
            reason_detail="customer_id is missing, null, or blank",
            raw=event.raw_line,
        )

    # Rule 3: SCHEMA_VIOLATION
    if not isinstance(customer_id, str):
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=offset,
            reason_code="SCHEMA_VIOLATION",
            reason_detail="customer_id must be a string",
            raw=event.raw_line,
        )

    transaction_id = raw_value.get("transaction_id")
    if not _is_non_blank_str(transaction_id):
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=offset,
            reason_code="SCHEMA_VIOLATION",
            reason_detail="transaction_id must be a non-blank string",
            raw=event.raw_line,
        )

    merchant_id = raw_value.get("merchant_id")
    if not _is_non_blank_str(merchant_id):
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=offset,
            reason_code="SCHEMA_VIOLATION",
            reason_detail="merchant_id must be a non-blank string",
            raw=event.raw_line,
        )

    amount = raw_value.get("amount")
    if not _is_valid_amount(amount):
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=offset,
            reason_code="SCHEMA_VIOLATION",
            reason_detail="amount must be a finite positive number",
            raw=event.raw_line,
        )

    currency = raw_value.get("currency")
    if not isinstance(currency, str):
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=offset,
            reason_code="SCHEMA_VIOLATION",
            reason_detail="currency must be a string",
            raw=event.raw_line,
        )

    event_time = raw_value.get("event_time")
    if not _is_valid_utc_event_time(event_time):
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=offset,
            reason_code="SCHEMA_VIOLATION",
            reason_detail="event_time must be a valid UTC ISO-8601 timestamp with Z suffix",
            raw=event.raw_line,
        )

    # Rule 4: INVALID_CURRENCY (exact, case-sensitive)
    if currency not in approved_currencies:
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=offset,
            reason_code="INVALID_CURRENCY",
            reason_detail=f"Unsupported currency: {currency}",
            raw=event.raw_line,
        )

    # Rule 5: DUPLICATE_TRANSACTION (first accepted event wins)
    if transaction_id in seen_transaction_ids:
        return QuarantinedTransaction(
            run_id=event.run_id,
            source_partition=event.source_partition,
            source_offset=offset,
            reason_code="DUPLICATE_TRANSACTION",
            reason_detail=f"Duplicate transaction_id: {transaction_id}",
            raw=event.raw_line,
        )

    seen_transaction_ids.add(transaction_id)
    return ValidTransaction(
        run_id=event.run_id,
        transaction_id=transaction_id,
        customer_id=customer_id,
        amount=float(amount),
        currency=currency,
        event_time=event_time,
        event_date=event_time[:10],
        merchant_id=merchant_id,
        source_partition=event.source_partition,
        source_offset=offset,
    )


def transform_events(
    raw_events: Iterable[RawEvent],
    approved_currencies: frozenset[str],
    existing_transaction_ids: Iterable[str] = (),
) -> tuple[list[ValidTransaction], list[QuarantinedTransaction], dict[str, dict[str, int]]]:
    """Validate raw events into Silver valid transactions and Quarantine rejects."""
    valid: list[ValidTransaction] = []
    quarantined: list[QuarantinedTransaction] = []
    seen_ids: set[str] = set(existing_transaction_ids)
    partition_stats: dict[str, dict[str, int]] = {}

    for event in raw_events:
        p_key = str(event.source_partition)
        if p_key not in partition_stats:
            partition_stats[p_key] = {
                "input_records": 0,
                "valid_records": 0,
                "rejected_records": 0,
            }
        partition_stats[p_key]["input_records"] += 1

        outcome = _validate_single_event(event, approved_currencies, seen_ids)
        if isinstance(outcome, ValidTransaction):
            valid.append(outcome)
            partition_stats[p_key]["valid_records"] += 1
        else:
            quarantined.append(outcome)
            partition_stats[p_key]["rejected_records"] += 1

    return valid, quarantined, partition_stats
