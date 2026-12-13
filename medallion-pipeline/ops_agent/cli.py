"""CLI entry point for Experiment 6 (Agentic Tech Ops)."""

from __future__ import annotations

import argparse
from pathlib import Path

from ops_agent.experiment import render_results_markdown, run_experiment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run Experiment 6: Deterministic Scripts vs. Basic vs. Ops-Ready Agent"
    )
    parser.add_argument(
        "--arm",
        choices=["deterministic", "basic", "ops_ready", "all"],
        default="all",
        help="Which arm(s) to run (default: all)",
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=1,
        help="Number of paired trials per arm (default: 1)",
    )
    parser.add_argument(
        "--provider",
        choices=["databricks", "openai"],
        default="databricks",
        help="LLM provider for Arms B & C (default: databricks)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Explicit model name (defaults to databricks-llama-4-maverick)",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.0,
        help="LLM temperature (default: 0.0)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("out/ops_agent_runs"),
        help=(
            "Directory to save JSON runs, summary.json, and RESULTS.md "
            "(default: out/ops_agent_runs)"
        ),
    )
    args = parser.parse_args(argv)

    arms = ["deterministic", "basic", "ops_ready"] if args.arm == "all" else [args.arm]
    summary = run_experiment(
        arms=arms,
        trials=args.trials,
        provider=args.provider,
        model=args.model,
        temperature=args.temperature,
        output_dir=args.output_dir,
    )
    print(render_results_markdown(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
