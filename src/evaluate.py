"""Evaluation: AUROC, AUPRC vs baselines."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict

import torch
import numpy as np

try:
    from sklearn.metrics import roc_auc_score, average_precision_score, accuracy_score
except ImportError:
    roc_auc_score = None  # type: ignore
    average_precision_score = None  # type: ignore

from .data import load_dataset
from .model import EssentialGNN


def compute_metrics(y_true: np.ndarray, y_score: np.ndarray) -> Dict[str, float]:
    if roc_auc_score is None:
        raise ImportError("scikit-learn required")
    # handle single-class case
    if len(np.unique(y_true)) < 2:
        return {"auroc": float("nan"), "auprc": float("nan"), "accuracy": float(np.mean((y_score > 0.5) == y_true))}
    auroc = roc_auc_score(y_true, y_score)
    auprc = average_precision_score(y_true, y_score)
    acc = accuracy_score(y_true, y_score > 0.5)
    return {"auroc": float(auroc), "auprc": float(auprc), "accuracy": float(acc)}


def evaluate(
    data_path: str | Path,
    model_path: str | Path | None = None,
    split: str = "test",
) -> Dict[str, Dict[str, float]]:
    data = load_dataset(data_path)
    mask_attr = f"{split}_mask"
    if not hasattr(data, mask_attr):
        raise ValueError(f"Dataset missing {mask_attr}")

    mask = getattr(data, mask_attr)
    y_true = data.y[mask].numpy()

    results: Dict[str, Dict[str, float]] = {}

    # Naive majority baseline: predict majority class prob
    majority = int(np.bincount(y_true).argmax()) if len(y_true) else 0
    majority_score = np.full_like(y_true, float(majority), dtype=float)
    # For AUROC/AUPRC, majority baseline is constant predictor -> use 0.5 or majority
    # We'll report metrics with constant 0.5 prob plus accuracy
    results["majority_baseline"] = compute_metrics(y_true, majority_score * 0.5 + 0.25) if len(np.unique(y_true)) >= 2 else {"auroc": 0.5, "auprc": float(np.mean(y_true)), "accuracy": float(np.mean(y_true == majority))}
    # Actually majority baseline: predict prior
    prior = float(np.mean(y_true)) if len(y_true) else 0.0
    prior_scores = np.full_like(y_true, prior, dtype=float)
    # AUROC of constant is 0.5, AUPRC = prior
    results["majority_baseline"] = {
        "auroc": 0.5 if len(np.unique(y_true)) >= 2 else float("nan"),
        "auprc": float(prior),
        "accuracy": float(np.mean(y_true == majority)) if len(y_true) else 0.0,
    }

    # Degree-only baseline: logistic regression on degree_norm feature (col 0)
    try:
        from sklearn.linear_model import LogisticRegression

        X_train = data.x[data.train_mask].numpy()[:, 0:1]  # degree
        y_train = data.y[data.train_mask].numpy()
        X_eval = data.x[mask].numpy()[:, 0:1]
        if len(np.unique(y_train)) >= 2:
            clf = LogisticRegression(max_iter=500)
            clf.fit(X_train, y_train)
            degree_scores = clf.predict_proba(X_eval)[:, 1]
            results["degree_baseline"] = compute_metrics(y_true, degree_scores)
        else:
            results["degree_baseline"] = {"auroc": float("nan"), "auprc": float("nan"), "accuracy": float("nan")}
    except Exception as e:
        results["degree_baseline"] = {"auroc": float("nan"), "auprc": float("nan"), "accuracy": float("nan"), "error": str(e)}  # type: ignore

    # GNN model if provided
    if model_path and Path(model_path).exists():
        artifact = torch.load(model_path, weights_only=False, map_location="cpu")
        cfg = artifact.get("config", {})
        in_dim = cfg.get("in_dim", data.x.shape[1])
        model = EssentialGNN(
            in_dim=in_dim,
            hidden_dim=cfg.get("hidden_dim", 64),
            num_layers=cfg.get("num_layers", 2),
            conv_type=cfg.get("conv_type", "gcn"),
            dropout=cfg.get("dropout", 0.0),
        )
        model.load_state_dict(artifact["state_dict"])
        model.eval()
        with torch.no_grad():
            logits = model(data.x, data.edge_index)
            probs = torch.sigmoid(logits).numpy()
        gnn_scores = probs[mask.numpy() if isinstance(mask, torch.Tensor) else mask]
        results["gnn"] = compute_metrics(y_true, gnn_scores)
    else:
        results["gnn"] = {"auroc": float("nan"), "auprc": float("nan"), "accuracy": float("nan"), "note": "no model provided"}  # type: ignore

    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--model", default=None)
    parser.add_argument("--split", default="test", choices=["train", "val", "test"])
    args = parser.parse_args()
    results = evaluate(args.data, args.model, split=args.split)
    for name, metrics in results.items():
        print(f"{name}: {metrics}")


if __name__ == "__main__":
    main()
