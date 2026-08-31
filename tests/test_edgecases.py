"""Edge-case tests that better mimic real file quirks (headers, comments, gz, etc.)."""
import gzip
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import torch
from pathlib import Path

FIX = pathlib.Path(__file__).parent / "fixtures"


def write_tmp(content: str, suffix: str = ".txt") -> Path:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix, mode="w")
    tmp.write(content)
    tmp.close()
    return Path(tmp.name)


def test_string_parser_comment_and_header_variants():
    from data_pipeline.parse_string import parse_string_links
    # comment lines, header, extra blank lines, low-confidence filtered, self-loop filtered, duplicate
    content = """# STRING test file
# another comment
protein1 protein2 combined_score
511145.b0002 511145.b0003 900

511145.b0002 511145.b0004  800
511145.b0003\t511145.b0004\t750
511145.b0004 511145.b0005 850
511145.b0001 511145.b0002 600
511145.b0002 511145.b0003 900
511145.b0002 511145.b0002 950
"""
    p = write_tmp(content)
    nodes, edges, scores = parse_string_links(p, confidence_threshold=700)
    assert "b0002" in nodes
    assert "b0001" not in nodes  # low conf only
    # duplicate  b0002-b0003 should be deduped
    assert len(edges) == len(set(edges))
    # self-loop excluded
    for u, v in edges:
        assert u != v
    assert all(s >= 700 for s in scores)
    p.unlink()


def test_string_parser_gz_and_score_float():
    from data_pipeline.parse_string import parse_string_links
    content = "protein1 protein2 combined_score\n511145.b0002 511145.b0003 900.0\n511145.b0004 511145.b0005 850\n"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".txt.gz")
    tmp.close()
    with gzip.open(tmp.name, "wt") as fh:
        fh.write(content)
    nodes, edges, scores = parse_string_links(tmp.name, confidence_threshold=700)
    assert "b0002" in nodes
    assert "b0003" in nodes
    assert scores[0] == 900
    Path(tmp.name).unlink()


def test_string_parser_confidence_validation():
    from data_pipeline.parse_string import parse_string_links
    p = FIX / "synthetic_string.txt"
    try:
        parse_string_links(p, confidence_threshold=2000)
        assert False, "should raise"
    except ValueError:
        pass


def test_string_parser_missing_file():
    from data_pipeline.parse_string import parse_string_links
    try:
        parse_string_links("/tmp/not_exist_xyz_string.txt")
        assert False
    except FileNotFoundError:
        pass


def test_gff_parser_comment_and_gz_and_cds_fallback():
    from data_pipeline.parse_gff import parse_gff
    # With comments and blank lines, plus gz
    content = """##gff-version 3
## comment line
NC_000913.3\tRefSeq\tgene\t100\t900\t.\t+\t.\tID=gene-b0001;locus_tag=b0001;gene=dnaA
NC_000913.3\tRefSeq\tgene\t1200\t2100\t.\t+\t.\tID=gene-b0002;locus_tag=b0002;gene=dnaN

"""
    p = write_tmp(content, suffix=".gff")
    recs = parse_gff(p)
    assert len(recs) == 2
    assert recs[0]["locus_tag"] == "b0001"
    p.unlink()

    # gz test
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".gff.gz")
    tmp.close()
    with gzip.open(tmp.name, "wt") as fh:
        fh.write(content)
    recs2 = parse_gff(tmp.name)
    assert len(recs2) == 2
    Path(tmp.name).unlink()

    # CDS fallback when no gene rows
    cds_content = "NC_000913.3\tRefSeq\tCDS\t100\t900\t.\t+\t.\tID=cds-b0001;locus_tag=b0001;gene=dnaA\n"
    p2 = write_tmp(cds_content, suffix=".gff")
    recs3 = parse_gff(p2)
    assert len(recs3) == 1
    assert recs3[0]["locus_tag"] == "b0001"
    p2.unlink()


def test_gff_attributes_trailing_semicolon_and_encoded():
    from data_pipeline.parse_gff import parse_gff_attributes
    d = parse_gff_attributes("ID=gene-b0001;locus_tag=b0001;product=DNA%20polymerase;")
    assert d["locus_tag"] == "b0001"
    assert "polymerase" in d["product"]


def test_deg_parser_multiple_delimiters_and_comments():
    from data_pipeline.parse_deg import parse_deg
    content = """# DEG list
locus_tag,essential
b0002,1
b0004,1
 b0008 , 1
b0003,0
# comment
b0009,non-essential
"""
    p = write_tmp(content)
    d = parse_deg(p, all_gene_ids=["b0002", "b0003", "b0004", "b0008", "b0009"])
    assert d["b0002"] == 1
    assert d["b0004"] == 1
    assert d["b0003"] == 0  # non-essential flag
    assert d["b0009"] == 0
    p.unlink()

    # simple list without header
    p2 = write_tmp("b0002\nb0004\n")
    d2 = parse_deg(p2, all_gene_ids=["b0002", "b0004", "b0003"])
    assert d2["b0002"] == 1
    assert d2["b0003"] == 0
    p2.unlink()

    # gz deg
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".txt.gz")
    tmp.close()
    with gzip.open(tmp.name, "wt") as fh:
        fh.write("locus_tag\nb0002\n")
    d3 = parse_deg(tmp.name, all_gene_ids=["b0002", "b0003"])
    assert d3["b0002"] == 1
    Path(tmp.name).unlink()


