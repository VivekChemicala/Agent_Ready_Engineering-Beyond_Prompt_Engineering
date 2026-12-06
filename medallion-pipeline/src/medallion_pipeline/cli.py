"""Command-line interface for running the medallion pipeline locally."""

from __future__ import annotations

import argparse
import json
import sys

from medallion_pipeline.local_runner import run_local_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="medallion-local",
        description="Run the synthetic medallion transaction pipeline locally.",
    )
    parser.add_argument("--input", required=True, help="Directory containing partition-<N>.jsonl")
    parser.add_argument("--output", required=True, help="Directory for medallion layer outputs")
    parser.add_argument("--run-id", default="local-run", help="Deterministic run identifier")
    parser.add_argument(
        "--currencies-path",
        default=None,
        help="Optional override path to approved_currencies.json",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        metrics = run_local_pipeline(
            input_dir=args.input,
            output_dir=args.output,
            run_id=args.run_id,
            currencies_path=args.currencies_path,
        )
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
