# Architecture — Genome-context GNN for Essential Gene Prediction

## Overview

Predict bacterial gene essentiality (binary label per gene: essential vs non-essential) using a Graph Neural Network over a gene functional-association network. The organism is *Escherichia coli* K-12 (MG1655), a canonical DEG/STRING organism.

```
NCBI GFF3 ──► operon features ──┐
OrthoDB/eggNOG ──► phylogenetic profiles ──┤
STRING links ──► graph + topology features ─┼──► GNN node classification ──► essentiality score
DEG labels ──► ground truth ────────────────┘
```

## Components

### 1. Data Pipeline (`data_pipeline/`)
- `parse_string.py` — Parse `511145.protein.links.v12.0.txt.gz` (STRING v12.0, taxon 511145, confidence >=700). Produces undirected graph edgelist. Handles `.gz`/plain, comment lines (`#`), multiple header variants (`protein1/protein2/combined_score`), whitespace/comma delimiters, float score strings, self-loop & duplicate deduplication, and strict `confidence_threshold` validation (0-1000).
- `parse_deg.py` — Parse DEG gene lists (e.g. `DEG10_essential_genes_Ecoli.txt`) mapping locus_tag / gene name to binary label. Handles `.gz`/plain, header variants, tab/comma/whitespace delimiters, single-column lists vs multi-column tables with essential-flag columns, comment lines, and `FileNotFoundError` on missing path.
- `parse_gff.py` — Parse NCBI RefSeq GFF3 (`NC_000913.3`) for gene coordinates + strand; derives operon-context features. Handles `.gz`/plain, comment/blank lines, CDS fallback when no `gene` rows, attribute parsing with URL-decoding and trailing-semicolon tolerance, and operon grouping by `max_intergenic` (default 300 bp).
- `parse_orthology.py` — Parse orthology table (STRING COG / eggNOG / OrthoDB export) into phylogenetic profile matrix (genes x reference genomes). Handles `.gz`/plain, wide-matrix vs long-form detection (including comma/tab delimiters and `present` column), comment lines, and token-exact header detection to avoid false positives on gene/genome IDs.
- `features.py` — Combine genome-context + topology features per node.
- `build_dataset.py` — CLI that joins all sources into a `torch_geometric.data.Data` object + train/val/test splits. Args: `--string-path`, `--deg-path`, `--gff-path`, `--orthology-table` etc.

### 2. Model (`src/`)
- `model.py` — 2-3 layer GCN (or GraphSAGE) node classifier. Input: N x F feature matrix, edge_index; Output: N logits.
- `data.py` — Helpers to load/build PyG Data, stratified gene-level splits with optional operon-aware grouping.
- `train.py` — Training loop (Adam, BCEWithLogitsLoss, early stopping on val AUPRC).
- `evaluate.py` — Metrics: AUROC, AUPRC, plus naive baselines (degree-only logistic regression, majority-class).

**Design choices:**
- Genes are the unit of split (never edges). Default 70/15/15 stratified random split; `--split-by-region` holds out contiguous genomic regions to reduce operon leakage.
- Graph is static STRING confidence-filtered network; features are node-level, labels are node-level → node classification task.

### 3. Backend (`backend/`)
- FastAPI app (`app.py`) with endpoints:
  - `GET /health` and `GET /ready` — readiness honestly reflects release gate state (uses lifespan handler, not deprecated on_event).
  - `GET /genes/{gene_id}` — prediction + explanation (feature contributions via gradient × input). Validates `gene_id` against pattern `^[A-Za-z0-9._\-]+$` (1-100 chars); invalid → 422, unknown → 404, not-released → 503 with `model_not_released` payload.
  - `GET /genes` — search/list with `?q=` (max 100 chars, control-char rejected) and `?limit=` (1-200, validated; 422 on violation).
  - Unhandled exceptions are converted to a clean 500 JSON payload; `HTTPException` statuses (401/404/422/503) are preserved with useful messages (no raw 500 crash on malformed input).
- **Release gate** (`release_gate.py`): Model artifacts only loaded if `MODEL_RELEASE_APPROVED=true` AND `APPROVED_ARTIFACT_REVISION` is set and points to an existing artifact. Otherwise all prediction endpoints return 503 with honest `model_not_released` payload. Health reflects this. Gate is fail-closed.
- **Auth stub** (`auth.py`): Bearer-token verifier reading a JSON service-account path from `FIREBASE_SERVICE_ACCOUNT_JSON` (or `FIREBASE_AUTH_EMULATOR`). If env var absent, dependency is no-op in dev but testable via mocked verifier.

### 4. Frontend (`frontend/`)
- React + Vite + TypeScript. Scientific dashboard:
  - Gene search box (by locus_tag / gene name) — accessible `<form role="search">` with associated `<label>`, `aria-label`, keyboard submit, and focus ring.
  - Score card: predicted essentiality probability + calibrated confidence. Includes `role="progressbar"` with `aria-valuenow` and improved contrast (`#b91c1c` for essential, `#0f766e` for non-essential on `#f1f5f9` track).
  - Explanation panel: which features drove prediction (top features by absolute contribution). Uses `role="list"`/`listitem` and hardened colour contrast.
  - Banner: `Model not yet released — predictions unavailable` when backend reports not-ready (`role="alert"` / `role="status"` with `aria-live="polite"`).
  - Loading/empty/error states with `role="status"` / `role="alert"` and `aria-live`; responsive layout (`flexWrap`, `minWidth: 0`, `maxWidth` with side padding) at narrow viewports; skip-to-content link.
  - Clean, modern, typography-forward layout (no generic boilerplate).

### 5. Tests (`tests/`)
Synthetic fixtures (10-50 genes) for: GNN forward shape, feature computations, split non-leakage, backend release-gate and auth. Edge-case suite (`test_edgecases.py`) additionally covers real-format quirks: comment/header variants, `.gz` inputs, duplicate/self-loop handling, wide vs long orthology detection, and backend validation (422 on bad `limit`/`q`/`gene_id`, 404/503 paths).

## Real-run Procedure (Kaggle / Modal)

```bash
# 1. Download real sources (outside sandbox)
curl -o 511145.protein.links.v12.0.txt.gz https://stringdb-downloads.org/download/protein.links.v12.0/511145.protein.links.v12.0.txt.gz
# DEG: download from http://origin.tubic.org/deg/public/index.php -> organism E. coli K-12
# GFF: https://www.ncbi.nlm.nih.gov/datasets/genome/GCF_000005845.2/ or NC_000913.3 GenBank
# Orthology: OrthoDB v12 or eggNOG mapper output

# 2. Build dataset
python -m data_pipeline.build_dataset \
  --string-path data/511145.protein.links.v12.0.txt.gz \
  --deg-path data/deg_e_coli.txt \
  --gff-path data/NC_000913.3.gff \
  --orthology-table data/orthology.tsv \
  --output data/pyg_dataset.pt

# 3. Train
python -m src.train --data data/pyg_dataset.pt --out artifacts/model.pt --epochs 100

# 4. Evaluate
python -m src.evaluate --data data/pyg_dataset.pt --model artifacts/model.pt
```

## References
- Jeong et al. 2001, *Nature* 411:41 — "Lethality and centrality in protein networks"
- STRING: Szklarczyk et al. 2023, *Nucleic Acids Res* 51:D638
- DEG: Zhang et al. 2004, *Nucleic Acids Res* 32:D271; http://origin.tubic.org/deg/
- PEC: Hashimoto et al. 2005; Keio collection: Baba et al. 2006, *Mol Syst Biol*
