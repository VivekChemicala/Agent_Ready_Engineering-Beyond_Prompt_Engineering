"""Local filesystem runner for the full medallion pipeline (dev & CI smoke tests)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from medallion_pipeline.config import load_approved_currencies
from medallion_pipeline.consumption import build_daily_merchant_summary, build_run_metrics
from medallion_pipeline.ingestion import ingest_raw_events
from medallion_pipeline.transformation import transform_events


def _write_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_local_pipeline(
    input_dir: str | Path,
    output_dir: str | Path,
    run_id: str = "local-run",
    currencies_path: str | Path | None = None,
) -> dict[str, Any]:
    """Execute ingestion -> transformation/quarantine -> consumption locally."""
    out_root = Path(output_dir)
    approved_currencies = load_approved_currencies(currencies_path)

    raw_events = ingest_raw_events(input_dir, run_id=run_id)
    valid_txns, quarantined_txns, partition_stats = transform_events(
        raw_events, approved_currencies=approved_currencies
    )
    summaries = build_daily_merchant_summary(valid_txns, run_id=run_id)
    metrics = build_run_metrics(
        run_id=run_id,
        valid_transactions=valid_txns,
        quarantined_transactions=quarantined_txns,
        partition_stats=partition_stats,
    )

    _write_jsonl(
        out_root / "ingestion" / "raw_events.jsonl",
        (event.to_dict() for event in raw_events),
    )
    _write_jsonl(
        out_root / "transformation" / "valid_transactions.jsonl",
        (txn.to_dict() for txn in valid_txns),
    )
    _write_jsonl(
        out_root / "quarantine" / "rejected_transactions.jsonl",
        (rej.to_dict() for rej in quarantined_txns),
    )
    _write_jsonl(
        out_root / "consumption" / "daily_merchant_summary.jsonl",
        (row.to_dict() for row in summaries),
    )

    metrics_dict = metrics.to_dict()
    metrics_path = out_root / "consumption" / "run_metrics.json"
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics_dict, indent=2) + "\n", encoding="utf-8")
    return metrics_dict
