PR1: Post-LLM Governance: MVP, MLflow Observability

What this patch adds:
- governance/post_llm.py with pre-compiled PII regex, memory boundary, tone checks
- agent/phoebe.py wiring to gate LLM outputs via governance gate (fail-closed) and stdout logs
- optional MLflow integration scaffold (middleware/mlflow_logging.py) and ready-to-run snippet
- tests/test_governance_post_llm.py with 5 scenarios
- memory/2026-02-21.md updated with test matrix

How to run locally:
- Ensure MLflow is running: mlflow server --host 0.0.0.0 --port 5000
- Configure MLflow in code: mlflow.set_tracking_uri("http://localhost:5000"), mlflow.set_experiment("Phoebe")
- Run tests: python -m pytest tests/test_governance_post_llm.py
- Exercise a few prompts and confirm stdout logs reflect governance decisions; verify MLflow events appear in the UI

Patch contains:
- governance/post_llm.py
- agent/phoebe.py
- middleware/mlflow_logging.py
- tests/test_governance_post_llm.py
- memory/2026-02-21.md
