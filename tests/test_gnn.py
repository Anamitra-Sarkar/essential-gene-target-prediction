import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import torch
from src.model import EssentialGNN

def test_gnn_forward_shape():
    torch.manual_seed(0)
    n, f = 12, 8
    x = torch.randn(n, f)
    edge_index = torch.tensor([[0,1,2,3,4,5,6], [1,2,3,4,5,6,7]], dtype=torch.long)
    for num_layers in [2,3]:
        for conv_type in ["gcn","sage"]:
            m = EssentialGNN(in_dim=f, hidden_dim=16, num_layers=num_layers, conv_type=conv_type)
            m.eval()
            with torch.no_grad():
                out = m(x, edge_index)
            assert out.shape == (n,), f"failed for {num_layers} {conv_type}: {out.shape}"
            probs = m.predict_proba(x, edge_index)
            assert probs.shape == (n,)
            assert (probs >= 0).all() and (probs <= 1).all()

def test_gnn_explain():
    torch.manual_seed(0)
    n, f = 6, 8
    x = torch.randn(n, f)
    edge_index = torch.tensor([[0,1,2],[1,2,0]], dtype=torch.long)
    m = EssentialGNN(in_dim=f, hidden_dim=8, num_layers=2)
    imp = m.explain_features(x, edge_index, node_idx=0)
    assert imp.shape == (f,)

def test_gnn_empty_edges():
    torch.manual_seed(0)
    n, f = 5, 8
    x = torch.randn(n, f)
    edge_index = torch.empty((2,0), dtype=torch.long)
    m = EssentialGNN(in_dim=f, hidden_dim=8, num_layers=2)
    m.eval()
    with torch.no_grad():
        out = m(x, edge_index)
    assert out.shape == (n,)
