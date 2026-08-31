"""Parse DEG essentiality labels.

Real source: http://origin.tubic.org/deg/public/index.php
Download per-organism gene lists; map locus_tag / gene name to binary label.

Expected input formats (flexible):
 - TSV/CSV with columns containing locus_tag, gene, or protein id and maybe essential flag
 - Simple newline-separated list of essential gene ids (one per line)
 - Handles header detection; case-insensitive id matching.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Dict, List, Set


def _normalize_id(gid: str) -> str:
    gid = gid.strip()
    # strip STRING prefix if present
    if "." in gid and gid.split(".")[0].isdigit():
        gid = gid.split(".", 1)[1]
    return gid.lower()


def _open_deg_maybe_gz(path: Path) -> str:
    import gzip
    fname = str(path)
    if fname.endswith(".gz") or "".join(path.suffixes).endswith(".gz"):
        with gzip.open(path, "rt", errors="ignore") as fh:
            return fh.read()
    return path.read_text(errors="ignore")


def parse_deg(
    deg_path: str | Path,
    all_gene_ids: List[str] | None = None,
) -> Dict[str, int]:
    """Parse DEG file into {gene_id_normalized: 1} for essentials.

    Handles real DEG quirks:
      - Plain or .gz compressed
      - Header variants: gene/locus/locus_tag/protein/gene name with varying capitalisation
      - Columns delimited by tab, comma, or whitespace
      - Single-column list or multi-column table with essential flag column
      - Comment lines starting with '#'
      - Blank lines and surrounding whitespace
      - STRING-prefixed ids (511145.b0002)

    If all_gene_ids provided, returns dict covering all genes with 0/1 labels.
    Otherwise returns dict only for essentials (caller must map to full set).
    """
    path = Path(deg_path)
    if not path.exists():
        raise FileNotFoundError(f"DEG file not found: {path}")
    essentials: Set[str] = set()

    text = _open_deg_maybe_gz(path)
    lines = [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]

    if not lines:
        return {}

    # Try to detect header
    first = lines[0].lower()
    has_header = any(k in first for k in ["gene", "locus", "protein", "deg", "essential", "name", "id"])
    # Heuristic: if first line contains non-gene-like tokens or header words, skip
    # But if file is single-column list without header, first line looks like a gene id
    # We'll treat as header only if it contains header keywords and not just a single gene id
    if has_header and ("\t" in lines[0] or "," in lines[0] or " " in lines[0]):
        # check if first line has multiple columns or header-like
        # If single token like "b0002" it won't have tab/comma -> not header
        data_lines = lines[1:]
        header_line = lines[0]
    else:
        # No header: need to check if first line is header-like single word that is not a gene id
        # We'll be conservative: if has_header and len parts ==1 but word is "gene" etc, treat as header
        if has_header and len(lines[0].split()) == 1 and first in ("gene", "genes", "locus_tag", "id"):
            data_lines = lines[1:]
        else:
            data_lines = lines
            has_header = False

    # Determine delimiter
    delimiter = "\t" if "\t" in (data_lines[0] if data_lines else "") else ("," if "," in (data_lines[0] if data_lines else "") else None)

    for line in data_lines:
        if not line or line.startswith("#"):
            continue
        if delimiter:
            parts = [p.strip() for p in line.split(delimiter) if p.strip()]
        else:
            parts = re.split(r"\s+", line.strip())
            parts = [p for p in parts if p]
        if not parts:
            continue
        # First column is gene id; if there are multiple columns try to find locus_tag column
        # For TSV with header we already skipped header; first col is gene id
        # Also support 2-col where second col is essential flag (1/0) - if flag is 0 skip
        gid = parts[0]
        if len(parts) >= 2:
            # check if last col looks like essential flag
            last = parts[-1].lower()
            if last in ("0", "1", "essential", "non-essential", "non_essential", "nonessential"):
                if last in ("0", "non-essential", "non_essential", "nonessential"):
                    continue  # non-essential entry, don't add
                # else essential
        # skip empty or header remnants
        if gid.lower() in ("gene", "locus_tag", "protein", "id"):
            continue
        essentials.add(_normalize_id(gid))

    if all_gene_ids is None:
        return {e: 1 for e in essentials}

    # Map to full gene set
    result: Dict[str, int] = {}
    for g in all_gene_ids:
        key = _normalize_id(g)
        # also check original case-insensitive
        result[g] = 1 if key in essentials or _normalize_id(g) in essentials or g.lower() in essentials else 0
        # Also check if essentials contains b-number without lower issues
        # essentials already lowercased
    return result


def labels_to_array(gene_ids: List[str], label_dict: Dict[str, int]) -> List[int]:
    """Order labels according to gene_ids list."""
    norm = {_normalize_id(k): v for k, v in label_dict.items()}
    # label_dict may already have original ids as keys (from parse_deg with all_gene_ids)
    # Try direct then normalized
    out = []
    for g in gene_ids:
        if g in label_dict:
            out.append(int(label_dict[g]))
        elif _normalize_id(g) in norm:
            out.append(int(norm[_normalize_id(g)]))
        else:
            out.append(0)
    return out
