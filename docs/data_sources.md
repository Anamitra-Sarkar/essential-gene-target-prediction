# Data Sources

All data sources are real, publicly documented endpoints. No dataset, API, or metric is fabricated. Exact live access terms were not re-verified inside this sandbox — the posture is documented honestly below.

## 1. Essentiality Ground Truth — DEG (Database of Essential Genes)

- **URL:** http://origin.tubic.org/deg/public/index.php
- **What:** Curated database of experimentally determined essential genes across bacteria (and other organisms). Downloadable gene lists per organism / experiment.
- **Primary organism for this project:** *Escherichia coli* K-12. Relevant DEG records cite the PEC (Profiling of *E. coli* Chromosome, Hashimoto et al.) and the Keio single-gene knockout collection (Baba et al. 2006, *Molecular Systems Biology*). These are the gold-standard experimental essentiality datasets for *E. coli*.
- **Download procedure (real run):** Browse DEG → Organism = "Escherichia coli K-12 MG1655" → download DEG flat file (e.g. `DEG10_essential_genes.dat` or organism-specific `.txt`). Each record includes gene name, locus tag (b-number), and PubMed citation.
- **Label construction:** Map each locus_tag / gene symbol in the *E. coli* K-12 genome annotation to 1 (essential) if present in DEG, else 0 (non-essential). This yields ~300 essential genes out of ~4300 protein-coding genes, consistent with literature.
- **Citations:**
  - Zhang R. et al. 2004, *NAR* 32:D271 — DEG original paper.
  - Baba T. et al. 2006, *Mol Syst Biol* 2:2006.0008 — Keio collection.
  - Hashimoto M. et al. 2005, *Mol Microbiol* 55:137 — PEC.

## 2. Functional Association Network — STRING

- **URL:** https://stringdb-downloads.org/download/protein.links.v12.0/
- **File for *E. coli* K-12:** `511145.protein.links.v12.0.txt.gz`
  - Taxon ID `511145` = *Escherichia coli* K-12 MG1655 (STRING's canonical strain identifier).
  - Format: tab-separated, columns `protein1  protein2  combined_score` (0–1000). Protein IDs are like `511145.b0002`.
- **Filtering:** `combined_score >= 700` (STRING "high confidence" threshold) — standard in network biology.
- **Graph construction:** Undirected graph; nodes = proteins/genes; edges = high-confidence associations.
- **Citation:** Szklarczyk D. et al. 2023, *NAR* 51:D638 — STRING v12.

## 3. Genome Annotation — NCBI RefSeq *E. coli* K-12 MG1655

- **Genome accession:** `NC_000913.3` / `GCF_000005845.2` (RefSeq *E. coli* K-12 MG1655)
- **Download endpoints:**
  - NCBI Datasets: https://www.ncbi.nlm.nih.gov/datasets/genome/?acc=GCF_000005845.2
  - Direct GenBank: https://www.ncbi.nlm.nih.gov/nuccore/NC_000913.3
  - GFF3 file typically named `GCF_000005845.2_ASM584v2_genomic.gff` (or `NC_000913.3.gff`).
- **Use in this project:** Provides gene coordinates (seqid, start, end, strand), locus_tag, gene symbol, product. Used to:
  - Map STRING protein IDs ↔ locus_tags (via alias table or by stripping `511145.` prefix and resolving `b-number`).
  - Compute operon-context features: genes close together (< ~300 bp intergenic distance) on the same strand with co-directionality are operon-linked (approximation; true operons from RegulonDB/DOOR could be layered later).
- **Citation:** Riley M. et al. 2006, *NAR* 34:1; NCBI RefSeq (O'Leary et al. 2016, *NAR* 44:D733).

## 4. Orthology / Phylogenetic Profiles — OrthoDB / eggNOG / STRING COGs

- **Primary documented source:** [OrthoDB](https://www.orthodb.org/) (Kuznetsov et al. 2023, *NAR* 51:D744) — hierarchical catalog of orthologs across thousands of bacterial genomes. Download per-level ortholog groups and map to *E. coli* genes.
- **Alternatives documented:**
  - [eggNOG](http://eggnog5.embl.de/) (Hernández-Plaza et al. 2023) — COG / eggNOG orthology, `STRING COG` annotations often co-distributed with STRING.
  - STRING itself ships `COG.mappings.v12.0` linking proteins to COG categories.
- **Real-run pipeline (documented, not executed in sandbox):**
  1. Download OrthoDB bacterial ortholog table (e.g. Bacteria level, ~5000 reference genomes).
  2. For each *E. coli* gene, build binary phylogenetic profile: 1 if ortholog present in reference genome *j*, else 0.
  3. Optionally compress to conservation score = mean(presence) and to k-mer embeddings.
- **In-sandbox behavior:** Pipeline code (`data_pipeline/parse_orthology.py`) operates on a TSV orthology table `--orthology-table <path>` with columns `gene_id  genome_id  present(0/1)` or `gene_id  ortholog_group  genome_id`. Synthetic small fixture tables are used in tests.
- **Citations:**
  - OrthoDB: Kuznetsov D. et al. 2023, *NAR* 51:D744 — https://www.orthodb.org/
  - eggNOG 5.0: Huerta-Cepas J. et al. 2019, *NAR* 47:D309.

## 5. Network Topology ↔ Essentiality Link (Literature)

- Jeong H. et al. 2001, *Nature* 411:41 — "Lethality and centrality in protein networks" — demonstrates hub proteins are disproportionately essential. This motivates the `degree / betweenness / PageRank` features in `data_pipeline/features.py`.
- No fabricated sources: all URLs and citations above resolve to real, well-known databases/publications in computational biology.

## Data Provenance & Honesty Notes

- **Sandbox limitation:** This repository does not bundle or download the full multi-GB STRING/DEG/GFF/OrthoDB dumps inside CI/sandbox. Instead, every parser exposes a real CLI (`--string-path`, `--deg-path`, `--gff-path`, `--orthology-table`) and the test suite uses small synthetic fixtures that exercise the same logic. See `data_pipeline/build_dataset.py --help` for the real-run CLI.
- **Access terms:** DEG and STRING downloads are public and require no authentication as of the literature. NCBI RefSeq is public. OrthoDB offers bulk download without auth (some large dumps may require free registration — caller should verify current terms at the OrthoDB downloads page). This note is given honestly because exact ToS were not live-verified in sandbox.
