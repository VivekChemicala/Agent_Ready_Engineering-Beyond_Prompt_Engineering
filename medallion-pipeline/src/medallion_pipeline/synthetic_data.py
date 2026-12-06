"""Deterministic synthetic transaction partition generator.

SYNTHETIC DATA ONLY: All generated IDs (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`)
and amounts are fictional placeholders created solely for testing.
"""

from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

APPROVED_CURRENCIES = ["USD", "EUR", "GBP", "CAD", "JPY"]
CHANNELS = ["web", "mobile", "pos"]


def generate_synthetic_partitions(
    output_dir: str | Path,
    partitions: int = 3,
    records_per_partition: int = 12,
    seed: int = 42,
) -> list[Path]:
    """Generate deterministic synthetic `partition-<N>.jsonl` files including edge cases."""
    rng = random.Random(seed)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    base_time = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)

    created_paths: list[Path] = []
    txn_counter = 1
    first_valid_record: dict | None = None

    for part in range(partitions):
        path = out / f"partition-{part}.jsonl"
        lines: list[str] = []
        for offset in range(records_per_partition):
            txn_id = f"txn-{txn_counter:05d}"
            txn_counter += 1
            customer_id = f"cust-{rng.randint(1, 25):04d}"
            merchant_id = f"merch-{rng.randint(1, 8):03d}"
            amount = round(rng.uniform(10.0, 950.0), 2)
            currency = rng.choice(APPROVED_CURRENCIES)
            event_dt = base_time + timedelta(
                days=rng.randint(0, 3), minutes=rng.randint(0, 1439)
            )
            event_time = event_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            record = {
                "offset": offset,
                "key": customer_id,
                "timestamp": int(event_dt.timestamp() * 1000),
                "value": {
                    "transaction_id": txn_id,
                    "customer_id": customer_id,
                    "amount": amount,
                    "currency": currency,
                    "event_time": event_time,
                    "merchant_id": merchant_id,
                    "channel": rng.choice(CHANNELS),
                    "dataset_label": "SYNTHETIC",
                },
            }

            if part == 0 and offset == 0:
                first_valid_record = record
            elif part == 0 and offset == 3:
                record["value"]["customer_id"] = None
                record["key"] = None
            elif part == 0 and offset == 5:
                record["value"]["currency"] = "XYZ"
            elif part == 1 and offset == 2:
                record["value"]["amount"] = -15.50
            elif part == 1 and offset == 6:
                lines.append("{not-valid-json")
                continue
            elif part == 2 and offset == 4 and first_valid_record is not None:
                dup = json.loads(json.dumps(first_valid_record))
                dup["offset"] = offset
                lines.append(json.dumps(dup))
                continue

            lines.append(json.dumps(record))

        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        created_paths.append(path)

    return created_paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate synthetic partition-<N>.jsonl test files."
    )
    parser.add_argument("--output", required=True, help="Output directory")
    parser.add_argument("--partitions", type=int, default=3)
    parser.add_argument("--records-per-partition", type=int, default=12)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)
    paths = generate_synthetic_partitions(
        output_dir=args.output,
        partitions=args.partitions,
        records_per_partition=args.records_per_partition,
        seed=args.seed,
    )
    print(f"Generated {len(paths)} synthetic partition files in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
