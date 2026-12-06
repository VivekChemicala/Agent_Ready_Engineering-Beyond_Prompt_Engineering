"""Gold (consumption) layer: daily merchant summaries and run reconciliation metrics."""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from medallion_pipeline.config import DATASET_LABEL, REASON_CODES, SCHEMA_VERSION
from medallion_pipeline.models import (
    DailyMerchantSummary,
    QuarantinedTransaction,
    RunMetrics,
    ValidTransaction,
)


def build_daily_merchant_summary(
    valid_transactions: Iterable[ValidTransaction],
    run_id: str,
) -> list[DailyMerchantSummary]:
    """Aggregate valid transactions by (event_date, merchant_id, currency)."""
    grouped: dict[tuple[str, str, str], list[ValidTransaction]] = defaultdict(list)
    for txn in valid_transactions:
        key = (txn.event_date, txn.merchant_id, txn.currency)
        grouped[key].append(txn)

    summaries: list[DailyMerchantSummary] = []
    for (event_date, merchant_id, currency) in sorted(grouped.keys()):
        txns = grouped[(event_date, merchant_id, currency)]
        txn_count = len(txns)
        total = round(sum(t.amount for t in txns), 2)
        avg = round(total / txn_count, 2)
        unique_customers = len({t.customer_id for t in txns})
        summaries.append(
            DailyMerchantSummary(
                run_id=run_id,
                event_date=event_date,
                merchant_id=merchant_id,
                currency=currency,
                txn_count=txn_count,
                total_amount=total,
                avg_amount=avg,
                unique_customers=unique_customers,
            )
        )
    return summaries


def build_run_metrics(
    run_id: str,
    valid_transactions: list[ValidTransaction],
    quarantined_transactions: list[QuarantinedTransaction],
    partition_stats: dict[str, dict[str, int]],
) -> RunMetrics:
    """Build deterministic reconciliation metrics for a pipeline run."""
    rejects_by_reason = {code: 0 for code in REASON_CODES}
    for rej in quarantined_transactions:
        if rej.reason_code in rejects_by_reason:
            rejects_by_reason[rej.reason_code] += 1
        else:
            rejects_by_reason[rej.reason_code] = 1

    input_records = sum(stats["input_records"] for stats in partition_stats.values())
    valid_records = len(valid_transactions)
    rejected_records = len(quarantined_transactions)
    reconciliation_ok = input_records == (valid_records + rejected_records)

    ordered_partitions = {
        key: partition_stats[key]
        for key in sorted(partition_stats.keys(), key=lambda k: int(k))
    }

    return RunMetrics(
        schema_version=SCHEMA_VERSION,
        run_id=run_id,
        dataset_label=DATASET_LABEL,
        input_records=input_records,
        valid_records=valid_records,
        rejected_records=rejected_records,
        reconciliation_ok=reconciliation_ok,
        rejects_by_reason=rejects_by_reason,
        partitions=ordered_partitions,
    )
