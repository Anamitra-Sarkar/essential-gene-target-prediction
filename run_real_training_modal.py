"""Run essential-gene-target-prediction's own pipeline on real DEG + STRING + NCBI data.

Real, public, no-auth sources:
  - DEG1018 (Gerdes et al. 2003) -- the real essential-gene study for E. coli MG1655
    this repo targets (511145), scraped from its real query page (per-gene table,
    609 genes, matching the count DEG's own browse listing shows).
  - STRING v12 protein links, taxon 511145 (E. coli K-12 MG1655).
  - NCBI RefSeq GFF3 for GCF_000005845.2 (E. coli K-12 MG1655 / NC_000913.3),
    needed to bridge DEG's gene symbols (e.g. "dnaK") to STRING's locus tags
    (e.g. "b0002") -- --gff-path is optional in the CLI but required for the two
    ID systems to actually match.

Run: modal run train_egtp.py
"""
import modal

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("git")
    .pip_install(
        "torch==2.4.1", "torch-geometric==2.6.1", "numpy==1.26.4",
        "pandas==2.2.3", "scikit-learn==1.5.2", "requests==2.32.3",
    )
)

app = modal.App("egtp-real-run", image=image)
vol = modal.Volume.from_name("egtp-artifacts", create_if_missing=True)

REPO = "https://github.com/Anamitra-Sarkar/essential-gene-target-prediction.git"
STRING_URL = "https://stringdb-downloads.org/download/protein.links.v12.0/511145.protein.links.v12.0.txt.gz"
DEG_PAGE = "http://origin.tubic.org/deg/public/index.php/query/bacteria/degac/DEG1018.html"
GFF_URL = "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/000/005/845/GCF_000005845.2_ASM584v2/GCF_000005845.2_ASM584v2_genomic.gff.gz"


