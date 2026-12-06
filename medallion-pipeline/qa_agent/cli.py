"""CLI for running the LangGraph QA Agent or Experiment 5 A/B benchmark."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from qa_agent.databricks_client import DatabricksQAClient
from qa_agent.experiment import run_ab_experiment
from qa_agent.graph import (
    build_qa_graph,
    load_agent_ready_context,
    load_code_context,
)
from qa_agent.llm import create_chat_model, resolve_model_name


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the LangGraph QA Agent (local or live Databricks) or Experiment 5 A/B."
    )
    parser.add_argument("--provider", default="databricks", choices=["databricks", "openai"])
    parser.add_argument("--model", default=None)
    parser.add_argument("--arm", default="agent_ready", choices=["basic", "agent_ready"])
    parser.add_argument("--target", default="local", choices=["local", "databricks"])
    parser.add_argument("--max-cases", type=int, default=6)
    parser.add_argument("--run-prefix", default="qa-run")
    parser.add_argument("--output-dir", default="qa_agent/runs")
    parser.add_argument("--experiment", action="store_true", help="Run Experiment 5 A/B benchmark")
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument(
        "--live-databricks-verify",
        action="store_true",
        help="In --experiment mode, also verify generated cases live on Databricks Serverless",
    )
    args = parser.parse_args(argv)

    resolved_model = resolve_model_name(provider=args.provider, model=args.model)
    chat_model = create_chat_model(provider=args.provider, model=resolved_model, temperature=0.0)

    if args.experiment:
        db_client = DatabricksQAClient() if args.live_databricks_verify else None
        summary = run_ab_experiment(
            chat_model=chat_model,
            model_name=resolved_model,
            trials=args.trials,
            max_cases=args.max_cases,
            output_dir=args.output_dir,
            live_databricks_client=db_client,
        )
        print(json.dumps(summary["arm_stats"], indent=2))
        return 0

    db_client = DatabricksQAClient() if args.target == "databricks" else None
    graph = build_qa_graph(
        chat_model=chat_model,
        databricks_client=db_client,
        max_cases=args.max_cases,
    )
    code_context = load_code_context()
    contract_context, skill_context = load_agent_ready_context()
    final_state = graph.invoke(
        {
            "arm": args.arm,
            "target_mode": args.target,
            "model_name": resolved_model,
            "run_prefix": args.run_prefix,
            "seeded_bug": None,
            "code_context": code_context,
            "contract_context": contract_context if args.arm == "agent_ready" else "",
            "skill_context": skill_context if args.arm == "agent_ready" else "",
            "started_at": time.monotonic(),
        }
    )
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / f"{args.run_prefix}_report.json"
    report_path.write_text(json.dumps(final_state["report"], indent=2) + "\n", encoding="utf-8")
    print(json.dumps(final_state["report"], indent=2))
    return 0 if final_state["report"]["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
