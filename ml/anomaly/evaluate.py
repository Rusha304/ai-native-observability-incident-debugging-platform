#!/usr/bin/env python3
"""Compare anomaly detectors on injected failures, tracked in MLflow.

For each failure scenario (latency_spike, error_burst, intermittent_fault)
every detector is fit on a training series and scored on a held-out series
with different injection windows. Point-level precision/recall/F1 are logged
per scenario, plus macro averages per detector.

Usage:
    python ml/anomaly/evaluate.py
    python ml/anomaly/evaluate.py --detectors zscore isolation_forest
    python ml/anomaly/evaluate.py --no-mlflow          # just print the table
    MLFLOW_TRACKING_URI=... python ml/anomaly/evaluate.py

Results and the shipping decision are written up in
docs/ANOMALY_DETECTOR_COMPARISON.md.
"""

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np

from ml.anomaly.data import SCENARIOS, make_series
from ml.anomaly.detectors import IsolationForestDetector, ProphetDetector, ZScoreDetector

EXPERIMENT_NAME = "anomaly-detector-comparison"
TRAIN_SEED = 7
TEST_SEED = 21

DETECTORS = {
    "zscore": ZScoreDetector,
    "isolation_forest": IsolationForestDetector,
    "prophet": ProphetDetector,
}


def precision_recall_f1(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, float, float]:
    tp = int(np.sum((y_pred == 1) & (y_true == 1)))
    fp = int(np.sum((y_pred == 1) & (y_true == 0)))
    fn = int(np.sum((y_pred == 0) & (y_true == 1)))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def evaluate_detector(name: str, minutes: int) -> dict:
    results = {}
    for scenario in SCENARIOS:
        detector = DETECTORS[name]()
        train = make_series(scenario, minutes=minutes, seed=TRAIN_SEED)
        test = make_series(scenario, minutes=minutes, seed=TEST_SEED)

        start = time.perf_counter()
        detector.fit(train)
        fit_seconds = time.perf_counter() - start

        start = time.perf_counter()
        y_pred = detector.predict(test)
        predict_seconds = time.perf_counter() - start

        precision, recall, f1 = precision_recall_f1(test.labels, y_pred)
        results[scenario] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "fit_seconds": fit_seconds,
            "predict_seconds": predict_seconds,
            "params": detector.params(),
        }
    return results


def log_to_mlflow(name: str, results: dict) -> None:
    import mlflow

    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run(run_name=name):
        mlflow.log_param("detector", name)
        first = next(iter(results.values()))
        for key, val in first["params"].items():
            mlflow.log_param(key, val)

        f1s = []
        for scenario, metrics in results.items():
            for metric in ("precision", "recall", "f1"):
                mlflow.log_metric(f"{scenario}_{metric}", round(metrics[metric], 4))
            mlflow.log_metric(f"{scenario}_fit_seconds", round(metrics["fit_seconds"], 3))
            f1s.append(metrics["f1"])
        mlflow.log_metric("macro_f1", round(float(np.mean(f1s)), 4))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--detectors", nargs="+", choices=sorted(DETECTORS), default=sorted(DETECTORS)
    )
    parser.add_argument("--minutes", type=int, default=720)
    parser.add_argument("--no-mlflow", action="store_true")
    args = parser.parse_args()

    header = (
        f"{'detector':<18} {'scenario':<20} "
        f"{'precision':>9} {'recall':>7} {'f1':>6} {'fit(s)':>7}"
    )
    print(header)
    print("-" * len(header))

    for name in args.detectors:
        results = evaluate_detector(name, minutes=args.minutes)
        macro_f1 = float(np.mean([m["f1"] for m in results.values()]))
        for scenario, metrics in results.items():
            print(
                f"{name:<18} {scenario:<20} {metrics['precision']:>9.3f} "
                f"{metrics['recall']:>7.3f} {metrics['f1']:>6.3f} {metrics['fit_seconds']:>7.2f}"
            )
        print(f"{name:<18} {'macro avg':<20} {'':>9} {'':>7} {macro_f1:>6.3f}\n")

        if not args.no_mlflow:
            log_to_mlflow(name, results)

    if not args.no_mlflow:
        print(f"Runs logged to MLflow experiment '{EXPERIMENT_NAME}'. View with: mlflow ui")


if __name__ == "__main__":
    main()
