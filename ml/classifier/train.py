#!/usr/bin/env python3
"""Fine-tune DistilBERT to classify incidents by failure type.

Trains distilbert-base-uncased on the synthetic incident texts from
make_dataset.py and saves the model + tokenizer to ml/models/incident-classifier,
where the incident assistant loads it at startup. Runs are tracked in MLflow
(experiment: incident-classifier).

On an M-series Mac this uses the MPS backend and finishes in a few minutes;
on CPU expect ~10 minutes with the default dataset size.

Usage:
    python ml/classifier/make_dataset.py
    python ml/classifier/train.py
    python ml/classifier/train.py --epochs 2 --no-mlflow
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ml.classifier import BASE_MODEL, ID2LABEL, LABEL2ID, LABELS, MODEL_DIR


def load_jsonl(path: Path) -> tuple[list[str], list[int]]:
    texts, labels = [], []
    with path.open() as fh:
        for line in fh:
            row = json.loads(line)
            texts.append(row["text"])
            labels.append(LABEL2ID[row["label"]])
    return texts, labels


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "ml" / "classifier" / "data")
    parser.add_argument("--out", type=Path, default=ROOT / MODEL_DIR)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=5e-5)
    parser.add_argument("--no-mlflow", action="store_true")
    args = parser.parse_args()

    import numpy as np
    import torch
    from torch.utils.data import Dataset
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        Trainer,
        TrainingArguments,
    )

    train_texts, train_labels = load_jsonl(args.data / "train.jsonl")
    val_texts, val_labels = load_jsonl(args.data / "val.jsonl")
    print(f"train={len(train_texts)} val={len(val_texts)} labels={LABELS}")

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(
        BASE_MODEL,
        num_labels=len(LABELS),
        id2label=ID2LABEL,
        label2id=LABEL2ID,
    )

    class IncidentDataset(Dataset):
        def __init__(self, texts: list[str], labels: list[int]):
            self.encodings = tokenizer(texts, truncation=True, padding=True, max_length=256)
            self.labels = labels

        def __len__(self):
            return len(self.labels)

        def __getitem__(self, idx):
            item = {k: torch.tensor(v[idx]) for k, v in self.encodings.items()}
            item["labels"] = torch.tensor(self.labels[idx])
            return item

    def compute_metrics(eval_pred):
        logits, labels = eval_pred
        preds = np.argmax(logits, axis=-1)
        accuracy = float((preds == labels).mean())
        # macro F1 without sklearn dependency in the training loop
        f1s = []
        for label_id in range(len(LABELS)):
            tp = int(((preds == label_id) & (labels == label_id)).sum())
            fp = int(((preds == label_id) & (labels != label_id)).sum())
            fn = int(((preds != label_id) & (labels == label_id)).sum())
            p = tp / (tp + fp) if tp + fp else 0.0
            r = tp / (tp + fn) if tp + fn else 0.0
            f1s.append(2 * p * r / (p + r) if p + r else 0.0)
        return {"accuracy": accuracy, "macro_f1": float(np.mean(f1s))}

    training_args = TrainingArguments(
        output_dir=str(args.out / "checkpoints"),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=64,
        learning_rate=args.lr,
        eval_strategy="epoch",
        logging_steps=25,
        save_strategy="no",
        report_to=[],
        seed=42,
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=IncidentDataset(train_texts, train_labels),
        eval_dataset=IncidentDataset(val_texts, val_labels),
        compute_metrics=compute_metrics,
    )

    trainer.train()
    metrics = trainer.evaluate()
    print({k: round(v, 4) for k, v in metrics.items() if isinstance(v, float)})

    args.out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.out)
    tokenizer.save_pretrained(args.out)
    print(f"model saved to {args.out}")

    if not args.no_mlflow:
        import mlflow

        mlflow.set_experiment("incident-classifier")
        with mlflow.start_run():
            mlflow.log_params({
                "base_model": BASE_MODEL,
                "epochs": args.epochs,
                "batch_size": args.batch_size,
                "learning_rate": args.lr,
                "train_size": len(train_texts),
                "val_size": len(val_texts),
            })
            mlflow.log_metrics({
                "val_accuracy": metrics.get("eval_accuracy", 0.0),
                "val_macro_f1": metrics.get("eval_macro_f1", 0.0),
            })
        print("run logged to MLflow experiment 'incident-classifier'")


if __name__ == "__main__":
    main()
