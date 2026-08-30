import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import torch, tempfile, pathlib
from data_pipeline.build_dataset import build_dataset, stratified_gene_split
from src.evaluate import compute_metrics, evaluate

FIX = pathlib.Path(__file__).parent / "fixtures"

def test_compute_metrics():
    import numpy as np
    y_true = np.array([0,0,1,1])
    y_score = np.array([0.1,0.4,0.6,0.9])
    m = compute_metrics(y_true, y_score)
    assert m["auroc"] > 0.5
    assert m["auprc"] > 0.5

def test_evaluate_baselines():
    tmpdir = tempfile.mkdtemp()
    data = build_dataset(
        string_path=FIX / "synthetic_string.txt",
        deg_path=FIX / "synthetic_deg.txt",
        gff_path=FIX / "synthetic.gff",
        orthology_table=FIX / "synthetic_orthology.tsv",
        confidence=700,
    )
    splits = stratified_gene_split(data.num_nodes, data.y, seed=42)
    for k,v in splits.items():
        setattr(data, k, v)
    import pathlib as pl
    p = pl.Path(tmpdir) / "data.pt"
    torch.save(data, p)
    results = evaluate(p, model_path=None, split="test")
    assert "majority_baseline" in results
    assert "degree_baseline" in results
    assert "gnn" in results

def test_evaluate_with_model():
    import tempfile, pathlib, torch
    from src.model import EssentialGNN
    tmpdir = tempfile.mkdtemp()
    data = build_dataset(
        string_path=FIX / "synthetic_string.txt",
        deg_path=FIX / "synthetic_deg.txt",
        gff_path=FIX / "synthetic.gff",
        orthology_table=FIX / "synthetic_orthology.tsv",
        confidence=700,
    )
    splits = stratified_gene_split(data.num_nodes, data.y, seed=42)
    for k,v in splits.items():
        setattr(data, k, v)
    p_data = pathlib.Path(tmpdir) / "data.pt"
    torch.save(data, p_data)
    # create dummy model artifact
    m = EssentialGNN(in_dim=data.x.shape[1], hidden_dim=8, num_layers=2)
    artifact = {"state_dict": m.state_dict(), "config": {"in_dim": data.x.shape[1], "hidden_dim": 8, "num_layers": 2, "conv_type": "gcn", "dropout": 0.0}}
    p_model = pathlib.Path(tmpdir) / "model.pt"
    torch.save(artifact, p_model)
    results = evaluate(p_data, model_path=p_model, split="test")
    assert "gnn" in results
    assert "auroc" in results["gnn"]
