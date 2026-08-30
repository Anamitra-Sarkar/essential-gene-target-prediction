import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from data_pipeline.parse_string import parse_string_links
from data_pipeline.parse_deg import parse_deg, labels_to_array
from data_pipeline.parse_gff import parse_gff, compute_operon_features, operon_features_for_gene_list
from data_pipeline.parse_orthology import parse_orthology_table, phylogenetic_features
from data_pipeline.features import compute_topology_features, build_feature_matrix

FIX = pathlib.Path(__file__).parent / "fixtures"

def test_parse_string_confidence_filter():
    nodes, edges, scores = parse_string_links(FIX / "synthetic_string.txt", confidence_threshold=700)
    # edge with 600 should be filtered
    assert "b0001" not in nodes  # b0001 only appears in low-confidence edge
    assert all(s >= 700 for s in scores)
    assert len(edges) == 8  # 9 total minus 1 low conf (600) = 8
    assert "b0002" in nodes

def test_deg_labels():
    nodes, _, _ = parse_string_links(FIX / "synthetic_string.txt", confidence_threshold=700)
    label_dict = parse_deg(FIX / "synthetic_deg.txt", all_gene_ids=nodes)
    # b0002, b0004, b0008 are essential
    assert label_dict["b0002"] == 1
    assert label_dict["b0004"] == 1
    assert label_dict["b0008"] == 1
    assert label_dict["b0003"] == 0
    # ensure all nodes covered
    assert set(label_dict.keys()) == set(nodes)

def test_gff_operon_features():
    records = parse_gff(FIX / "synthetic.gff")
    assert len(records) == 10
    feats = compute_operon_features(records, max_intergenic=300)
    # b0002 and b0003 are on + strand with 100bp gap -> same operon
    assert feats["b0002"]["in_operon"] == 1.0
    assert feats["b0003"]["in_operon"] == 1.0
    # b0004 and b0005 are on - strand 100bp gap -> same operon
    assert feats["b0004"]["in_operon"] == 1.0
    # b0006 and b0007 are on + strand 200bp gap -> same operon (6000-6800 and 7000-7800)
    assert feats["b0006"]["in_operon"] == 1.0
    # b0007 and b0008 are + with 50bp gap -> operon (same block as b0006, so block size 3)
    assert feats["b0007"]["in_operon"] == 1.0
    assert feats["b0008"]["in_operon"] == 1.0

def test_operon_feature_matrix_alignment():
    records = parse_gff(FIX / "synthetic.gff")
    gene_ids = ["b0002", "b0006", "b0099_missing"]
    mat = operon_features_for_gene_list(gene_ids, records)
    assert len(mat) == 3
    assert mat[0][0] == 1.0  # b0002 in operon (with b0003)
    assert mat[1][0] == 1.0  # b0006 in operon (with b0007/b0008)
    assert mat[2] == [0.0, 0.0, 1.0]  # missing -> singleton

def test_phylogenetic_profile():
    gene_ids, genome_ids, matrix = parse_orthology_table(FIX / "synthetic_orthology.tsv")
    assert len(genome_ids) == 3
    assert "b0002" in gene_ids
    # b0002 present in all 3
    idx = gene_ids.index("b0002")
    assert matrix[idx] == [1,1,1]
    # b0006 present in none
    idx6 = gene_ids.index("b0006")
    assert matrix[idx6] == [0,0,0]

    feats = phylogenetic_features(["b0002","b0006","b9999"], gene_ids, genome_ids, matrix)
    assert feats[0][0] == 1.0  # conservation 1
    assert feats[0][2] == 3.0
    assert feats[1][0] == 0.0
    assert feats[1][2] == 0.0
    assert feats[2] == [0.0,0.0,0.0]

def test_topology_features():
    nodes = ["a","b","c","d"]
    edges = [("a","b"),("b","c")]
    topo = compute_topology_features(nodes, edges)
    # degree_norm: a=1/3, b=2/3, c=1/3, d=0
    assert abs(topo["a"][0] - 1/3) < 1e-6
    assert abs(topo["b"][0] - 2/3) < 1e-6
    assert topo["d"][0] == 0.0
    # pagerank exists
    assert topo["b"][1] > topo["d"][1]

def test_build_feature_matrix():
    nodes, edges, _ = parse_string_links(FIX / "synthetic_string.txt", confidence_threshold=700)
    topo = compute_topology_features(nodes, edges)
    records = parse_gff(FIX / "synthetic.gff")
    operon_mat = operon_features_for_gene_list(nodes, records)
    gene_ids_p, genome_ids, mat = parse_orthology_table(FIX / "synthetic_orthology.tsv")
    phylo_mat = phylogenetic_features(nodes, gene_ids_p, genome_ids, mat)
    feat_mat = build_feature_matrix(nodes, topo, operon_mat, phylo_mat)
    assert len(feat_mat) == len(nodes)
    assert len(feat_mat[0]) == 8  # 2 topo +3 operon+3 phylo
