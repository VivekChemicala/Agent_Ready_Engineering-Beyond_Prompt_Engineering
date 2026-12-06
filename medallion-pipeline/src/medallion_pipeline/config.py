"""Configuration and constants for the medallion pipeline."""

from __future__ import annotations

import importlib.resources
import json
from pathlib import Path

SCHEMA_VERSION = "1.0"
DATASET_LABEL = "SYNTHETIC"

REASON_CODES: tuple[str, ...] = (
    "MALFORMED_EVENT",
    "NULL_CUSTOMER_ID",
    "SCHEMA_VIOLATION",
    "INVALID_CURRENCY",
    "DUPLICATE_TRANSACTION",
)


def load_approved_currencies(currencies_path: str | Path | None = None) -> frozenset[str]:
    """Load the approved ISO currency set from an explicit path or bundled package config."""
    if currencies_path is not None:
        raw = Path(currencies_path).read_text(encoding="utf-8")
    else:
        resource = importlib.resources.files("medallion_pipeline").joinpath(
            "config", "approved_currencies.json"
        )
        raw = resource.read_text(encoding="utf-8")

    payload = json.loads(raw)
    currencies = payload.get("approved_currencies")
    if not isinstance(currencies, list) or not all(isinstance(c, str) for c in currencies):
        raise ValueError("approved_currencies.json must contain a list of currency strings")
    return frozenset(currencies)
