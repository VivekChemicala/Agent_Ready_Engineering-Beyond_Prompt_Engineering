"""Lightweight Databricks REST client for Unity Catalog Volumes, Jobs, and Serverless SQL."""

from __future__ import annotations

import json
import os
import time
from typing import Any

import requests


class DatabricksQAClient:
    """Client used by the LangGraph Execution Agent to drive live Databricks QA runs."""

    def __init__(
        self,
        host: str | None = None,
        token: str | None = None,
        warehouse_id: str | None = None,
        catalog: str | None = None,
        volume_path: str | None = None,
        job_name_substring: str | None = None,
        bundle_target: str | None = None,
    ) -> None:
        self.host = (host or os.environ.get("DATABRICKS_HOST", "")).rstrip("/")
        self.token = token or os.environ.get("DATABRICKS_TOKEN", "")
        self.warehouse_id = warehouse_id or os.environ.get("DATABRICKS_SQL_WAREHOUSE_ID", "")
        self.catalog = catalog or os.environ.get("DATABRICKS_CATALOG", "workspace")
        self.volume_path = (
            volume_path
            or os.environ.get(
                "DATABRICKS_VOLUME_PATH",
                f"/Volumes/{self.catalog}/synthetic_medallion/raw",
            )
        ).rstrip("/")
        self.job_name_substring = job_name_substring or os.environ.get(
            "DATABRICKS_JOB_NAME", "medallion-transaction-pipeline"
        )
        self.bundle_target = bundle_target or os.environ.get("DATABRICKS_TARGET", "")

        if not self.host or not self.token:
            raise ValueError("DATABRICKS_HOST and DATABRICKS_TOKEN are required")

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def upload_volume_file(self, run_id: str, filename: str, content: str) -> str:
        """Upload a UTF-8 partition file into `<volume_path>/<run_id>/<filename>`."""
        target_path = f"{self.volume_path}/{run_id}/{filename}"
        url = f"{self.host}/api/2.0/fs/files{target_path}"
        resp = requests.put(
            url,
            headers={**self._headers, "Content-Type": "application/octet-stream"},
            params={"overwrite": "true"},
            data=content.encode("utf-8"),
            timeout=60,
        )
        resp.raise_for_status()
        return target_path

    def find_job_id(
        self,
        name_substring: str | None = None,
        bundle_target: str | None = None,
    ) -> int:
        """Locate the deployed medallion pipeline Databricks Job ID by name across all pages."""
        needle = name_substring or self.job_name_substring
        target = bundle_target if bundle_target is not None else self.bundle_target
        target_tag = f"[{target}]" if target else ""

        matches: list[tuple[int, str]] = []
        page_token: str | None = None
        while True:
            params: dict[str, Any] = {"limit": 50}
            if page_token:
                params["page_token"] = page_token
            resp = requests.get(
                f"{self.host}/api/2.1/jobs/list",
                headers=self._headers,
                params=params,
                timeout=30,
            )
            resp.raise_for_status()
            payload = resp.json()
            for job in payload.get("jobs", []):
                name = job.get("settings", {}).get("name", "")
                if needle in name and (not target_tag or target_tag in name):
                    matches.append((int(job["job_id"]), name))
            page_token = payload.get("next_page_token")
            if not page_token or not payload.get("has_more", False):
                break

        if not matches:
            raise LookupError(
                f"Could not find Databricks job matching {needle!r}"
                + (f" for target {target!r}" if target else "")
            )
        if len(matches) > 1:
            names = ", ".join(f"{name!r} (id={jid})" for jid, name in matches)
            raise LookupError(
                f"Ambiguous Databricks job lookup for {needle!r}; set DATABRICKS_TARGET "
                f"or DATABRICKS_JOB_NAME. Matches: {names}"
            )
        return matches[0][0]

    def trigger_and_wait_job(
        self,
        job_id: int,
        run_id: str,
        poll_interval_s: float = 10.0,
        timeout_s: float = 420.0,
    ) -> dict[str, Any]:
        """Trigger a Databricks job run with `run_id` and poll until TERMINATED."""
        payload = {
            "job_id": job_id,
            "job_parameters": {
                "catalog": self.catalog,
                "volume_path": self.volume_path,
                "run_id": run_id,
            },
        }
        resp = requests.post(
            f"{self.host}/api/2.1/jobs/run-now",
            headers=self._headers,
            json=payload,
            timeout=30,
        )
        resp.raise_for_status()
        db_run_id = int(resp.json()["run_id"])

        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            status_resp = requests.get(
                f"{self.host}/api/2.1/jobs/runs/get",
                headers=self._headers,
                params={"run_id": db_run_id},
                timeout=30,
            )
            status_resp.raise_for_status()
            data = status_resp.json()
            state = data.get("state", {})
            life_cycle = state.get("life_cycle_state", "")
            if life_cycle in ("TERMINATED", "SKIPPED", "INTERNAL_ERROR"):
                return {
                    "databricks_run_id": db_run_id,
                    "run_page_url": data.get("run_page_url"),
                    "life_cycle_state": life_cycle,
                    "result_state": state.get("result_state", "UNKNOWN"),
                    "state_message": state.get("state_message", ""),
                }
            time.sleep(poll_interval_s)

        raise TimeoutError(f"Databricks job run {db_run_id} did not finish within {timeout_s}s")

    def execute_sql(self, statement: str, timeout_s: float = 90.0) -> list[dict[str, Any]]:
        """Execute a SQL statement on the Serverless SQL Warehouse and return row dicts."""
        if not self.warehouse_id:
            raise ValueError("DATABRICKS_SQL_WAREHOUSE_ID is required for SQL queries")

        resp = requests.post(
            f"{self.host}/api/2.0/sql/statements",
            headers=self._headers,
            json={
                "warehouse_id": self.warehouse_id,
                "statement": statement,
                "wait_timeout": "30s",
            },
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        statement_id = data["statement_id"]

        deadline = time.monotonic() + timeout_s
        while data.get("status", {}).get("state") in ("PENDING", "RUNNING"):
            if time.monotonic() >= deadline:
                raise TimeoutError(f"SQL statement {statement_id} timed out")
            time.sleep(2.0)
            poll = requests.get(
                f"{self.host}/api/2.0/sql/statements/{statement_id}",
                headers=self._headers,
                timeout=30,
            )
            poll.raise_for_status()
            data = poll.json()

        state = data.get("status", {}).get("state")
        if state != "SUCCEEDED":
            err = data.get("status", {}).get("error", {})
            raise RuntimeError(f"SQL statement failed ({state}): {err}")

        columns = [
            col["name"] for col in data.get("manifest", {}).get("schema", {}).get("columns", [])
        ]
        rows = data.get("result", {}).get("data_array", []) or []
        return [dict(zip(columns, row)) for row in rows]

    def fetch_run_outputs(self, run_id: str) -> dict[str, Any]:
        """Query Unity Catalog Silver, Quarantine, and Gold tables for a given `run_id`."""
        metrics_rows = self.execute_sql(
            f"SELECT run_id, input_records, valid_records, rejected_records, "
            f"reconciliation_ok, rejects_by_reason_json, partitions_json "
            f"FROM {self.catalog}.consumption.run_metrics "
            f"WHERE run_id = '{run_id}'"
        )
        metrics: dict[str, Any] = {}
        if metrics_rows:
            row = metrics_rows[0]
            metrics = {
                "run_id": row["run_id"],
                "input_records": int(row["input_records"]),
                "valid_records": int(row["valid_records"]),
                "rejected_records": int(row["rejected_records"]),
                "reconciliation_ok": str(row["reconciliation_ok"]).lower() == "true",
                "rejects_by_reason": json.loads(row["rejects_by_reason_json"]),
                "partitions": json.loads(row["partitions_json"]),
            }

        valid_rows = self.execute_sql(
            f"SELECT transaction_id, customer_id, amount, currency, event_date, "
            f"merchant_id, source_partition, source_offset "
            f"FROM {self.catalog}.transformation.valid_transactions "
            f"WHERE run_id = '{run_id}' ORDER BY source_partition, source_offset"
        )
        valid_normalized = [
            {
                "transaction_id": r["transaction_id"],
                "customer_id": r["customer_id"],
                "amount": float(r["amount"]),
                "currency": r["currency"],
                "event_date": r["event_date"],
                "merchant_id": r["merchant_id"],
                "source_partition": int(r["source_partition"]),
                "source_offset": int(r["source_offset"]),
            }
            for r in valid_rows
        ]

        rejected_rows = self.execute_sql(
            f"SELECT source_partition, source_offset, reason_code, reason_detail "
            f"FROM {self.catalog}.quarantine.rejected_transactions "
            f"WHERE run_id = '{run_id}' ORDER BY source_partition, source_offset"
        )

        summary_rows = self.execute_sql(
            f"SELECT event_date, merchant_id, currency, txn_count, total_amount, "
            f"avg_amount, unique_customers "
            f"FROM {self.catalog}.consumption.daily_merchant_summary "
            f"WHERE run_id = '{run_id}' ORDER BY event_date, merchant_id, currency"
        )
        summary_normalized = [
            {
                "event_date": r["event_date"],
                "merchant_id": r["merchant_id"],
                "currency": r["currency"],
                "txn_count": int(r["txn_count"]),
                "total_amount": float(r["total_amount"]),
                "avg_amount": float(r["avg_amount"]),
                "unique_customers": int(r["unique_customers"]),
            }
            for r in summary_rows
        ]

        return {
            "metrics": metrics,
            "valid_transactions": valid_normalized,
            "rejected_transactions": rejected_rows,
            "daily_merchant_summary": summary_normalized,
        }
