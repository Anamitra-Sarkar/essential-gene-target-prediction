"""Real GNN for essential gene prediction (node classification).

Uses torch_geometric GCN or GraphSAGE. 2-3 layers, dropout, batchnorm optional.
"""
from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F

try:
    from torch_geometric.nn import GCNConv, SAGEConv
except ImportError:
    GCNConv = None  # type: ignore
    SAGEConv = None  # type: ignore


class EssentialGNN(nn.Module):
    """Graph Neural Network for essentiality prediction.

    Args:
        in_dim: input feature dimension
        hidden_dim: hidden dimension
        out_dim: output dimension (1 for binary logit)
        num_layers: 2 or 3
        conv_type: 'gcn' or 'sage'
        dropout: dropout rate
    """

    def __init__(
        self,
        in_dim: int,
        hidden_dim: int = 64,
        out_dim: int = 1,
        num_layers: int = 2,
        conv_type: str = "gcn",
        dropout: float = 0.3,
    ):
        super().__init__()
        if GCNConv is None:
            raise ImportError("torch_geometric is required: pip install torch_geometric")
        assert num_layers in (2, 3), "num_layers must be 2 or 3"
        assert conv_type in ("gcn", "sage")

        self.num_layers = num_layers
        self.dropout = dropout
        Conv = GCNConv if conv_type == "gcn" else SAGEConv

        self.convs = nn.ModuleList()
        self.bns = nn.ModuleList()

        # first layer
        self.convs.append(Conv(in_dim, hidden_dim))
        self.bns.append(nn.BatchNorm1d(hidden_dim))
        # middle layers
        for _ in range(num_layers - 2):
            self.convs.append(Conv(hidden_dim, hidden_dim))
            self.bns.append(nn.BatchNorm1d(hidden_dim))
        # last layer
        self.convs.append(Conv(hidden_dim, hidden_dim))
        self.bns.append(nn.BatchNorm1d(hidden_dim))

        self.classifier = nn.Linear(hidden_dim, out_dim)

    def forward(self, x: torch.Tensor, edge_index: torch.Tensor) -> torch.Tensor:
        """Forward pass.

        Args:
            x: (N, in_dim)
            edge_index: (2, E)
        Returns:
            logits: (N,) if out_dim==1 else (N, out_dim)
        """
        for i, conv in enumerate(self.convs):
            x = conv(x, edge_index)
            x = self.bns[i](x)
            x = F.relu(x)
            x = F.dropout(x, p=self.dropout, training=self.training)
        logits = self.classifier(x)  # (N, 1)
        if logits.shape[1] == 1:
            return logits.squeeze(-1)  # (N,)
        return logits

    def predict_proba(self, x: torch.Tensor, edge_index: torch.Tensor) -> torch.Tensor:
        self.eval()
        with torch.no_grad():
            logits = self.forward(x, edge_index)
            return torch.sigmoid(logits)

    def explain_features(
        self, x: torch.Tensor, edge_index: torch.Tensor, node_idx: int
    ) -> torch.Tensor:
        """Simple gradient-based feature importance for a single node.

        Returns: (in_dim,) importance scores (abs gradient * input)
        """
        self.eval()
        x_req = x.clone().detach().requires_grad_(True)
        logits = self.forward(x_req, edge_index)
        score = logits[node_idx]
        score.backward()
        grad = x_req.grad[node_idx]  # (in_dim,)
        importance = (grad * x[node_idx]).detach()
        return importance
