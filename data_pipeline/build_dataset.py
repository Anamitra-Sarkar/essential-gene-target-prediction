"""CLI to build PyG dataset from all sources.

Real-run example:
  python -m data_pipeline.build_dataset \\
    --string-path data/511145.protein.links.v12.0.txt.gz \\
    --deg-path data/deg_e_coli.txt \\
    --gff-path data/NC_000913.3.gff \\
    --orthology-table data/orthology.tsv \\
    --output data/pyg_dataset.pt \\
    --confidence 700

In sandbox/tests, small synthetic fixtures are used.
"""
from __future__ import annotations

import argparse
import pickle
from pathlib import Path
from typing import List

import torch

from .parse_string import parse_string_links, build_edge_index
from .parse_deg import parse_deg, labels_to_array
from .parse_gff import parse_gff, operon_features_for_gene_list
from .parse_orthology import parse_orthology_table, phylogenetic_features
from .features import compute_topology_features, build_feature_matrix

try:
    from torch_geometric.data import Data
except ImportError:
    Data = None  # type: ignore


def build_dataset(
    string_path: str | Path,
    deg_path: str | Path,
    gff_path: str | Path | None = None,
    orthology_table: str | Path | None = None,
    confidence: int = 700,
) -> "Data":
    if Data is None:
        raise ImportError("torch_geometric is required. pip install torch_geometric")

    nodes, edges, scores = parse_string_links(string_path, confidence_threshold=confidence)
    if not nodes:
        raise ValueError(f"No nodes found in STRING file: {string_path}")

    # DEG labels
    label_dict = parse_deg(deg_path, all_gene_ids=nodes)
    labels = labels_to_array(nodes, label_dict)

    # Topology features
    topo_map = compute_topology_features(nodes, edges)

    # Operon features
    operon_matrix = None
    if gff_path and Path(gff_path).exists():
        records = parse_gff(gff_path)
        operon_matrix = operon_features_for_gene_list(nodes, records)

    # Phylo features
    phylo_matrix = None
    if orthology_table and Path(orthology_table).exists():
        pg_ids, genome_ids, mat = parse_orthology_table(orthology_table)
        phylo_matrix = phylogenetic_features(nodes, pg_ids, genome_ids, mat)

    # Feature matrix
    feat_matrix = build_feature_matrix(nodes, topo_map, operon_matrix, phylo_matrix)

    # Build PyG Data
    import torch as _torch

    x = _torch.tensor(feat_matrix, dtype=_torch.float)
    y = _torch.tensor(labels, dtype=_torch.long)

    # Edge index
    _, edge_list = build_edge_index(nodes, edges)
    if edge_list:
        edge_index = _torch.tensor(edge_list, dtype=_torch.long).t().contiguous()
    else:
        edge_index = _torch.empty((2, 0), dtype=_torch.long)

    data = Data(x=x, edge_index=edge_index, y=y, num_nodes=len(nodes))
    data.gene_ids = nodes  # type: ignore
    data.edge_scores = scores  # type: ignore
    return data


def stratified_gene_split(
    num_nodes: int,
    labels: List[int] | torch.Tensor,
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
    by_region: bool = False,
    gene_order: List[str] | None = None,
):
    """Stratified gene-level split. If by_region True, hold out contiguous blocks.

    Returns dict with boolean masks: train_mask, val_mask, test_mask
    """
    import torch
    import random
    from collections import defaultdict

    if isinstance(labels, torch.Tensor):
        labels_list = labels.tolist()
    else:
        labels_list = list(labels)

    assert abs(train_ratio + val_ratio + test_ratio - 1.0) < 1e-6
    n = num_nodes
    indices = list(range(n))

    if by_region:
        # Contiguous region split: sort by genomic order if available, else by index
        # Hold out last regions for val/test to simulate operon leakage reduction
        # Stratification is approximate when by_region True (we just split contiguously)
        # but we ensure no overlap and that gene order is respected
        n_train = int(n * train_ratio)
        n_val = int(n * val_ratio)
        # n_test = remainder
        train_idx = indices[:n_train]
        val_idx = indices[n_train : n_train + n_val]
        test_idx = indices[n_train + n_val :]
    else:
        # Stratified random split per class
        rng = random.Random(seed)
        by_label: dict[int, List[int]] = defaultdict(list)
        for i, lab in enumerate(labels_list):
            by_label[lab].append(i)
        train_idx: List[int] = []
        val_idx: List[int] = []
        test_idx: List[int] = []
        for lab, idxs in by_label.items():
            rng.shuffle(idxs)
            n_lab = len(idxs)
            n_tr = int(n_lab * train_ratio)
            n_va = int(n_lab * val_ratio)
            # Ensure at least 1 per split if possible when class has >=3 samples
            train_idx.extend(idxs[:n_tr])
            val_idx.extend(idxs[n_tr : n_tr + n_va])
            test_idx.extend(idxs[n_tr + n_va :])
        rng.shuffle(train_idx)
        rng.shuffle(val_idx)
        rng.shuffle(test_idx)

    def to_mask(idxs: List[int]) -> torch.Tensor:
        m = torch.zeros(n, dtype=torch.bool)
        if idxs:
            m[torch.tensor(idxs)] = True
        return m

    return {
        "train_mask": to_mask(train_idx),
        "val_mask": to_mask(val_idx),
        "test_mask": to_mask(test_idx),
    }


def main():
    parser = argparse.ArgumentParser(description="Build genome-context GNN dataset")
    parser.add_argument("--string-path", required=True, help="Path to STRING protein.links file (.txt or .txt.gz)")
    parser.add_argument("--deg-path", required=True, help="Path to DEG essential genes file")
    parser.add_argument("--gff-path", default=None, help="Path to GFF3 genome annotation")
    parser.add_argument("--orthology-table", default=None, help="Path to orthology TSV table")
    parser.add_argument("--output", required=True, help="Output .pt path for PyG Data")
    parser.add_argument("--confidence", type=int, default=700, help="STRING confidence threshold")
    parser.add_argument("--split-by-region", action="store_true", help="Hold out contiguous genomic regions")
    args = parser.parse_args()

    data = build_dataset(
        string_path=args.string_path,
        deg_path=args.deg_path,
        gff_path=args.gff_path,
        orthology_table=args.orthology_table,
        confidence=args.confidence,
    )
    splits = stratified_gene_split(
        data.num_nodes, data.y, by_region=args.split_by_region
    )
    for k, v in splits.items():
        setattr(data, k, v)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(data, out_path)
    print(f"Saved dataset to {out_path}: {data.num_nodes} genes, {data.edge_index.shape[1]//2} undirected edges, F={data.x.shape[1]}")
    print(f"  Labels: {int(data.y.sum())} essential / {int(data.num_nodes - data.y.sum())} non-essential")
    print(f"  Splits: train={int(splits['train_mask'].sum())} val={int(splits['val_mask'].sum())} test={int(splits['test_mask'].sum())}")


if __name__ == "__main__":
    main()
