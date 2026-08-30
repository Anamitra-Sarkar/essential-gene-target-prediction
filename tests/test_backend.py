import pathlib, sys, os, tempfile, json, torch
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

# Need to test release gate and auth without side effects
from fastapi.testclient import TestClient

def _make_artifact(tmpdir: str):
    from src.model import EssentialGNN
    import torch
    gene_ids = ["b0002","b0003","b0004"]
    m = EssentialGNN(in_dim=8, hidden_dim=8, num_layers=2)
    artifact = {
        "state_dict": m.state_dict(),
        "config": {"in_dim": 8, "hidden_dim": 8, "num_layers": 2, "conv_type": "gcn", "dropout": 0.0},
        "gene_ids": gene_ids,
        "x": torch.randn(3, 8),
        "edge_index": torch.tensor([[0,1],[1,0]], dtype=torch.long),
    }
    p = pathlib.Path(tmpdir) / "model.pt"
    torch.save(artifact, p)
    return p

def test_health_not_loaded_by_default():
    # ensure env clean
    for k in ["MODEL_RELEASE_APPROVED", "APPROVED_ARTIFACT_REVISION", "MODEL_ARTIFACT_PATH"]:
        os.environ.pop(k, None)
    # reimport to reset global
    import backend.release_gate as rg
    rg._model = None; rg._artifact = None; rg._status = "not initialized"
    # Need to re-init without approval
    rg.init_release_gate()
    from backend.app import app
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    j = r.json()
    assert j["model_loaded"] is False
    assert "release_status" in j

    r2 = client.get("/ready")
    assert r2.status_code == 200
    assert r2.json()["status"] == "not_ready"

def test_release_gate_blocks_prediction():
    for k in ["MODEL_RELEASE_APPROVED", "APPROVED_ARTIFACT_REVISION", "MODEL_ARTIFACT_PATH"]:
        os.environ.pop(k, None)
    import backend.release_gate as rg
    rg._model = None; rg._artifact = None; rg._status = "not initialized"
    rg.init_release_gate()
    from backend.app import app
    client = TestClient(app)
    r = client.get("/genes/b0002")
    assert r.status_code == 503
    assert r.json()["detail"]["error"] == "model_not_released"

def test_release_gate_allows_prediction_when_approved(tmp_path=None):
    import tempfile, pathlib
    tmpdir = tempfile.mkdtemp()
    p = _make_artifact(tmpdir)
    os.environ["MODEL_RELEASE_APPROVED"] = "true"
    os.environ["APPROVED_ARTIFACT_REVISION"] = "testrev123"
    os.environ["MODEL_ARTIFACT_PATH"] = str(p)
    import backend.release_gate as rg
    rg._model = None; rg._artifact = None; rg._status = "not initialized"
    rg.init_release_gate()
    from backend.app import app
    client = TestClient(app)
    # health should show loaded
    r = client.get("/health")
    assert r.json()["model_loaded"] is True
    r2 = client.get("/ready")
    assert r2.json()["status"] == "ready"
    # prediction should succeed
    r3 = client.get("/genes/b0002")
    assert r3.status_code == 200, r3.text
    j = r3.json()
    assert j["gene_id"] == "b0002"
    assert 0 <= j["essentiality_score"] <= 1
    assert "explanation" in j
    # cleanup
    for k in ["MODEL_RELEASE_APPROVED", "APPROVED_ARTIFACT_REVISION", "MODEL_ARTIFACT_PATH"]:
        os.environ.pop(k, None)
    rg._model = None; rg._artifact = None; rg._status = "not initialized"
    rg.init_release_gate()

def test_auth_stub_no_token_allowed_in_dev():
    for k in ["MODEL_RELEASE_APPROVED","APPROVED_ARTIFACT_REVISION","FIREBASE_SERVICE_ACCOUNT_JSON","FIREBASE_AUTH_EMULATOR","REQUIRE_AUTH"]:
        os.environ.pop(k, None)
    import backend.release_gate as rg
    rg._model = None; rg._artifact = None; rg._status = "not initialized"
    rg.init_release_gate()
    from backend.app import app
    client = TestClient(app)
    r = client.get("/health")
    # health has no auth requirement (but auth dependency is on genes endpoints)
    # genes endpoint with no token should still be allowed (dev permissive)
    r2 = client.get("/genes")
    assert r2.status_code == 200

def test_auth_stub_invalid_token_rejected_when_sa_present(tmp_path=None):
    import tempfile, pathlib, json
    tmpdir = tempfile.mkdtemp()
    sa_path = pathlib.Path(tmpdir) / "sa.json"
    sa_path.write_text(json.dumps({"type":"service_account"}))
    os.environ["FIREBASE_SERVICE_ACCOUNT_JSON"] = str(sa_path)
    os.environ["REQUIRE_AUTH"] = "true"
    from backend.app import app
    from backend.auth import verify_bearer_token
    client = TestClient(app)
    # no token -> 401
    r = client.get("/genes")
    assert r.status_code == 401
    # bad token -> 401
    r2 = client.get("/genes", headers={"Authorization": "Bearer short"})
    assert r2.status_code == 401
    # cleanup
    for k in ["FIREBASE_SERVICE_ACCOUNT_JSON","REQUIRE_AUTH"]:
        os.environ.pop(k, None)

def test_genes_not_found():
    tmpdir = tempfile.mkdtemp()
    p = _make_artifact(tmpdir)
    os.environ["MODEL_RELEASE_APPROVED"] = "true"
    os.environ["APPROVED_ARTIFACT_REVISION"] = "rev"
    os.environ["MODEL_ARTIFACT_PATH"] = str(p)
    import backend.release_gate as rg
    rg._model = None; rg._artifact = None; rg._status="not initialized"
    rg.init_release_gate()
    from backend.app import app
    client = TestClient(app)
    r = client.get("/genes/NONEXISTENT_GENE_XYZ")
    assert r.status_code == 404
    for k in ["MODEL_RELEASE_APPROVED","APPROVED_ARTIFACT_REVISION","MODEL_ARTIFACT_PATH"]:
        os.environ.pop(k, None)
    rg._model=None; rg._artifact=None; rg._status="not initialized"
    rg.init_release_gate()
