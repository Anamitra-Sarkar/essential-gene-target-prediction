import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import torch
from data_pipeline.build_dataset import stratified_gene_split, build_dataset

FIX = pathlib.Path(__file__).parent / "fixtures"

def test_stratified_split_no_leakage():
    labels = torch.tensor([1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0])
    splits = stratified_gene_split(20, labels, train_ratio=0.7, val_ratio=0.15, test_ratio=0.15, seed=42)
    tr, va, te = splits["train_mask"], splits["val_mask"], splits["test_mask"]
    # no overlap
    assert not (tr & va).any()
    assert not (tr & te).any()
    assert not (va & te).any()
    # all covered
    assert (tr | va | te).sum() == 20
    # stratified: each split should have both classes if possible
    # Check train has at least 1 essential and 1 non-essential
    assert (labels[tr] == 1).any()
    assert (labels[tr] == 0).any()

def test_region_split_no_leakage():
    labels = torch.tensor([0]*20)
    splits = stratified_gene_split(20, labels, by_region=True)
    tr, va, te = splits["train_mask"], splits["val_mask"], splits["test_mask"]
    assert not (tr & va).any()
    assert not (tr & te).any()
    assert (tr | va | te).sum() == 20
    # region split: train should be first contiguous block
    tr_idx = tr.nonzero().flatten().tolist()
    va_idx = va.nonzero().flatten().tolist()
    te_idx = te.nonzero().flatten().tolist()
    if tr_idx and va_idx:
        assert max(tr_idx) < min(va_idx)
    if va_idx and te_idx:
        assert max(va_idx) < min(te_idx)

def test_build_dataset_integration():
    data = build_dataset(
        string_path=FIX / "synthetic_string.txt",
        deg_path=FIX / "synthetic_deg.txt",
        gff_path=FIX / "synthetic.gff",
        orthology_table=FIX / "synthetic_orthology.tsv",
        confidence=700,
    )
    assert data.x.shape[0] == data.num_nodes
    assert data.x.shape[1] == 8
    assert data.y.shape[0] == data.num_nodes
    assert data.edge_index.shape[0] == 2
    # test split after build
    splits = stratified_gene_split(data.num_nodes, data.y, seed=0)
    assert splits["train_mask"].sum() > 0