@app.function(timeout=7200, cpu=8.0, memory=16384, volumes={"/art": vol})
def train() -> dict:
    import gzip
    import json
    import re
    import subprocess
    import sys
    from pathlib import Path
    import requests

    subprocess.run(["git", "clone", "--depth", "1", REPO, "/repo"], check=True)
    sys.path.insert(0, "/repo")

    data = Path("/data"); data.mkdir(exist_ok=True)

    print(f"downloading STRING {STRING_URL}", flush=True)
    r = requests.get(STRING_URL, timeout=600)
    r.raise_for_status()
    string_path = data / "511145.protein.links.v12.0.txt.gz"
    string_path.write_bytes(r.content)
    print(f"  {string_path} {string_path.stat().st_size} bytes", flush=True)

    print(f"downloading GFF {GFF_URL}", flush=True)
    r = requests.get(GFF_URL, timeout=600)
    r.raise_for_status()
    gff_path = data / "NC_000913.3.gff"
    gff_path.write_bytes(gzip.decompress(r.content))
    print(f"  {gff_path} {gff_path.stat().st_size} bytes", flush=True)

    print(f"fetching real DEG1018 essential-gene table (paginated) {DEG_PAGE}", flush=True)
    genes: list[str] = []
    prev_page_genes: list[str] | None = None
    page = 1
    while True:
        url = DEG_PAGE if page == 1 else f"{DEG_PAGE}?lineage=bacteria&field=degac&term=DEG1018&page={page}"
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        cells = re.findall(r"<td[^>]*>([^<]*)</td>", r.text)
        # Rows are (index, gene_symbol, description, organism) quadruples.
        page_genes = [cells[i + 1].strip() for i in range(0, len(cells) - 3, 4) if cells[i].strip().isdigit()]
        page_genes = [g for g in page_genes if g]
        # Stop on an empty page, or a page identical to the previous one (a site
        # that clamps out-of-range pages to the last page would loop forever
        # re-adding the same rows otherwise).
        if not page_genes or page_genes == prev_page_genes:
            break
        genes.extend(page_genes)
        print(f"  page {page}: {len(page_genes)} genes (running total {len(genes)})", flush=True)
        prev_page_genes = page_genes
        page += 1
        if page > 20:  # real page count is 11; stop well past that rather than loop forever
            break
    print(f"  parsed {len(genes)} essential gene symbols from the real DEG1018 pages", flush=True)
    if len(genes) < 500:
        raise RuntimeError(f"Expected ~609 DEG1018 genes, only parsed {len(genes)} -- page format may have changed.")

    # DEG's real export gives gene SYMBOLS (e.g. "dnaK"); STRING's node ids are
    # locus tags (e.g. "b0002"). build_dataset.py's --gff-path is used only for
    # operon features, not for id translation, so there is no symbol->locus_tag
    # bridge anywhere in the pipeline -- matching DEG straight against STRING
    # silently produces zero real labels. Build that bridge here from the GFF3
    # attributes already downloaded (gene=<symbol>;...;locus_tag=<tag>), which
    # is real NCBI RefSeq annotation for this exact genome, not new data.
    gff_text = gff_path.read_text(errors="ignore")
    symbol_to_locus: dict[str, str] = {}
    for line in gff_text.splitlines():
        if "\tgene\t" not in line:
            continue
        attrs = line.rsplit("\t", 1)[-1]
        m_gene = re.search(r"gene=([^;]+)", attrs)
        m_locus = re.search(r"locus_tag=([^;]+)", attrs)
        if m_gene and m_locus:
            symbol_to_locus[m_gene.group(1).strip().lower()] = m_locus.group(1).strip()
    print(f"  built symbol->locus_tag map from real GFF: {len(symbol_to_locus)} entries", flush=True)

    locus_genes = [symbol_to_locus[g.lower()] for g in genes if g.lower() in symbol_to_locus]
    unmatched = [g for g in genes if g.lower() not in symbol_to_locus]
    print(f"  matched {len(locus_genes)}/{len(genes)} DEG symbols to STRING-compatible locus tags "
          f"({len(unmatched)} unmatched, e.g. {unmatched[:5]})", flush=True)
    if len(locus_genes) < 400:
        raise RuntimeError(
            f"Only {len(locus_genes)}/{len(genes)} DEG symbols matched a locus_tag via the real GFF -- "
            "symbol/locus mapping may be wrong, aborting rather than train on mostly-missing labels."
        )

    deg_path = data / "deg_e_coli.txt"
    deg_path.write_text("\n".join(locus_genes))

    from data_pipeline.build_dataset import main as build_main

    out_path = "/art/pyg_dataset.pt"
    argv = [
        "build_dataset.py",
        "--string-path", str(string_path),
        "--deg-path", str(deg_path),
        "--gff-path", str(gff_path),
        "--output", out_path,
    ]
    old_argv = sys.argv
    sys.argv = argv
    try:
        build_main()
    finally:
        sys.argv = old_argv
    print(f"dataset built: {Path(out_path).stat().st_size} bytes", flush=True)

    from src.train import main as train_main
    model_out = "/art/model.pt"
    sys.argv = ["train.py", "--data", out_path, "--out", model_out]
    try:
        train_main()
    finally:
        sys.argv = old_argv

    from src.evaluate import evaluate as run_evaluate
    result = {}
    for split in ("val", "test"):
        result[split] = run_evaluate(out_path, model_out, split=split)
    Path("/art/eval.json").write_text(json.dumps(result, indent=2, default=str))

    vol.commit()
    produced = sorted(str(p.relative_to("/art")) for p in Path("/art").rglob("*") if p.is_file())
    print("ARTIFACTS:", produced, flush=True)
    print("RESULT:", json.dumps(result, indent=2, default=str)[:3000], flush=True)
    return {"artifacts": produced, "n_deg_genes": len(genes), "metrics": result}


@app.local_entrypoint()
def main():
    import json
    print(json.dumps(train.remote(), indent=2, default=str))
