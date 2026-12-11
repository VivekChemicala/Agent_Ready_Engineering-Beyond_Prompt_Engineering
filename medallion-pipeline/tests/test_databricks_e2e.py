"""Live Databricks E2E functional test (pure pytest, zero LLM/LangGraph).

Demonstrates the corporate-ready pattern:
  1. Stage synthetic multi-partition JSONL fixtures into a Unity Catalog Volume.
  2. Trigger the deployed Databricks Serverless Job and wait for completion.
  3. Query Unity Catalog Silver, Quarantine, and Gold Delta tables via Serverless SQL.
  4. Assert data-contract invariants deterministically with plain pytest assertions.

Run live:
    DATABRICKS_HOST=https://<workspace>.cloud.databricks.com \
    DATABRICKS_TOKEN=<token> \
    DATABRICKS_SQL_WAREHOUSE_ID=<warehouse-id> \
    DATABRICKS_CATALOG=<catalog> \
    PYTHONPATH=src:. pytest -s -v tests/test_databricks_e2e.py
"""

from __future__ import annotations

import json
import os
import uuid

import pytest

from qa_agent.databricks_client import DatabricksQAClient

REQUIRED_ENV = ("DATABRICKS_HOST", "DATABRICKS_TOKEN", "DATABRICKS_SQL_WAREHOUSE_ID")
HAS_DATABRICKS_ENV = all(os.environ.get(var) for var in REQUIRED_ENV)


def _event(
    offset: int,
    txn_id: str,
    customer_id: object = "cust-1001",
    amount: object = 50.0,
    currency: object = "USD",
    event_time: str = "2026-12-10T10:00:00Z",
    merchant_id: str = "merch-101",
) -> str:
    return json.dumps(
        {
            "offset": offset,
            "key": customer_id if isinstance(customer_id, str) else None,
            "timestamp": 1796896800000,
            "value": {
                "transaction_id": txn_id,
                "customer_id": customer_id,
                "amount": amount,
                "currency": currency,
                "event_time": event_time,
                "merchant_id": merchant_id,
            },
        }
    )


