"""Training loop for EssentialGNN."""
from __future__ import annotations

import argparse
from pathlib import Path

import torch
import torch.nn as nn

from .model import EssentialGNN
from .data import load_dataset


def train(
    data_path: str | Path,
    out_path: str | Path,
    hidden_dim: int = 64,
    num_layers: int = 2,
    conv_type: str = "gcn",
    dropout: float = 0.3,
    lr: float = 1e-3,
    weight_decay: float = 5e-4,
    epochs: int = 100,
    patience: int = 15,
    seed: int = 42,
):
    torch.manual_seed(seed)
    data = load_dataset(data_path)

    # Ensure masks exist
    if not hasattr(data, "train_mask"):
        from data_pipeline.build_dataset import stratified_gene_split

        splits = stratified_gene_split(data.num_nodes, data.y)
        for k, v in splits.items():
            setattr(data, k, v)

    # Handle class imbalance via pos_weight
    num_pos = int(data.y[data.train_mask].sum()) if int(data.y[data.train_mask].sum()) > 0 else 1
    num_neg = int(data.train_mask.sum()) - num_pos
    pos_weight = torch.tensor([num_neg / max(num_pos, 1)], dtype=torch.float)

    in_dim = data.x.shape[1]
    model = EssentialGNN(
        in_dim=in_dim,
        hidden_dim=hidden_dim,
        num_layers=num_layers,
        conv_type=conv_type,
        dropout=dropout,
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=weight_decay)
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    best_val_auprc = -1
    best_state = None
    patience_counter = 0

    from .evaluate import compute_metrics

    for epoch in range(1, epochs + 1):
        model.train()
        optimizer.zero_grad()
        logits = model(data.x, data.edge_index)
        loss = criterion(logits[data.train_mask], data.y[data.train_mask].float())
        loss.backward()
        optimizer.step()

        # Validation
        model.eval()
        with torch.no_grad():
            logits_all = model(data.x, data.edge_index)
            probs = torch.sigmoid(logits_all)
            # compute val AUPRC if val set has both classes
            y_val = data.y[data.val_mask]
            p_val = probs[data.val_mask]
            if len(y_val) > 0 and y_val.min() != y_val.max():
                from sklearn.metrics import average_precision_score

                auprc = average_precision_score(y_val.numpy(), p_val.numpy())
            else:
                auprc = 0.0

        print(f"Epoch {epoch:03d} | loss {loss.item():.4f} | val AUPRC {auprc:.4f}")

        if auprc > best_val_auprc:
            best_val_auprc = auprc
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}
            patience_counter = 0
        else:
            patience_counter += 1
            if patience_counter >= patience:
                print(f"Early stopping at epoch {epoch}")
                break

    # Save best
    if best_state is not None:
        model.load_state_dict(best_state)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Save artifact with metadata
    artifact = {
        "state_dict": model.state_dict(),
        "config": {
            "in_dim": in_dim,
            "hidden_dim": hidden_dim,
            "num_layers": num_layers,
            "conv_type": conv_type,
            "dropout": dropout,
        },
        "gene_ids": getattr(data, "gene_ids", None),
        "feature_dim": in_dim,
    }
    torch.save(artifact, out_path)
    print(f"Saved model to {out_path} (best val AUPRC {best_val_auprc:.4f})")
    return model, best_val_auprc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--hidden-dim", type=int, default=64)
    parser.add_argument("--num-layers", type=int, default=2)
    parser.add_argument("--conv-type", default="gcn", choices=["gcn", "sage"])
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    train(
        data_path=args.data,
        out_path=args.out,
        hidden_dim=args.hidden_dim,
        num_layers=args.num_layers,
        conv_type=args.conv_type,
        epochs=args.epochs,
        lr=args.lr,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
