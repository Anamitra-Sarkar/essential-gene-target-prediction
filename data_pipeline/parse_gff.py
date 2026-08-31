"""Parse GFF3 genome annotation for operon-context features.

Real source: NCBI RefSeq E. coli K-12 MG1655
  GCF_000005845.2 / NC_000913.3
  https://www.ncbi.nlm.nih.gov/datasets/genome/GCF_000005845.2/
  or direct: https://www.ncbi.nlm.nih.gov/nuccore/NC_000913.3

We approximate operon membership via genomic proximity + co-directionality:
  genes on same strand with intergenic distance < threshold are considered operon-linked.

This follows real operon-prediction logic (e.g. DOOR, OperonDB) in simplified form.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Tuple


def parse_gff_attributes(attr_str: str) -> Dict[str, str]:
    """Parse GFF3 attribute column into dict.

    Handles trailing semicolons, URL-encoded values, and empty parts.
    """
    out: Dict[str, str] = {}
    # Strip trailing semicolon(s) and whitespace
    attr_str = attr_str.strip().rstrip(";")
    for part in attr_str.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        # URL-decode if needed (e.g. %2C)
        try:
            import urllib.parse as _up
            v = _up.unquote(v.strip())
        except Exception:
            v = v.strip()
        out[k.strip()] = v.strip()
    return out


def _open_gff_maybe_gz(path: Path):
    import gzip
    fname = str(path)
    if fname.endswith(".gz") or "".join(path.suffixes).endswith(".gz"):
        return gzip.open(path, "rt", errors="ignore")
    return open(path, "r", errors="ignore")


def parse_gff(
    gff_path: str | Path,
) -> List[Dict]:
    """Parse GFF3, return list of gene records.

    Handles real RefSeq quirks:
      - Plain or .gz compressed
      - Comment lines starting with '#'
      - Blank lines
      - Missing optional columns (rows with <9 cols skipped)
      - Attribute values with URL-encoded characters and trailing semicolons
      - locus_tag fallback chain: locus_tag -> Name -> ID (with gene- prefix stripping)

    Each record: {seqid, start, end, strand, locus_tag, gene, product, type}
    Only rows with type == 'gene' (or 'CDS' if no gene rows) are kept.
    """
    path = Path(gff_path)
    if not path.exists():
        raise FileNotFoundError(f"GFF file not found: {path}")
    records: List[Dict] = []
    cds_fallback: List[Dict] = []

    with _open_gff_maybe_gz(path) as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 9:
                # Try splitting on whitespace if not tab-delimited (defensive)
                if len(line.split()) >= 9:
                    parts = re.split(r"\t|\s+", line.strip(), maxsplit=8)
                    if len(parts) < 9:
                        continue
                else:
                    continue
            seqid, source, ftype, start_s, end_s, score, strand, phase, attrs_s = parts[:9]
            try:
                start = int(start_s)
                end = int(end_s)
            except ValueError:
                continue
            attrs = parse_gff_attributes(attrs_s)
            locus_tag = attrs.get("locus_tag") or attrs.get("Name") or attrs.get("ID") or ""
            # Clean locus_tag: take first if comma-separated
            if "," in locus_tag:
                locus_tag = locus_tag.split(",")[0]
            # Remove prefix like 'gene-b0002'
            if locus_tag.startswith("gene-"):
                locus_tag = locus_tag[5:]
            gene_name = attrs.get("gene") or attrs.get("Name") or ""
            rec = {
                "seqid": seqid,
                "start": start,
                "end": end,
                "strand": strand,
                "locus_tag": locus_tag,
                "gene": gene_name,
                "product": attrs.get("product", ""),
                "type": ftype,
            }
            if ftype == "gene":
                records.append(rec)
            elif ftype == "CDS":
                cds_fallback.append(rec)

    if not records and cds_fallback:
        records = cds_fallback

    # Sort by genomic coordinate
    records.sort(key=lambda r: (r["seqid"], r["start"]))
    return records


def compute_operon_features(
    gene_records: List[Dict],
    max_intergenic: int = 300,
) -> Dict[str, Dict[str, float]]:
    """Compute operon-context features per gene.

    Returns dict gene_id -> {operon_neighbor_count, in_operon (0/1), operon_size_proxy, strand_consistency}

    Logic:
     - Genes sorted by position; traverse and group consecutive genes on same strand
       with intergenic distance < max_intergenic into operon blocks.
     - For each gene, features describe its local operon context.
    """
    if not gene_records:
        return {}

    # Group into operon blocks
    blocks: List[List[int]] = []  # list of index groups
    current_block: List[int] = [0]
    for i in range(1, len(gene_records)):
        prev = gene_records[i - 1]
        cur = gene_records[i]
        # Must be same seqid and same strand and close enough
        same_seq = prev["seqid"] == cur["seqid"]
        same_strand = prev["strand"] == cur["strand"] and prev["strand"] in ("+", "-")
        intergenic = cur["start"] - prev["end"] - 1  # distance between genes
        if same_seq and same_strand and intergenic >= 0 and intergenic <= max_intergenic:
            current_block.append(i)
        else:
            blocks.append(current_block)
            current_block = [i]
    blocks.append(current_block)

    # Map index -> block size and position
    idx_to_block_size: Dict[int, int] = {}
    idx_to_block: Dict[int, List[int]] = {}
    for b in blocks:
        for idx in b:
            idx_to_block_size[idx] = len(b)
            idx_to_block[idx] = b

    features: Dict[str, Dict[str, float]] = {}
    for i, rec in enumerate(gene_records):
        gid = rec["locus_tag"] or rec["gene"] or f"gene_{i}"
        block = idx_to_block[i]
        block_size = idx_to_block_size[i]
        # neighbor count within operon (block_size -1)
        # in_operon = 1 if block_size >1 else 0
        # strand consistency = 1.0 if all in block same strand else 0 (by construction they are)
        # operon_size_proxy = block_size
        # Also compute distance to nearest neighbor in operon
        features[gid] = {
            "operon_neighbor_count": float(block_size - 1),
            "in_operon": 1.0 if block_size > 1 else 0.0,
            "operon_size": float(block_size),
        }
        # Also add locus_tag lower mapping for robustness
        features[gid.lower()] = features[gid]
        if rec["gene"]:
            features[rec["gene"]] = features[gid]
            features[rec["gene"].lower()] = features[gid]

    return features


def operon_features_for_gene_list(
    gene_ids: List[str],
    gff_records: List[Dict],
    max_intergenic: int = 300,
) -> List[List[float]]:
    """Return feature matrix (N x 3) aligned to gene_ids order.

    Columns: [in_operon, operon_neighbor_count, operon_size]
    Missing genes get zeros.
    """
    feat_map = compute_operon_features(gff_records, max_intergenic=max_intergenic)
    out: List[List[float]] = []
    for gid in gene_ids:
        f = feat_map.get(gid) or feat_map.get(gid.lower()) or None
        if f is None:
            out.append([0.0, 0.0, 1.0])  # singleton
        else:
            out.append([f["in_operon"], f["operon_neighbor_count"], f["operon_size"]])
    return out
