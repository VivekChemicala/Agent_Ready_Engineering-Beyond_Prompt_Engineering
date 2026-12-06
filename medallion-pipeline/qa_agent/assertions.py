"""Deterministic assertion evaluator for QA test cases against pipeline outputs."""

from __future__ import annotations

from typing import Any

from qa_agent.schemas import AssertionFailure, TestCaseSpec


def evaluate_test_case(
    spec: TestCaseSpec,
    observed: dict[str, Any],
) -> list[AssertionFailure]:
    """Compare a test case's expected outcome against observed pipeline outputs."""
    failures: list[AssertionFailure] = []
    expected = spec.expected
    metrics = observed.get("metrics", {})

    for field in ("input_records", "valid_records", "rejected_records", "reconciliation_ok"):
        exp_val = getattr(expected, field)
        act_val = metrics.get(field)
        if act_val != exp_val:
            failures.append(
                AssertionFailure(check=f"metrics.{field}", expected=exp_val, actual=act_val)
            )

    actual_reasons = metrics.get("rejects_by_reason", {})
    for reason_code, exp_count in expected.rejects_by_reason.items():
        act_count = actual_reasons.get(reason_code, 0)
        if act_count != exp_count:
            failures.append(
                AssertionFailure(
                    check=f"metrics.rejects_by_reason.{reason_code}",
                    expected=exp_count,
                    actual=act_count,
                )
            )

    valid_by_id = {
        row.get("transaction_id"): row for row in observed.get("valid_transactions", [])
    }
    for v_assert in expected.valid_assertions:
        row = valid_by_id.get(v_assert.transaction_id)
        if row is None:
            failures.append(
                AssertionFailure(
                    check=f"valid_transactions[{v_assert.transaction_id}]",
                    expected="present",
                    actual="missing",
                )
            )
            continue
        if v_assert.expected_amount is not None:
            if abs(float(row.get("amount", 0.0)) - float(v_assert.expected_amount)) > 1e-6:
                failures.append(
                    AssertionFailure(
                        check=f"valid_transactions[{v_assert.transaction_id}].amount",
                        expected=v_assert.expected_amount,
                        actual=row.get("amount"),
                    )
                )
        if v_assert.expected_partition is not None:
            if int(row.get("source_partition", -1)) != int(v_assert.expected_partition):
                failures.append(
                    AssertionFailure(
                        check=f"valid_transactions[{v_assert.transaction_id}].source_partition",
                        expected=v_assert.expected_partition,
                        actual=row.get("source_partition"),
                    )
                )
        if v_assert.expected_currency is not None:
            if row.get("currency") != v_assert.expected_currency:
                failures.append(
                    AssertionFailure(
                        check=f"valid_transactions[{v_assert.transaction_id}].currency",
                        expected=v_assert.expected_currency,
                        actual=row.get("currency"),
                    )
                )

    summary_index = {
        (row.get("event_date"), row.get("merchant_id"), row.get("currency")): row
        for row in observed.get("daily_merchant_summary", [])
    }
    for s_assert in expected.merchant_summary_assertions:
        key = (s_assert.event_date, s_assert.merchant_id, s_assert.currency)
        row = summary_index.get(key)
        if row is None:
            failures.append(
                AssertionFailure(
                    check=f"daily_merchant_summary[{key}]",
                    expected="present",
                    actual="missing",
                )
            )
            continue
        if int(row.get("txn_count", -1)) != s_assert.txn_count:
            failures.append(
                AssertionFailure(
                    check=f"daily_merchant_summary[{key}].txn_count",
                    expected=s_assert.txn_count,
                    actual=row.get("txn_count"),
                )
            )
        if abs(float(row.get("total_amount", 0.0)) - s_assert.total_amount) > 1e-2:
            failures.append(
                AssertionFailure(
                    check=f"daily_merchant_summary[{key}].total_amount",
                    expected=s_assert.total_amount,
                    actual=row.get("total_amount"),
                )
            )
        if s_assert.avg_amount is not None:
            if abs(float(row.get("avg_amount", 0.0)) - s_assert.avg_amount) > 1e-2:
                failures.append(
                    AssertionFailure(
                        check=f"daily_merchant_summary[{key}].avg_amount",
                        expected=s_assert.avg_amount,
                        actual=row.get("avg_amount"),
                    )
                )
        if int(row.get("unique_customers", -1)) != s_assert.unique_customers:
            failures.append(
                AssertionFailure(
                    check=f"daily_merchant_summary[{key}].unique_customers",
                    expected=s_assert.unique_customers,
                    actual=row.get("unique_customers"),
                )
            )

    return failures
