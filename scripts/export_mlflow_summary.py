#!/usr/bin/env python3
"""Export key MLflow experiment metrics to a JSON artifact.

Reads from the local mlruns/ directory (the default file-store backend) and
writes a portable summary to benchmarks/ml/mlflow_run_summary.json so that
metric snapshots can be committed even though mlruns/ is gitignored.

Usage:
    python scripts/export_mlflow_summary.py
    python scripts/export_mlflow_summary.py --experiment anomaly-detector-comparison
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def export(experiment_name: str, output_path: Path) -> dict | None:
    try:
        import mlflow
    except ImportError:
        print("mlflow not installed; skipping export", file=sys.stderr)
        return None

    mlflow.set_tracking_uri(str(ROOT / "mlruns"))
    client = mlflow.tracking.MlflowClient()

    experiment = client.get_experiment_by_name(experiment_name)
    if experiment is None:
        print(f"experiment '{experiment_name}' not found in mlruns/", file=sys.stderr)
        return None

    runs = client.search_runs(experiment.experiment_id, order_by=["start_time DESC"], max_results=20)
    if not runs:
        print(f"no runs in experiment '{experiment_name}'", file=sys.stderr)
        return None

    summary = {
        "experiment": experiment_name,
        "runs": [],
    }
    for run in runs:
        summary["runs"].append({
            "run_id": run.info.run_id,
            "run_name": run.data.tags.get("mlflow.runName", ""),
            "status": run.info.status,
            "start_time": run.info.start_time,
            "params": dict(run.data.params),
            "metrics": {k: round(v, 4) for k, v in run.data.metrics.items()},
        })

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Exported {len(summary['runs'])} runs to {output_path}")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", default="anomaly-detector-comparison")
    parser.add_argument(
        "--output", default=str(ROOT / "benchmarks" / "ml" / "mlflow_run_summary.json")
    )
    args = parser.parse_args()
    export(args.experiment, Path(args.output))


if __name__ == "__main__":
    main()
