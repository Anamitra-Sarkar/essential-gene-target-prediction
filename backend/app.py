"""FastAPI app — gene essentiality prediction + explanation.

Endpoints:
  GET /health  — liveness
  GET /ready   — readiness (honest model-loaded state)
  GET /genes   — search/list (query param ?q=)
  GET /genes/{gene_id} — prediction + explanation (503 if model not released)
"""
from __future__ import annotations

import os
import re
from contextlib import asynccontextmanager
from typing import List, Optional

import torch
from fastapi import FastAPI, HTTPException, Depends, Query, Path as PathParam, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .release_gate import init_release_gate, get_model, get_artifact, get_status, is_model_loaded
from .auth import verify_bearer_token

try:
    from data_pipeline.features import feature_names
except ImportError:
    def feature_names(**kwargs):
        return ["degree_norm", "pagerank", "in_operon", "operon_neighbor_count", "operon_size", "phylo_conservation", "phylo_entropy", "phylo_count"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_release_gate()
    yield

app = FastAPI(
    title="Essential Gene GNN API",
    description="Predict bacterial gene essentiality using genome-context GNN over STRING network",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    # Don't override HTTPException — let FastAPI handle them normally
    if isinstance(exc, HTTPException):
        raise exc
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "type": type(exc).__name__},
    )


# --- Schemas ---

class HealthResponse(BaseModel):
    model_config = {"protected_namespaces": ()}
    status: str
    model_loaded: bool = Field(validation_alias="model_loaded")
    release_status: str


class GenePrediction(BaseModel):
    gene_id: str
    essentiality_score: float = Field(ge=0, le=1)
    predicted_label: int = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    explanation: Optional[dict] = None


class GeneListItem(BaseModel):
    gene_id: str


# Validate gene_id path param: E. coli locus_tags like b0002, plus allowance for gene symbols
GENE_ID_PATTERN = re.compile(r"^[A-Za-z0-9._\-]+$")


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
    q: Optional[str] = Query(default=None, description="Search substring", max_length=100),
    limit: int = Query(default=50, ge=1, le=200, description="Max results (1-200)"),
    user=Depends(verify_bearer_token),
):
    # Validate q if present: printable, no control chars
    if q is not None:
        q = q.strip()
        if len(q) == 0:
            q = None
        elif len(q) > 100:
            raise HTTPException(status_code=422, detail="Query parameter 'q' too long (max 100)")
        elif any(ord(c) < 32 for c in q):
            raise HTTPException(status_code=422, detail="Query contains invalid control characters")

    artifact = get_artifact()
    if artifact is None:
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
    gene_id: str = PathParam(
        ..., min_length=1, max_length=100, description="Gene locus_tag or symbol, e.g. b0002"
    ),
    user=Depends(verify_bearer_token),
):
    # Explicit validation with clean 422 instead of 500
    if not GENE_ID_PATTERN.match(gene_id):
        raise HTTPException(status_code=422, detail=f"Invalid gene_id format: {gene_id!r}. Allowed: alphanumeric, ., _, -")
    if len(gene_id) > 100:
        raise HTTPException(status_code=422, detail="gene_id too long (max 100)")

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
    idx = None
    for i, gid in enumerate(gene_ids):
        if gid.lower() == gene_id.lower():
            idx = i
            break
    if idx is None:
        raise HTTPException(status_code=404, detail=f"Gene {gene_id} not found")

    x = artifact.get("x")
    edge_index = artifact.get("edge_index")

    if x is None:
        data_path = os.getenv("MODEL_DATA_PATH")
        if data_path and os.path.exists(data_path):
            try:
                data = torch.load(data_path, map_location="cpu", weights_only=False)
                x = data.x
                edge_index = data.edge_index
            except Exception as e:
                raise HTTPException(status_code=503, detail=f"Failed to load feature data from MODEL_DATA_PATH: {e}")
        else:
            raise HTTPException(status_code=503, detail="Model loaded but feature data unavailable (set MODEL_DATA_PATH)")

    try:
        if not isinstance(x, torch.Tensor):
            x = torch.tensor(x, dtype=torch.float)
        if edge_index is not None and not isinstance(edge_index, torch.Tensor):
            edge_index = torch.tensor(edge_index, dtype=torch.long)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Feature conversion failed: {e}")

    if edge_index is None:
        edge_index = torch.empty((2, 0), dtype=torch.long)

    # Validate tensor shapes to avoid 500
    try:
        if x.dim() != 2:
            raise HTTPException(status_code=500, detail=f"Invalid feature matrix shape: {tuple(x.shape)}")
        if edge_index.dim() != 2 or edge_index.shape[0] != 2:
            raise HTTPException(status_code=500, detail=f"Invalid edge_index shape: {tuple(edge_index.shape)}")
        if idx >= x.shape[0]:
            raise HTTPException(status_code=500, detail="Gene index out of bounds for feature matrix")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    model.eval()
    try:
        with torch.no_grad():
            logits = model(x, edge_index)
            probs = torch.sigmoid(logits)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Model inference failed: {e}")

    try:
        score = float(probs[idx].item())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to extract prediction: {e}")

    # Clamp score to [0,1]
    score = max(0.0, min(1.0, score))
    pred_label = 1 if score >= 0.5 else 0
    confidence = float(abs(score - 0.5) * 2)

    try:
        importance = model.explain_features(x, edge_index, idx)
        # The deployed artifact's feature vector may have been trained without the
        # phylogenetic-conservation features (in_dim=5 vs the full 8-dim set), so
        # ask feature_names() for a name list matching this artifact's actual width
        # instead of always assuming the full set -- otherwise the name/value counts
        # mismatch and the code silently falls back to showing "feature_0", "feature_1"
        # (internal placeholder names) to users instead of real feature names.
        cfg = artifact.get("config", {}) if isinstance(artifact, dict) else {}
        in_dim = cfg.get("in_dim", len(importance))
        fnames = feature_names(include_phylo=(in_dim > 5))
        if len(importance) != len(fnames):
            fnames = feature_names(include_operon=False, include_phylo=False)
        if len(importance) != len(fnames):
            fnames = [f"feature_{i}" for i in range(len(importance))]
        vals = importance.detach().cpu().tolist() if isinstance(importance, torch.Tensor) else list(importance)
        paired = sorted(zip(fnames, vals), key=lambda kv: abs(kv[1]), reverse=True)
        explanation = {
            "top_features": [{"feature": k, "contribution": float(v)} for k, v in paired[:5]],
            "all_features": {k: float(v) for k, v in zip(fnames, vals)},
        }
    except Exception as e:
        explanation = {"error": str(e), "note": "explanation unavailable"}

    return GenePrediction(
        gene_id=gene_ids[idx],
        essentiality_score=score,
        predicted_label=pred_label,
        confidence=confidence,
        explanation=explanation,
    )
