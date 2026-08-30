# Essential Gene / Antibacterial Target Prediction

Genome-context GNN for bacterial essential gene prediction and antibacterial
drug target candidate ranking, using real genomic-context features (gene
neighborhood conservation, phylogenetic profiles, operon structure) over a
gene-gene functional-association network.

*Organism:* *E. coli* K-12 MG1655 — DEG + STRING taxon 511145.

## Quickstart

```bash
pip install -r requirements.txt
pytest -q

# Build dataset from real sources (see docs/data_sources.md)
python -m data_pipeline.build_dataset \
  --string-path data/511145.protein.links.v12.0.txt.gz \
  --deg-path data/deg_e_coli.txt \
  --gff-path data/NC_000913.3.gff \
  --orthology-table data/orthology.tsv \
  --output data/pyg_dataset.pt

python -m src.train --data data/pyg_dataset.pt --out artifacts/model.pt
python -m src.evaluate --data data/pyg_dataset.pt --model artifacts/model.pt

# Backend (fail-closed release gate)
MODEL_RELEASE_APPROVED=true APPROVED_ARTIFACT_REVISION=rev1 MODEL_ARTIFACT_PATH=artifacts/model.pt uvicorn backend.app:app --reload

# Frontend
cd frontend && npm install && npm run dev
```

## Structure

- `data_pipeline/` — STRING / DEG / GFF / orthology parsers + feature builder
- `src/` — GCN/GraphSAGE model, training, evaluation vs degree/majority baselines
- `backend/` — FastAPI with fail-closed `MODEL_RELEASE_APPROVED` gate + Firebase auth stub
- `frontend/` — React+Vite+TS scientific dashboard
- `docs/` — `architecture.md`, `data_sources.md` (real citations, no fabricated sources)

## Data Sources

See `docs/data_sources.md` for real endpoints: DEG http://origin.tubic.org/deg/ , STRING https://stringdb-downloads.org/download/protein.links.v12.0/ , NCBI RefSeq NC_000913.3, OrthoDB/eggNOG. Network centrality–essentiality link: Jeong et al. 2001 *Nature* 411:41.
