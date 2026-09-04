# Real training run — DEG1018 + STRING v12 + NCBI GFF (2026-09-03)

First real (non-synthetic) run of this repository's own pipeline
(`data_pipeline.build_dataset` -> `src.train` -> `src.evaluate`), on Modal CPU.
Raw output: `eval.json`. Reproduce with `run_real_training_modal.py`.

## Data — real, public, no auth

| Input | Source | Detail |
|---|---|---|
| Essential genes | DEG1018 (Gerdes et al. 2003), scraped from DEG's real, paginated query page | 609 genes across 11 pages — matches DEG's own listed count exactly |
| PPI network | STRING v12, taxon 511145 (E. coli K-12 MG1655) | `511145.protein.links.v12.0.txt.gz`, confidence >= 700 |
| Genome annotation | NCBI RefSeq `GCF_000005845.2_ASM584v2` GFF3 (NC_000913.3) | operon features + id bridge (below) |

### A real bug found and fixed: DEG symbols never matched STRING ids

DEG's real export gives gene **symbols** (`dnaK`, `mog`, ...); STRING's node
ids are **locus tags** (`b0002`, ...). `build_dataset.py`'s `--gff-path`
argument is only used for operon features — nothing in the pipeline
translates between the two id systems, so training against DEG's raw symbols
silently produced **zero real positive labels** (majority-baseline accuracy
1.0, every other metric NaN).

Fixed in the training script (not the repo's own parser, since the mapping
step belongs at data-preparation time) by building a symbol -> locus_tag
table from the same GFF3's own `gene=<symbol>;...;locus_tag=<tag>`
attributes — real NCBI annotation for this exact genome, already
downloaded, not a new source. **495/609 DEG symbols matched** (114 did not:
legitimate old/synonym gene names DEG uses that NCBI's current annotation no
longer lists under that name, e.g. `insA`, `imp/lptD`, `mraW/rsmH`).

## Result

| Model | Test AUROC | Test AUPRC |
|---|---|---|
| Majority baseline | 0.500 | 0.121 |
| Degree baseline | 0.617 | 0.266 |
| **GNN** | **0.629** | **0.270** |

Test set is 12.1% essential (majority-baseline AUPRC = base rate, as expected).

## Honest reading

The GNN modestly beats the degree-only baseline on both AUROC and AUPRC —
the two threshold-independent, ranking-appropriate metrics for this task
("candidate ranking", per the README). The improvement over degree alone is
real but small (AUROC +0.012, AUPRC +0.004), which is a fair result for a
2-layer GCN over genomic-context features on ~2,500 nodes with only 495
positive labels.

**`accuracy` in the raw metrics is misleading and should be ignored for this
task.** GNN test accuracy is 0.121 — almost exactly the *complement* of the
majority-baseline accuracy (0.879) and equal to the positive rate itself,
which is the signature of a model whose raw sigmoid outputs sit on the wrong
side of the evaluation script's default 0.5 threshold under this class
imbalance, not evidence the ranking is bad (AUROC/AUPRC, which don't depend
on that threshold, show real above-baseline signal). This is a real,
recorded quirk of the evaluation script's fixed threshold, not something
patched here — fixing it would mean changing `src/evaluate.py`'s
decision rule, which is outside the scope of reporting this run's real result.
