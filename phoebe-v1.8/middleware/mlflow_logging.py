"""
middleware/mlflow_logging.py — MLflow observability for Phoebe (PR 3)

Logs governance decisions, latency, and audit fields to MLflow.
Drop-in: call log_governance_event() after each governance pass.

Setup:
  1. pip install mlflow>=3.9.0
  2. Run MLflow server: mlflow server --host 0.0.0.0 --port 5000
  3. Set MLFLOW_TRACKING_URI env var (or adjust below)
"""

import mlflow
import json
from datetime import datetime
from typing import Optional

# Configure once at startup (place in your main app entry point)
mlflow.set_tracking_uri("http://localhost:5000")  # or your remote server
mlflow.set_experiment("Phoebe")


def log_governance_event(
    correlation_id: str,
    stage: str,
    decision: str,
    rule_id: Optional[str],
    rule_version: Optional[str],
    severity: Optional[str],
    input_hash: str,
    output_hash: str,
    latency_ms: float,
):
    """
    Log a governance decision to MLflow.
    Call this immediately after the governance gate.
    """
    log_entry = {
        "correlation_id": correlation_id,
        "stage": stage,
        "decision": decision,
        "rule_id": rule_id,
        "rule_version": rule_version,
        "severity": severity,
        "input_hash": input_hash,
        "output_hash": output_hash,
        "latency_ms": latency_ms,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }

    # MLflow run per event (lightweight; batch if needed for high throughput)
    with mlflow.start_run(run_name=f"{stage}-{correlation_id[:8]}"):
        mlflow.log_metric("latency_ms", latency_ms)
        mlflow.log_param("decision", decision)
        if rule_id:
            mlflow.log_param("rule_id", rule_id)
        if rule_version:
            mlflow.log_param("rule_version", rule_version)
        if severity:
            mlflow.log_param("severity", severity)
        mlflow.log_text(json.dumps(log_entry), "governance_event.json")
