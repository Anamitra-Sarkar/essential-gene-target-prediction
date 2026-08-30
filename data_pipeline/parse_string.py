"""Parse STRING protein.links file (e.g. 511145.protein.links.v12.0.txt.gz).

Real source: https://stringdb-downloads.org/download/protein.links.v12.0/
File: 511145.protein.links.v12.0.txt.gz  (taxon 511145 = E. coli K-12 MG1655)
Columns: protein1  protein2  combined_score  (0-1000)
"""
from __future__ import annotations

import gzip
import re
from pathlib import Path
from typing import Dict, List, Tuple


def _open_maybe_gz(path: str | Path):
    path = Path(path)
    if path.suffix == ".gz" or str(path).endswith(".gz"):
        return gzip.open(path, "rt")
    return open(path, "r")


def _normalize_protein_id(pid: str) -> str:
    """Strip STRING taxon prefix e.g. '511145.b0002' -> 'b0002'."""
    pid = pid.strip()
    if "." in pid:
        return pid.split(".", 1)[1]
    return pid


def parse_string_links(
    string_path: str | Path,
    confidence_threshold: int = 700,
) -> Tuple[List[str], List[Tuple[str, str]], List[int]]:
    """Parse STRING links file.

    Returns:
        nodes: sorted list of unique protein/gene ids (normalized)
        edges: list of (u, v) tuples with score >= threshold
        scores: corresponding combined_scores
    """
    nodes_set: set[str] = set()
    edges: List[Tuple[str, str]] = []
    scores: List[int] = []

    with _open_maybe_gz(string_path) as fh:
        header = fh.readline()
        # detect header
        has_header = "protein1" in header.lower() or "protein" in header.lower()
        lines = [header] if not has_header else []
        # if header was data line, include it
        # otherwise start from next lines
        for line in fh:
            lines.append(line)
        # if we consumed header as header, lines already excludes it; else included
        # Actually simpler: re-read logic above handles both
        # We already read first line; if it was header, skip it, else treat as data
        if has_header:
            data_lines = lines
        else:
            data_lines = [header] + lines

        for line in data_lines:
            line = line.strip()
            if not line:
                continue
            parts = re.split(r"\s+", line)
            if len(parts) < 3:
                continue
            p1, p2, score_s = parts[0], parts[1], parts[2]
            try:
                score = int(score_s)
            except ValueError:
                continue
            if score < confidence_threshold:
                continue
            n1 = _normalize_protein_id(p1)
            n2 = _normalize_protein_id(p2)
            if n1 == n2:
                continue
            # undirected: canonical order to deduplicate
            # keep original direction for now, deduplicate via set
            nodes_set.add(n1)
            nodes_set.add(n2)
            edges.append((n1, n2))
            scores.append(score)

    # deduplicate edges (undirected)
    seen: set[Tuple[str, str]] = set()
    dedup_edges: List[Tuple[str, str]] = []
    dedup_scores: List[int] = []
    for (u, v), s in zip(edges, scores):
        key = (u, v) if u < v else (v, u)
        if key in seen:
            continue
        seen.add(key)
        dedup_edges.append(key)
        dedup_scores.append(s)

    nodes = sorted(nodes_set)
    return nodes, dedup_edges, dedup_scores


def build_edge_index(
    nodes: List[str], edges: List[Tuple[str, str]]
) -> Tuple[Dict[str, int], List[Tuple[int, int]]]:
    """Map node ids to indices and build integer edge list (undirected, both dirs)."""
    idx = {n: i for i, n in enumerate(nodes)}
    edge_list: List[Tuple[int, int]] = []
    for u, v in edges:
        if u not in idx or v not in idx:
            continue
        iu, iv = idx[u], idx[v]
        edge_list.append((iu, iv))
        edge_list.append((iv, iu))
    return idx, edge_list
