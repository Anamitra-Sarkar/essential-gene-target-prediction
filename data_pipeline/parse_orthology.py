"""Parse orthology table for phylogenetic profile features.

Real sources documented:
 - OrthoDB https://www.orthodb.org/ (download bacterial ortholog groups)
 - eggNOG http://eggnog5.embl.de/
 - STRING COG mappings

Expected TSV format (flexible, handles multiple real export styles):
  Option A (binary matrix): gene_id <tab> genome_id <tab> present(0/1)
  Option B (long form): gene_id <tab> ortholog_group <tab> genome_id
    -> presence inferred as 1 for listed rows
  Option C (wide matrix): header gene_id + genome columns, rows are genes, values 0/1

All produce a phylogenetic profile matrix: genes x reference genomes.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple
import re


def _open_orth_maybe_gz(path: Path) -> str:
    import gzip
    fname = str(path)
    if fname.endswith(".gz") or "".join(path.suffixes).endswith(".gz"):
        with gzip.open(path, "rt", errors="ignore") as fh:
            return fh.read()
    return path.read_text(errors="ignore")


def parse_orthology_table(
    orthology_path: str | Path,
) -> Tuple[List[str], List[str], List[List[int]]]:
    """Parse orthology TSV into (gene_ids, genome_ids, profile_matrix).

    Handles real OrthoDB/eggNOG quirks:
      - Plain or .gz compressed
      - Comment lines starting with '#'
      - Header variants and multiple format flavours (wide matrix, binary long, pair list)
      - Tab, comma, or whitespace delimiters
      - Missing optional columns and blank lines
      - STRING-prefixed gene ids

    profile_matrix is list of lists, shape (n_genes x n_genomes), values 0/1.
    Gene_ids and genome_ids are sorted.
    """
    path = Path(orthology_path)
    if not path.exists():
        raise FileNotFoundError(f"Orthology file not found: {path}")
    text = _open_orth_maybe_gz(path)
    lines = [l.rstrip("\n") for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]
    if not lines:
        return [], [], []

    # Detect format
    header = lines[0]
    header_parts = re.split(r"\t|,", header)
    header_parts = [p.strip() for p in header_parts]

    # Heuristic: wide matrix if header has >=3 columns and first col looks like gene id header
    # Must NOT be a long-form header with 'present' column
    is_long_header_with_present = "present" in header.lower()
    is_wide = (
        len(header_parts) >= 3
        and not is_long_header_with_present
        and any(h.lower() in ("gene", "gene_id", "locus_tag", "protein", "id") for h in header_parts)
    )

    if is_wide:
        genome_ids = header_parts[1:]
        gene_ids: List[str] = []
        matrix: List[List[int]] = []
        for line in lines[1:]:
            parts = re.split(r"\t|,", line)
            parts = [p.strip() for p in parts]
            if not parts or not parts[0]:
                continue
            gene_ids.append(parts[0])
            row = []
            for v in parts[1:]:
                try:
                    row.append(1 if int(float(v)) != 0 else 0)
                except ValueError:
                    row.append(0)
            # pad/truncate to genome count
            if len(row) < len(genome_ids):
                row += [0] * (len(genome_ids) - len(row))
            elif len(row) > len(genome_ids):
                row = row[: len(genome_ids)]
            matrix.append(row)
        return gene_ids, genome_ids, matrix

    # Long form: need to collect unique genes and genomes
    # Try to infer columns: if 3 columns and last col is 0/1 -> binary matrix
    # if 3 columns and last col is genome-like -> group form
    # if 2 columns -> gene-genome pair -> presence=1
    gene_set: set[str] = set()
    genome_set: set[str] = set()
    entries: List[Tuple[str, str, int]] = []  # gene, genome, present

    # Determine if first line is header for long form (token-exact, not substring inside gene/genome IDs)
    header_tokens_lower = [t.lower() for t in re.split(r"\t|,|\s+", header.strip()) if t.strip()]
    has_long_header = any(
        tok in ("gene", "gene_id", "locus_tag", "protein", "id", "ortholog", "ortholog_group", "ortholog_group_id", "genome", "genome_id", "species", "present", "group")
        for tok in header_tokens_lower
    )
    # Check: if header looks like header and second line has different pattern, skip header
    data_start = 1 if has_long_header and len(header_parts) <= 3 else 0
    # But if has_long_header is true but it's wide, we already returned; so this is long

    # If we think header is present but we mis-detected, verify second line
    if data_start == 1 and len(lines) > 1:
        # If header tokens are gene-like (e.g. b0002) then don't skip
        # Check if header first token looks like a gene id (b####)
        if re.match(r"^b\d+$", header_parts[0], re.IGNORECASE) or re.match(r"^\d+\.", header_parts[0]):
            data_start = 0

    for line in lines[data_start:]:
        parts = re.split(r"\t|,|\s+", line.strip())
        parts = [p for p in parts if p]
        if not parts:
            continue
        if len(parts) == 2:
            g, genome = parts[0], parts[1]
            gene_set.add(g)
            genome_set.add(genome)
            entries.append((g, genome, 1))
        elif len(parts) >= 3:
            # Check if last part is 0/1
            last = parts[-1]
            if last in ("0", "1", "0.0", "1.0"):
                # binary matrix: gene, genome, present
                # Could also be gene, group, genome — but if last is 0/1 it's binary
                g, genome = parts[0], parts[1]
                present = int(float(last))
                gene_set.add(g)
                genome_set.add(genome)
                entries.append((g, genome, present))
            else:
                # Assume gene, ortholog_group, genome  (or gene, genome, group)
                # Take gene = parts[0], genome = parts[-1]
                g, genome = parts[0], parts[-1]
                gene_set.add(g)
                genome_set.add(genome)
                entries.append((g, genome, 1))
        elif len(parts) == 1:
            gene_set.add(parts[0])

    genome_ids_sorted = sorted(genome_set)
    gene_ids_sorted = sorted(gene_set)
    if not genome_ids_sorted:
        return gene_ids_sorted, [], [[] for _ in gene_ids_sorted]

    genome_idx = {g: i for i, g in enumerate(genome_ids_sorted)}
    gene_idx = {g: i for i, g in enumerate(gene_ids_sorted)}
    matrix2: List[List[int]] = [[0] * len(genome_ids_sorted) for _ in gene_ids_sorted]
    for g, genome, present in entries:
        if g in gene_idx and genome in genome_idx:
            matrix2[gene_idx[g]][genome_idx[genome]] = present

    return gene_ids_sorted, genome_ids_sorted, matrix2


def phylogenetic_features(
    gene_ids: List[str],
    profile_gene_ids: List[str],
    genome_ids: List[str],
    matrix: List[List[int]],
) -> List[List[float]]:
    """Compute phylogenetic profile features aligned to gene_ids order.

    Features per gene:
      - conservation_score: mean(presence) across genomes
      - profile_entropy: binary entropy of profile
      - num_genomes_present: count
    Optionally the full binary profile can be used as features, but we compress
    to 3 scalar features for tractability (full profile available if needed).

    Returns N x 3 matrix.
    """
    import math

    if not genome_ids or not matrix:
        return [[0.0, 0.0, 0.0] for _ in gene_ids]

    # Map profile gene -> row
    pg_index = {g: i for i, g in enumerate(profile_gene_ids)}
    # Also lower-case map
    pg_lower = {g.lower(): i for i, g in enumerate(profile_gene_ids)}

    n_genomes = len(genome_ids)
    out: List[List[float]] = []
    for gid in gene_ids:
        idx = pg_index.get(gid)
        if idx is None:
            idx = pg_lower.get(gid.lower())
        if idx is None:
            # Try stripping STRING prefix
            stripped = gid.split(".", 1)[-1] if "." in gid else gid
            idx = pg_index.get(stripped) or pg_lower.get(stripped.lower())
        if idx is None:
            out.append([0.0, 0.0, 0.0])
            continue
        row = matrix[idx]
        mean_presence = sum(row) / n_genomes if n_genomes else 0.0
        count = sum(row)
        # binary entropy: -p log p - (1-p) log(1-p)
        p = mean_presence
        if p <= 0 or p >= 1:
            entropy = 0.0
        else:
            entropy = -(p * math.log2(p) + (1 - p) * math.log2(1 - p))
        out.append([float(mean_presence), float(entropy), float(count)])
    return out


def full_profile_matrix_aligned(
    gene_ids: List[str],
    profile_gene_ids: List[str],
    genome_ids: List[str],
    matrix: List[List[int]],
) -> List[List[int]]:
    """Return full binary profile matrix aligned to gene_ids (N x G). Missing -> zeros."""
    pg_index = {g: i for i, g in enumerate(profile_gene_ids)}
    pg_lower = {g.lower(): i for i, g in enumerate(profile_gene_ids)}
    n_genomes = len(genome_ids)
    out: List[List[int]] = []
    for gid in gene_ids:
        idx = pg_index.get(gid) or pg_lower.get(gid.lower())
        if idx is None:
            stripped = gid.split(".", 1)[-1] if "." in gid else gid
            idx = pg_index.get(stripped) or pg_lower.get(stripped.lower() if stripped else "")
        if idx is None:
            out.append([0] * n_genomes)
        else:
            out.append(list(matrix[idx]))
    return out