@pytest.mark.skipif(
    not HAS_DATABRICKS_ENV,
    reason="Live Databricks E2E test requires DATABRICKS_HOST, DATABRICKS_TOKEN, "
    "and DATABRICKS_SQL_WAREHOUSE_ID",
)
def test_databricks_medallion_e2e_contract() -> None:
    """End-to-end functional test against the deployed Databricks medallion pipeline."""
    client = DatabricksQAClient()
    run_id = f"pytest-e2e-{uuid.uuid4().hex[:8]}"

    # Synthetic multi-partition fixture exercising all 6 contract invariants in one job run:
    # - Numeric partition ordering: partition-2.jsonl must be processed BEFORE partition-10.jsonl
    # - Case-sensitive currency: lowercase "usd" must be quarantined as INVALID_CURRENCY
    # - Retry semantics: rejected txn-retry must NOT reserve transaction_id for the valid retry
    # - Precedence: null customer + bad currency -> NULL_CUSTOMER_ID (not INVALID_CURRENCY)
    # - Strict numeric type: boolean amount True -> SCHEMA_VIOLATION
    # - Gold aggregation: same customer (cust-1001) twice at merch-101 -> unique_customers == 1
    partitions = {
        "partition-2.jsonl": [
            # 1. Valid txn (wins cross-partition dedup over partition-10.jsonl)
            _event(0, "txn-e2e-dup", customer_id="cust-1001", amount=20.0, currency="USD"),
            # 2. Second valid txn for same customer & merchant (tests unique_customers dedup)
            _event(1, "txn-e2e-second", customer_id="cust-1001", amount=30.0, currency="USD"),
            # 3. Lowercase currency -> INVALID_CURRENCY
            _event(2, "txn-e2e-lc", customer_id="cust-1002", amount=15.0, currency="usd"),
            # 4. Failed first attempt -> INVALID_CURRENCY (must NOT reserve txn-e2e-retry)
            _event(3, "txn-e2e-retry", customer_id="cust-1003", amount=40.0, currency="BAD"),
            # 5. Valid retry of same transaction_id -> accepted in Silver
            _event(4, "txn-e2e-retry", customer_id="cust-1003", amount=40.0, currency="EUR"),
            # 6. Composite defect (null customer + bad currency) -> NULL_CUSTOMER_ID wins
            _event(5, "txn-e2e-prec", customer_id=None, amount=10.0, currency="BAD"),
            # 7. Boolean amount -> SCHEMA_VIOLATION
            _event(6, "txn-e2e-bool", customer_id="cust-1004", amount=True, currency="USD"),
        ],
        "partition-10.jsonl": [
            # 8. Duplicate of txn-e2e-dup in partition-10 -> DUPLICATE_TRANSACTION
            _event(0, "txn-e2e-dup", customer_id="cust-1001", amount=999.0, currency="USD"),
        ],
    }

    print(f"\n[Step 1] Uploading {len(partitions)} synthetic partitions for run_id={run_id}")
    for filename, lines in partitions.items():
        content = "\n".join(lines) + "\n"
        volume_target = client.upload_volume_file(run_id, filename, content)
        print(f"         Uploaded {len(lines)} records -> {volume_target}")

    print("[Step 2] Looking up deployed Databricks Job and triggering Serverless run...")
    job_id = client.find_job_id()
    job_info = client.trigger_and_wait_job(job_id, run_id)
    print(
        f"         Job {job_id} finished: result_state={job_info['result_state']}, "
        f"run_page_url={job_info.get('run_page_url')}"
    )
    assert job_info["result_state"] == "SUCCESS", f"Databricks job failed: {job_info}"

    print(
        "[Step 3] Querying Unity Catalog Silver, Quarantine, and Gold tables via Serverless SQL..."
    )
    observed = client.fetch_run_outputs(run_id)
    metrics = observed["metrics"]
    valid_by_id = {row["transaction_id"]: row for row in observed["valid_transactions"]}
    summary_by_key = {
        (row["event_date"], row["merchant_id"], row["currency"]): row
        for row in observed["daily_merchant_summary"]
    }
    print(f"         run_metrics = {json.dumps(metrics)}")
    print(f"         valid_transactions = {len(valid_by_id)} rows")
    print(f"         rejected_transactions = {len(observed['rejected_transactions'])} rows")
    print(f"         daily_merchant_summary = {json.dumps(observed['daily_merchant_summary'])}")

    print("[Step 4] Asserting Data Contract invariants...")
    # Reconciliation & counts
    assert metrics["input_records"] == 8
    assert metrics["valid_records"] == 3
    assert metrics["rejected_records"] == 5
    assert metrics["reconciliation_ok"] is True
    assert metrics["rejects_by_reason"] == {
        "MALFORMED_EVENT": 0,
        "SCHEMA_VIOLATION": 1,
        "NULL_CUSTOMER_ID": 1,
        "INVALID_CURRENCY": 2,
        "DUPLICATE_TRANSACTION": 1,
    }

    # Numeric partition ordering: partition-2 (amount=20.0) won over partition-10 (amount=999.0)
    assert valid_by_id["txn-e2e-dup"]["source_partition"] == 2
    assert valid_by_id["txn-e2e-dup"]["amount"] == pytest.approx(20.0)

    # Retry semantics: valid retry succeeded in Silver
    assert valid_by_id["txn-e2e-retry"]["currency"] == "EUR"
    assert valid_by_id["txn-e2e-retry"]["amount"] == pytest.approx(40.0)

    # Gold aggregation: cust-1001 had 2 USD txns (20.0 + 30.0) -> unique_customers == 1
    usd_summary = summary_by_key[("2026-12-10", "merch-101", "USD")]
    assert usd_summary["txn_count"] == 2
    assert usd_summary["total_amount"] == pytest.approx(50.0)
    assert usd_summary["avg_amount"] == pytest.approx(25.0)
    assert usd_summary["unique_customers"] == 1

    eur_summary = summary_by_key[("2026-12-10", "merch-101", "EUR")]
    assert eur_summary["txn_count"] == 1
    assert eur_summary["total_amount"] == pytest.approx(40.0)
    assert eur_summary["unique_customers"] == 1

    print("[DONE] All Bronze -> Silver -> Quarantine -> Gold E2E assertions PASSED!")
