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
    fname = str(path)
    # Handle .gz, .txt.gz, .gff.gz etc — check suffix chain
    if fname.endswith(".gz") or "".join(path.suffixes).endswith(".gz"):
        return gzip.open(path, "rt")
    # Also handle case where path has .gz anywhere due to double suffix
    if path.suffix == ".gz":
        return gzip.open(path, "rt")
    return open(path, "r", errors="ignore")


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

    Handles real-world quirks:
      - .gz or plain text (see _open_maybe_gz)
      - Header variants: protein1/protein2/combined_score, protein1 protein2 score, etc.
      - Comment lines starting with '#'
      - Blank lines and extra whitespace
      - Duplicate undirected edges (canonicalised)
      - Score column may be float string ("900.0") — coerced via float then int

    Returns:
        nodes: sorted list of unique protein/gene ids (normalized)
        edges: list of (u, v) tuples with score >= threshold
        scores: corresponding combined_scores
    """
    if not isinstance(confidence_threshold, int) or not 0 <= confidence_threshold <= 1000:
        raise ValueError("confidence_threshold must be int in [0, 1000]")

    path = Path(string_path)
    if not path.exists():
        raise FileNotFoundError(f"STRING file not found: {path}")

    nodes_set: set[str] = set()
    edges: List[Tuple[str, str]] = []
    scores: List[int] = []

    with _open_maybe_gz(path) as fh:
        raw_lines = fh.readlines()

    if not raw_lines:
        return [], [], []

    # Find first non-empty, non-comment line to test for header
    data_start_idx = 0
    # Skip leading comment/blank lines when detecting header
    # Keep them skipped entirely
    filtered: List[str] = []
    header_detected = False
    header_idx = None
    for i, rl in enumerate(raw_lines):
        stripped = rl.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # First data or header line
        low = stripped.lower()
        # Header tokens: look for combination of protein identifiers and score keyword
        is_header = (
            ("protein" in low and "score" in low)
            or (low.startswith("protein1") and "protein2" in low)
            or low in ("protein1 protein2 combined_score", "protein1\tprotein2\tcombined_score")
        )
        # Also handle header like "protein1 protein2 combined_score" with any whitespace
        if not is_header and "protein1" in low:
            is_header = True
        if header_idx is None and is_header:
            header_detected = True
            header_idx = i
            # Don't add header to filtered
            continue
        # For data lines, add; for header line skip
        # But we already skipped header; data lines are added
        filtered.append(rl)
        if header_idx is not None and i == header_idx:
            # header already skipped; shouldn't happen
            pass

    # If no header was detected but first real line might still be header, check again
    # filtered now contains only non-comment lines excluding detected header
    # If we never detected header but raw_lines had a header-like first non-comment line, it was added — correct per above logic
    # Actually above loop skipped header only when detected; if not detected, first data line is included.
    # However we used raw_lines order; the loop above iterates in order and skips comments, but filtered loses comment/blank handling — that's fine.
    # To preserve original header detection for files without leading comments, we handle subtlety:
    # If header_detected is False, filtered already includes everything non-comment; no adjustment needed.

    for line in filtered:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # STRING is whitespace-separated (tabs/spaces); handle both
        parts = re.split(r"\s+", line)
        if len(parts) < 3:
            # Try comma-separated fallback
            parts_comma = [p.strip() for p in line.split(",") if p.strip()]
            if len(parts_comma) >= 3:
                parts = parts_comma
            else:
                continue
        p1, p2, score_s = parts[0], parts[1], parts[2]
        # score may be float-like "900.0"
        try:
            # Handle floats that represent ints
            score = int(float(score_s)) if "." in score_s else int(score_s)
        except ValueError:
            continue
        if score < confidence_threshold:
            continue
        n1 = _normalize_protein_id(p1)
        n2 = _normalize_protein_id(p2)
        if not n1 or not n2:
            continue
        if n1 == n2:
            continue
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
