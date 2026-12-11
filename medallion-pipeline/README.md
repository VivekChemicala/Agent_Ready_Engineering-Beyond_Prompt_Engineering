# medallion-pipeline

A synthetic medallion data pipeline (`ingestion` -> `transformation` + `quarantine` -> `consumption`) built for **Databricks on AWS** (Unity Catalog Volumes + Serverless Jobs + Delta tables) with Databricks Asset Bundles (DABs) and GitHub Actions CI/CD.

> **Synthetic data only.** Every dataset and identifier (`cust-XXXX`, `merch-XXX`, `txn-XXXXX`) in this directory is synthetic and generated from a fixed random seed for testing and experimentation.

## Structure

```text
medallion-pipeline/
├── databricks.yml                      # Databricks Asset Bundle (dev / qa targets)
├── resources/medallion_job.yml         # 3-task Serverless workflow (ingestion -> transformation -> consumption)
├── pyproject.toml                      # Python wheel build + console scripts
├── docs/DATA_CONTRACT.md               # Formal data contract & reconciliation invariants
├── schemas/transaction_event.schema.json
├── data/sample_input/                  # Deterministic synthetic partition-<N>.jsonl files
├── src/medallion_pipeline/
│   ├── config/approved_currencies.json # Bundled reference data
│   ├── ingestion.py                    # Bronze partition discovery & raw ingestion
│   ├── transformation.py               # Silver validation, deduplication & quarantine routing
│   ├── consumption.py                  # Gold merchant summaries & reconciliation metrics
│   ├── local_runner.py                 # Local filesystem runner
│   ├── databricks_tasks.py             # Databricks Serverless PySpark + UC Volume entrypoints
│   ├── synthetic_data.py               # Deterministic synthetic partition generator
│   └── cli.py                          # Local CLI (`python -m medallion_pipeline`)
└── tests/test_medallion_pipeline.py    # Local unit & end-to-end test suite
```

## Run Locally

```bash
cd medallion-pipeline
pip install -r requirements-dev.txt
flake8 src tests
python -m pytest
PYTHONPATH=src python -m medallion_pipeline \
  --input data/sample_input \
  --output out/local-smoke \
  --run-id local-smoke
```

## Deploy to Databricks (DABs + GitHub Actions)

### GitHub Repository Configuration
Add these in **GitHub Repo Settings -> Secrets and variables -> Actions**:
- **Secrets**:
  - `DATABRICKS_HOST` (e.g. `https://dbc-xxxx.cloud.databricks.com`)
  - `DATABRICKS_TOKEN` (PAT or Service Principal OAuth token)
- **Variables** (optional):
  - `DATABRICKS_CATALOG` (defaults to `workspace`; set to your Unity Catalog name, e.g. `medallion_qa`)

### Manual CLI Deploy & Smoke Run
```bash
cd medallion-pipeline
databricks bundle validate -t qa --var="catalog=<your_catalog>"
databricks bundle deploy -t qa --var="catalog=<your_catalog>"

# Upload synthetic partitions to the Unity Catalog Volume
databricks fs mkdirs "dbfs:/Volumes/<your_catalog>/synthetic_medallion/raw/smoke-run"
for f in data/sample_input/partition-*.jsonl; do
  databricks fs cp --overwrite "$f" "dbfs:/Volumes/<your_catalog>/synthetic_medallion/raw/smoke-run/$(basename "$f")"
done

# Run the 3-task Serverless workflow
databricks bundle run medallion_pipeline_job -t qa \
  --var="catalog=<your_catalog>" \
  --params="run_id=smoke-run"
```

## LangGraph Agentic QA & Experiment 5 (Seeded-Bug A/B)

`qa_agent/` implements a 4-node **LangGraph** workflow (`design_tests` -> `stage_and_execute` -> `assert_and_triage` -> `report`) powered by Databricks Foundation Model Serving (or OpenAI) that stages synthetic partitions into Unity Catalog Volumes, triggers the Serverless job, queries Unity Catalog Delta tables via Serverless SQL, and triages failures.

```bash
cd medallion-pipeline
pip install -r requirements-dev.txt -r requirements-qa.txt
PYTHONPATH=src:. python -m pytest tests qa_agent/tests

# Run the plain pytest E2E functional test live on Databricks (zero LLM calls at runtime)
DATABRICKS_HOST=https://<workspace>.cloud.databricks.com \
DATABRICKS_TOKEN=<token> \
DATABRICKS_SQL_WAREHOUSE_ID=<warehouse-id> \
DATABRICKS_CATALOG=<catalog> \
PYTHONPATH=src:. python -m pytest -s -v tests/test_databricks_e2e.py

# Run a single live Databricks QA pass via the LangGraph QA Agent
PYTHONPATH=src:. python -m qa_agent.cli \
  --arm agent_ready --target databricks --model databricks-llama-4-maverick

# Run Experiment 5 (basic vs agent_ready against 6 seeded bugs + live Databricks verification)
PYTHONPATH=src:. python -m qa_agent.cli \
  --experiment --trials 1 --model databricks-llama-4-maverick --live-databricks-verify
```

See [`qa_agent/runs/RESULTS.md`](qa_agent/runs/RESULTS.md) for the initial paired trial results and [`docs/ARTICLE_DEC19.md`](docs/ARTICLE_DEC19.md) for the full Dec 19 article draft.
