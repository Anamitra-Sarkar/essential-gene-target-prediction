"""FastAPI app — gene essentiality prediction + explanation.

Endpoints:
  GET /health  — liveness
  GET /ready   — readiness (honest model-loaded state)
  GET /genes   — search/list (query param ?q=)
  GET /genes/{gene_id} — prediction + explanation (503 if model not released)
"""
from __future__ import annotations

import os
from typing import List, Optional

import torch
from fastapi import FastAPI, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .release_gate import init_release_gate, get_model, get_artifact, get_status, is_model_loaded
from .auth import verify_bearer_token

try:
    from data_pipeline.features import feature_names
except ImportError:
    def feature_names(**kwargs):
        return ["degree_norm", "pagerank", "in_operon", "operon_neighbor_count", "operon_size", "phylo_conservation", "phylo_entropy", "phylo_count"]

app = FastAPI(
    title="Essential Gene GNN API",
    description="Predict bacterial gene essentiality using genome-context GNN over STRING network",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup():
    init_release_gate()


# --- Schemas ---

class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    release_status: str


class GenePrediction(BaseModel):
    gene_id: str
    essentiality_score: float
    predicted_label: int
    confidence: float
    explanation: Optional[dict] = None


class GeneListItem(BaseModel):
    gene_id: str


# --- Endpoints ---

@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(
        status="ok",
        model_loaded=is_model_loaded(),
        release_status=get_status(),
    )


@app.get("/ready", response_model=HealthResponse)
def ready():
    loaded = is_model_loaded()
    return HealthResponse(
        status="ready" if loaded else "not_ready",
        model_loaded=loaded,
        release_status=get_status(),
    )


@app.get("/genes", response_model=List[GeneListItem])
def list_genes(
    q: Optional[str] = Query(default=None, description="Search substring"),
    limit: int = Query(default=50, le=200),
    user=Depends(verify_bearer_token),
):
    artifact = get_artifact()
    if artifact is None:
        # Still allow listing but from empty or artifact
        gene_ids = []
    else:
        gene_ids = artifact.get("gene_ids") or []

    if q:
        ql = q.lower()
        gene_ids = [g for g in gene_ids if ql in g.lower()]

    gene_ids = gene_ids[:limit]
    return [GeneListItem(gene_id=g) for g in gene_ids]


@app.get("/genes/{gene_id}", response_model=GenePrediction)
def predict_gene(
    gene_id: str,
    user=Depends(verify_bearer_token),
):
    model = get_model()
    artifact = get_artifact()
    if model is None or artifact is None:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "model_not_released",
                "message": "Model predictions unavailable — no approved artifact loaded. Set MODEL_RELEASE_APPROVED=true and APPROVED_ARTIFACT_REVISION.",
                "release_status": get_status(),
            },
        )

    gene_ids: List[str] = artifact.get("gene_ids") or []
    # Need to find gene index
    # case-insensitive search
    idx = None
    for i, gid in enumerate(gene_ids):
        if gid.lower() == gene_id.lower():
            idx = i
            break
    if idx is None:
        raise HTTPException(status_code=404, detail=f"Gene {gene_id} not found")

    # Reconstruct features: we need data artifact — try to load from artifact or need dataset
    # For this API, we store feature matrix in artifact if available, else require dataset artifact
    # Simplification: if artifact has 'x' or we need to load via data pipeline
    # Here we attempt to get x from a cached dataset file or from artifact
    x = artifact.get("x")
    edge_index = artifact.get("edge_index")

    # If not in artifact, try to load from MODEL_ARTIFACT_PATH's sibling dataset or env
    if x is None:
        # Try to load dataset from DATA_PATH env
        data_path = os.getenv("MODEL_DATA_PATH")
        if data_path and os.path.exists(data_path):
            data = torch.load(data_path, map_location="cpu", weights_only=False)
            x = data.x
            edge_index = data.edge_index
        else:
            # Fallback: cannot predict without features
            raise HTTPException(status_code=503, detail="Model loaded but feature data unavailable (set MODEL_DATA_PATH)")

    if isinstance(x, torch.Tensor) is False:
        x = torch.tensor(x, dtype=torch.float)
    if isinstance(edge_index, torch.Tensor) is False and edge_index is not None:
        edge_index = torch.tensor(edge_index, dtype=torch.long)

    if edge_index is None:
        # No graph: make empty
        edge_index = torch.empty((2, 0), dtype=torch.long)

    model.eval()
    with torch.no_grad():
        logits = model(x, edge_index)
        probs = torch.sigmoid(logits)

    score = float(probs[idx].item())
    pred_label = 1 if score >= 0.5 else 0
    # confidence as distance from 0.5
    confidence = float(abs(score - 0.5) * 2)  # 0..1

    # Explanation: feature contributions via gradient*input
    try:
        importance = model.explain_features(x, edge_index, idx)  # (F,)
        fnames = feature_names()
        # Align length
        if len(importance) != len(fnames):
            fnames = [f"feature_{i}" for i in range(len(importance))]
        # Top features by absolute importance
        vals = importance.detach().cpu().tolist() if isinstance(importance, torch.Tensor) else list(importance)
        paired = sorted(zip(fnames, vals), key=lambda kv: abs(kv[1]), reverse=True)
        explanation = {
            "top_features": [{"feature": k, "contribution": float(v)} for k, v in paired[:5]],
            "all_features": {k: float(v) for k, v in zip(fnames, vals)},
        }
    except Exception as e:
        explanation = {"error": str(e)}

    return GenePrediction(
        gene_id=gene_ids[idx],
        essentiality_score=score,
        predicted_label=pred_label,
        confidence=confidence,
        explanation=explanation,
    )