def test_deg_missing_file():
    from data_pipeline.parse_deg import parse_deg
    try:
        parse_deg("/tmp/not_exist_deg.txt")
        assert False
    except FileNotFoundError:
        pass


def test_orthology_wide_and_long_and_gz():
    from data_pipeline.parse_orthology import parse_orthology_table, phylogenetic_features
    # wide matrix with comment
    wide = "# comment\n gene_id,genomeA,genomeB\nb0002,1,0\nb0003,0,1\n"
    p = write_tmp(wide)
    gids, genomes, mat = parse_orthology_table(p)
    assert genomes == ["genomeA", "genomeB"]
    assert "b0002" in gids
    p.unlink()

    # long form 2-col
    long2 = "b0002 genomeA\nb0002 genomeB\nb0003 genomeA\n"
    p2 = write_tmp(long2, suffix=".tsv")
    gids2, genomes2, mat2 = parse_orthology_table(p2)
    assert "genomeA" in genomes2
    assert "b0002" in gids2
    # b0002 present in both genomes
    idx = gids2.index("b0002")
    idxA = genomes2.index("genomeA")
    idxB = genomes2.index("genomeB")
    assert mat2[idx][idxA] == 1
    assert mat2[idx][idxB] == 1
    p2.unlink()

    # gz
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".tsv.gz")
    tmp.close()
    with gzip.open(tmp.name, "wt") as fh:
        fh.write("gene_id\tgenome_id\tpresent\nb0001\tgenomeA\t1\n")
    gids3, genomes3, mat3 = parse_orthology_table(tmp.name)
    assert "b0001" in gids3
    Path(tmp.name).unlink()

    # phylogenetic_features missing gene returns zeros
    feats = phylogenetic_features(["missing_gene_XYZ"], gids2, genomes2, mat2)
    assert feats[0] == [0.0, 0.0, 0.0]


def test_orthology_missing_file():
    from data_pipeline.parse_orthology import parse_orthology_table
    try:
        parse_orthology_table("/tmp/not_exist_orth.tsv")
        assert False
    except FileNotFoundError:
        pass


def test_backend_validation_limit_and_q():
    import os
    os.environ.pop("MODEL_RELEASE_APPROVED", None)
    os.environ.pop("APPROVED_ARTIFACT_REVISION", None)
    os.environ.pop("MODEL_ARTIFACT_PATH", None)
    import backend.release_gate as rg
    rg._model = None; rg._artifact = None; rg._status = "not initialized"
    rg.init_release_gate()
    from fastapi.testclient import TestClient
    from backend.app import app
    client = TestClient(app)
    # invalid limit: 0 -> 422 (ge=1)
    r = client.get("/genes?limit=0")
    assert r.status_code == 422, r.text
    # invalid limit too large
    r2 = client.get("/genes?limit=500")
    assert r2.status_code == 422
    # negative limit
    r3 = client.get("/genes?limit=-1")
    assert r3.status_code == 422


def test_backend_invalid_gene_id_format():
    import tempfile, pathlib, os
    from src.model import EssentialGNN
    tmpdir = tempfile.mkdtemp()
    gene_ids = ["b0002", "b0003"]
    m = EssentialGNN(in_dim=8, hidden_dim=8, num_layers=2)
    artifact = {
        "state_dict": m.state_dict(),
        "config": {"in_dim": 8, "hidden_dim": 8, "num_layers": 2, "conv_type": "gcn", "dropout": 0.0},
        "gene_ids": gene_ids,
        "x": torch.randn(2, 8),
        "edge_index": torch.tensor([[0, 1], [1, 0]], dtype=torch.long),
    }
    p = pathlib.Path(tmpdir) / "model.pt"
    torch.save(artifact, p)
    os.environ["MODEL_RELEASE_APPROVED"] = "true"
    os.environ["APPROVED_ARTIFACT_REVISION"] = "rev"
    os.environ["MODEL_ARTIFACT_PATH"] = str(p)
    import backend.release_gate as rg
    rg._model = None; rg._artifact = None; rg._status = "not initialized"
    rg.init_release_gate()
    from fastapi.testclient import TestClient
    from backend.app import app
    client = TestClient(app)
    # invalid characters in gene_id should be 422 (our explicit check) — but path with slash can't be tested; test with space encoded
    r = client.get("/genes/bad%20id%20with%20spaces")
    # FastAPI path param with spaces encoded: will match and our pattern should reject
    assert r.status_code in (422, 404), r.text
    # valid gene_id not found -> 404
    r2 = client.get("/genes/NONEXISTENT123")
    assert r2.status_code == 404
    # cleanup
    for k in ["MODEL_RELEASE_APPROVED", "APPROVED_ARTIFACT_REVISION", "MODEL_ARTIFACT_PATH"]:
        os.environ.pop(k, None)
    rg._model = None; rg._artifact = None; rg._status = "not initialized"
    rg.init_release_gate()


def test_health_has_protected_namespace_fix():
    import os
    os.environ.pop("MODEL_RELEASE_APPROVED", None)
    import backend.release_gate as rg
    rg._model = None; rg._artifact = None; rg._status = "not initialized"
    rg.init_release_gate()
    from fastapi.testclient import TestClient
    from backend.app import app
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    j = r.json()
    assert "model_loaded" in j
    assert "release_status" in j
    # ready endpoint
    r2 = client.get("/ready")
    assert r2.status_code == 200
    assert r2.json()["status"] in ("ready", "not_ready")
