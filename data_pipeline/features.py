"""Feature construction: topology + genome-context.

Topology features on STRING network:
 - degree (normalized)
 - PageRank (Jeong et al. 2001 centrality-essentiality link)

Genome-context features:
 - operon features (from GFF)
 - phylogenetic profile features (from orthology table)

All features are returned as numpy arrays / lists ready for GNN input.
"""
from __future__ import annotations

from typing import Dict, List, Tuple
import math

import networkx as nx


def compute_topology_features(
    nodes: List[str],
    edges: List[Tuple[str, str]],
) -> Dict[str, List[float]]:
    """Compute degree and PageRank per node.

    Returns dict node -> [degree_norm, pagerank]
    degree_norm = degree / (N-1)  (if N>1)
    """
    G = nx.Graph()
    G.add_nodes_from(nodes)
    # edges are deduplicated undirected pairs
    G.add_edges_from(edges)

    n = len(nodes)
    deg = dict(G.degree())
    # PageRank with fallback
    try:
        pr = nx.pagerank(G, alpha=0.85, max_iter=200) if n > 0 else {}
    except Exception:
        pr = {node: 1.0 / n if n else 0 for node in nodes}

    out: Dict[str, List[float]] = {}
    for node in nodes:
        d = deg.get(node, 0)
        d_norm = d / (n - 1) if n > 1 else 0.0
        p = pr.get(node, 0.0)
        out[node] = [float(d_norm), float(p)]
        out[node.lower()] = out[node]
    return out


def build_feature_matrix(
    gene_ids: List[str],
    topology_map: Dict[str, List[float]],
    operon_matrix: List[List[float]] | None,
    phylo_matrix: List[List[float]] | None,
) -> List[List[float]]:
    """Combine features into N x F matrix aligned to gene_ids.

    Topology: 2 dims (degree_norm, pagerank)
    Operon: 3 dims (in_operon, neighbor_count, operon_size)
    Phylo: 3 dims (conservation, entropy, count)  [or G dims if full profile]

    Final F = 2 + 3 + 3 = 8 by default.
    """
    n = len(gene_ids)
    topo_dim = 2
    operon_dim = 3 if operon_matrix is not None else 0
    phylo_dim = len(phylo_matrix[0]) if phylo_matrix and len(phylo_matrix) > 0 and len(phylo_matrix[0]) > 0 else 0

    out: List[List[float]] = []
    for i, gid in enumerate(gene_ids):
        row: List[float] = []
        # topology
        t = topology_map.get(gid) or topology_map.get(gid.lower()) or [0.0, 0.0]
        row.extend([float(x) for x in t[:topo_dim]])
        if len(row) < topo_dim:
            row += [0.0] * (topo_dim - len(row))
        # operon
        if operon_matrix is not None:
            if i < len(operon_matrix):
                row.extend([float(x) for x in operon_matrix[i]])
            else:
                row.extend([0.0] * operon_dim)
        # phylo
        if phylo_matrix is not None:
            if i < len(phylo_matrix):
                row.extend([float(x) for x in phylo_matrix[i]])
            else:
                row.extend([0.0] * phylo_dim)
        out.append(row)
    return out


def feature_names(
    include_operon: bool = True,
    include_phylo: bool = True,
    phylo_dim: int = 3,
) -> List[str]:
    names = ["degree_norm", "pagerank"]
    if include_operon:
        names.extend(["in_operon", "operon_neighbor_count", "operon_size"])
    if include_phylo:
        if phylo_dim == 3:
            names.extend(["phylo_conservation", "phylo_entropy", "phylo_count"])
        else:
            names.extend([f"phylo_genome_{i}" for i in range(phylo_dim)])
    return names
