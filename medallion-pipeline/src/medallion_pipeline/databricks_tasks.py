"""Databricks Serverless task entrypoints (Unity Catalog Volumes + Delta tables)."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from medallion_pipeline.config import load_approved_currencies
from medallion_pipeline.consumption import build_daily_merchant_summary, build_run_metrics
from medallion_pipeline.ingestion import discover_partition_files, ingest_raw_events
from medallion_pipeline.models import QuarantinedTransaction, RawEvent, ValidTransaction
from medallion_pipeline.transformation import transform_events

CATALOG_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
RUN_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
MEDALLION_SCHEMAS = ("ingestion", "transformation", "quarantine", "consumption")


def validate_catalog(catalog: str) -> str:
    if not CATALOG_RE.match(catalog):
        raise ValueError(f"Invalid Unity Catalog name: {catalog!r}")
    return catalog


def validate_run_id(run_id: str) -> str:
    if not RUN_ID_RE.match(run_id):
        raise ValueError(f"Invalid run_id (alphanumeric, _, - only): {run_id!r}")
    return run_id


def resolve_volume_input_dir(volume_path: str, run_id: str) -> Path:
    """Resolve `<volume_path>/<run_id>` if present, otherwise `<volume_path>`."""
    base = Path(volume_path)
    run_specific = base / run_id
    if run_specific.exists() and run_specific.is_dir():
        return run_specific
    return base


def _get_spark() -> Any:
    from pyspark.sql import SparkSession  # type: ignore[import-not-found]

    return SparkSession.builder.getOrCreate()


def _ensure_schemas(spark: Any, catalog: str) -> None:
    for schema in MEDALLION_SCHEMAS:
        spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}")


def _write_idempotent_delta(
    spark: Any,
    df: Any,
    full_table_name: str,
    run_id: str,
) -> None:
    writer = df.write.format("delta").mode("overwrite")
    if spark.catalog.tableExists(full_table_name):
        writer = writer.option("replaceWhere", f"run_id = '{run_id}'")
    writer.saveAsTable(full_table_name)


def run_ingestion(catalog: str, volume_path: str, run_id: str) -> int:
    """Task 1 (Bronze): read synthetic JSONL partitions from UC Volume into Delta."""
    from pyspark.sql.types import (  # type: ignore[import-not-found]
        BooleanType,
        IntegerType,
        LongType,
        StringType,
        StructField,
        StructType,
    )

    catalog = validate_catalog(catalog)
    run_id = validate_run_id(run_id)
    spark = _get_spark()
    _ensure_schemas(spark, catalog)

    input_dir = resolve_volume_input_dir(volume_path, run_id)
    if not discover_partition_files(input_dir):
        raise FileNotFoundError(
            f"No partition-<N>.jsonl files found in {input_dir} for run_id={run_id!r}"
        )
    raw_events = ingest_raw_events(input_dir, run_id=run_id)

    schema = StructType(
        [
            StructField("run_id", StringType(), False),
            StructField("source_partition", IntegerType(), False),
            StructField("line_number", LongType(), False),
            StructField("raw_line", StringType(), False),
            StructField("encoding_error", BooleanType(), False),
        ]
    )
    rows = [
        (e.run_id, e.source_partition, e.line_number, e.raw_line, e.encoding_error)
        for e in raw_events
    ]
    df = spark.createDataFrame(rows, schema=schema)
    _write_idempotent_delta(spark, df, f"{catalog}.ingestion.raw_events", run_id)
    return len(raw_events)


def run_transformation(
    catalog: str,
    run_id: str,
    currencies_path: str | None = None,
) -> tuple[int, int]:
    """Task 2 (Silver + Quarantine): validate Bronze events and route valid vs rejected."""
    from pyspark.sql.types import (  # type: ignore[import-not-found]
        DoubleType,
        IntegerType,
        LongType,
        StringType,
        StructField,
        StructType,
    )

    catalog = validate_catalog(catalog)
    run_id = validate_run_id(run_id)
    spark = _get_spark()
    approved_currencies = load_approved_currencies(currencies_path)

    raw_df = (
        spark.table(f"{catalog}.ingestion.raw_events")
        .where(f"run_id = '{run_id}'")
        .orderBy("source_partition", "line_number")
    )
    raw_events = [
        RawEvent(
            run_id=row["run_id"],
            source_partition=int(row["source_partition"]),
            line_number=int(row["line_number"]),
            raw_line=row["raw_line"],
            encoding_error=bool(row["encoding_error"]),
        )
        for row in raw_df.collect()
    ]

    valid_txns, quarantined_txns, _ = transform_events(
        raw_events, approved_currencies=approved_currencies
    )

    valid_schema = StructType(
        [
            StructField("run_id", StringType(), False),
            StructField("transaction_id", StringType(), False),
            StructField("customer_id", StringType(), False),
            StructField("amount", DoubleType(), False),
            StructField("currency", StringType(), False),
            StructField("event_time", StringType(), False),
            StructField("event_date", StringType(), False),
            StructField("merchant_id", StringType(), False),
            StructField("source_partition", IntegerType(), False),
            StructField("source_offset", LongType(), False),
        ]
    )
    valid_rows = [
        (
            t.run_id,
            t.transaction_id,
            t.customer_id,
            t.amount,
            t.currency,
            t.event_time,
            t.event_date,
            t.merchant_id,
            t.source_partition,
            t.source_offset,
        )
        for t in valid_txns
    ]
    valid_df = spark.createDataFrame(valid_rows, schema=valid_schema)
    _write_idempotent_delta(
        spark, valid_df, f"{catalog}.transformation.valid_transactions", run_id
    )

    quarantine_schema = StructType(
        [
            StructField("run_id", StringType(), False),
            StructField("source_partition", IntegerType(), False),
            StructField("source_offset", LongType(), True),
            StructField("reason_code", StringType(), False),
            StructField("reason_detail", StringType(), False),
            StructField("raw", StringType(), False),
        ]
    )
    quarantine_rows = [
        (
            q.run_id,
            q.source_partition,
            q.source_offset,
            q.reason_code,
            q.reason_detail,
            q.raw,
        )
        for q in quarantined_txns
    ]
    quarantine_df = spark.createDataFrame(quarantine_rows, schema=quarantine_schema)
    _write_idempotent_delta(
        spark, quarantine_df, f"{catalog}.quarantine.rejected_transactions", run_id
    )
    return len(valid_txns), len(quarantined_txns)


def run_consumption(catalog: str, run_id: str) -> dict[str, Any]:
    """Task 3 (Gold): build daily merchant summary and run reconciliation metrics."""
    from pyspark.sql.types import (  # type: ignore[import-not-found]
        BooleanType,
        DoubleType,
        IntegerType,
        StringType,
        StructField,
        StructType,
    )

    catalog = validate_catalog(catalog)
    run_id = validate_run_id(run_id)
    spark = _get_spark()

    valid_rows = (
        spark.table(f"{catalog}.transformation.valid_transactions")
        .where(f"run_id = '{run_id}'")
        .collect()
    )
    valid_txns = [
        ValidTransaction(
            run_id=r["run_id"],
            transaction_id=r["transaction_id"],
            customer_id=r["customer_id"],
            amount=float(r["amount"]),
            currency=r["currency"],
            event_time=r["event_time"],
            event_date=r["event_date"],
            merchant_id=r["merchant_id"],
            source_partition=int(r["source_partition"]),
            source_offset=int(r["source_offset"]),
        )
        for r in valid_rows
    ]

    rej_rows = (
        spark.table(f"{catalog}.quarantine.rejected_transactions")
        .where(f"run_id = '{run_id}'")
        .collect()
    )
    quarantined_txns = [
        QuarantinedTransaction(
            run_id=r["run_id"],
            source_partition=int(r["source_partition"]),
            source_offset=int(r["source_offset"]) if r["source_offset"] is not None else None,
            reason_code=r["reason_code"],
            reason_detail=r["reason_detail"],
            raw=r["raw"],
        )
        for r in rej_rows
    ]

    partition_stats: dict[str, dict[str, int]] = {}
    raw_rows = (
        spark.table(f"{catalog}.ingestion.raw_events")
        .where(f"run_id = '{run_id}'")
        .groupBy("source_partition")
        .count()
        .collect()
    )
    for r in raw_rows:
        p_key = str(int(r["source_partition"]))
        partition_stats[p_key] = {
            "input_records": int(r["count"]),
            "valid_records": 0,
            "rejected_records": 0,
        }
    for t in valid_txns:
        p_key = str(t.source_partition)
        partition_stats.setdefault(
            p_key, {"input_records": 0, "valid_records": 0, "rejected_records": 0}
        )["valid_records"] += 1
    for q in quarantined_txns:
        p_key = str(q.source_partition)
        partition_stats.setdefault(
            p_key, {"input_records": 0, "valid_records": 0, "rejected_records": 0}
        )["rejected_records"] += 1

    summaries = build_daily_merchant_summary(valid_txns, run_id=run_id)
    metrics = build_run_metrics(
        run_id=run_id,
        valid_transactions=valid_txns,
        quarantined_transactions=quarantined_txns,
        partition_stats=partition_stats,
    )

    summary_schema = StructType(
        [
            StructField("run_id", StringType(), False),
            StructField("event_date", StringType(), False),
            StructField("merchant_id", StringType(), False),
            StructField("currency", StringType(), False),
            StructField("txn_count", IntegerType(), False),
            StructField("total_amount", DoubleType(), False),
            StructField("avg_amount", DoubleType(), False),
            StructField("unique_customers", IntegerType(), False),
        ]
    )
    summary_rows = [
        (
            s.run_id,
            s.event_date,
            s.merchant_id,
            s.currency,
            s.txn_count,
            s.total_amount,
            s.avg_amount,
            s.unique_customers,
        )
        for s in summaries
    ]
    summary_df = spark.createDataFrame(summary_rows, schema=summary_schema)
    _write_idempotent_delta(
        spark, summary_df, f"{catalog}.consumption.daily_merchant_summary", run_id
    )

    metrics_schema = StructType(
        [
            StructField("run_id", StringType(), False),
            StructField("schema_version", StringType(), False),
            StructField("dataset_label", StringType(), False),
            StructField("input_records", IntegerType(), False),
            StructField("valid_records", IntegerType(), False),
            StructField("rejected_records", IntegerType(), False),
            StructField("reconciliation_ok", BooleanType(), False),
            StructField("rejects_by_reason_json", StringType(), False),
            StructField("partitions_json", StringType(), False),
        ]
    )
    metrics_rows = [
        (
            metrics.run_id,
            metrics.schema_version,
            metrics.dataset_label,
            metrics.input_records,
            metrics.valid_records,
            metrics.rejected_records,
            metrics.reconciliation_ok,
            json.dumps(metrics.rejects_by_reason, sort_keys=True),
            json.dumps(metrics.partitions, sort_keys=True),
        )
    ]
    metrics_df = spark.createDataFrame(metrics_rows, schema=metrics_schema)
    _write_idempotent_delta(
        spark, metrics_df, f"{catalog}.consumption.run_metrics", run_id
    )
    return metrics.to_dict()


def run_ingestion_cli(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Databricks Bronze ingestion task")
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--volume-path", required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    count = run_ingestion(
        catalog=args.catalog,
        volume_path=args.volume_path,
        run_id=args.run_id,
    )
    print(f"[ingestion] run_id={args.run_id} raw_events={count}")


def run_transformation_cli(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Databricks Silver transformation + quarantine task"
    )
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--currencies-path", default=None)
    args = parser.parse_args(argv)
    valid_count, rejected_count = run_transformation(
        catalog=args.catalog,
        run_id=args.run_id,
        currencies_path=args.currencies_path,
    )
    print(
        f"[transformation] run_id={args.run_id} "
        f"valid={valid_count} rejected={rejected_count}"
    )


def run_consumption_cli(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Databricks Gold consumption task")
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    metrics = run_consumption(catalog=args.catalog, run_id=args.run_id)
    print(json.dumps(metrics))
