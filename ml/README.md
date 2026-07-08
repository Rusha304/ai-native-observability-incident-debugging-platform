# ML Experiments

Offline experiments backing the ML components shipped in the platform.

```
anomaly/      z-score vs Isolation Forest vs Prophet on injected failures
classifier/   DistilBERT incident failure-type classifier for the assistant
```

Install the ML extras first:

```bash
pip install -e ".[ml]"
```

## Anomaly detector comparison

```bash
python ml/anomaly/evaluate.py          # tracked in MLflow
mlflow ui                              # browse runs
```

Results and the shipping decision (Isolation Forest) are written up in
[docs/ANOMALY_DETECTOR_COMPARISON.md](../docs/ANOMALY_DETECTOR_COMPARISON.md).
The production integration lives in `workers/anomaly_detector/ml_detector.py`.

## Incident classifier

```bash
python ml/classifier/make_dataset.py   # build labeled incident texts
python ml/classifier/train.py          # fine-tune DistilBERT, tracked in MLflow
```

The trained model is saved to `ml/models/incident-classifier/` (gitignored)
and loaded by the incident assistant at startup; without it the assistant
falls back to a keyword classifier. See `services/incident_assistant/`.
