"""Fail-closed release gate for model artifacts.

Model is ONLY loaded/served if:
  MODEL_RELEASE_APPROVED=true  (case-insensitive)
  AND APPROVED_ARTIFACT_REVISION is set and non-empty
  AND the artifact file exists (path from MODEL_ARTIFACT_PATH or default artifacts/model.pt)

Otherwise prediction endpoints return 503 with honest model_not_released payload.
Health/readiness endpoints honestly reflect loaded state.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Tuple

import torch

from src.model import EssentialGNN

DEFAULT_ARTIFACT_PATH = Path("artifacts/model.pt")


def is_release_approved() -> Tuple[bool, str]:
    """Check env vars for release approval.

    Returns (approved, reason).
    """
    approved_flag = os.getenv("MODEL_RELEASE_APPROVED", "").lower() in ("1", "true", "yes")
    revision = os.getenv("APPROVED_ARTIFACT_REVISION", "").strip()

    if not approved_flag:
        return False, "MODEL_RELEASE_APPROVED != true"
    if not revision:
        return False, "APPROVED_ARTIFACT_REVISION not set"
    return True, f"approved revision {revision}"


def artifact_path() -> Path:
    p = os.getenv("MODEL_ARTIFACT_PATH", str(DEFAULT_ARTIFACT_PATH))
    return Path(p)


def try_load_model() -> Tuple[Optional[EssentialGNN], Optional[dict], str]:
    """Attempt to load model if gate passes. Returns (model, artifact_meta, status_message)."""
    approved, reason = is_release_approved()
    if not approved:
        return None, None, f"release not approved: {reason}"

    path = artifact_path()
    if not path.exists():
        return None, None, f"approved but artifact missing at {path}"

    try:
        artifact = torch.load(path, map_location="cpu", weights_only=False)
        cfg = artifact.get("config", {})
        model = EssentialGNN(
            in_dim=cfg.get("in_dim", 8),
            hidden_dim=cfg.get("hidden_dim", 64),
            num_layers=cfg.get("num_layers", 2),
            conv_type=cfg.get("conv_type", "gcn"),
            dropout=cfg.get("dropout", 0.0),
        )
        model.load_state_dict(artifact["state_dict"])
        model.eval()
        return model, artifact, f"loaded {path} rev={os.getenv('APPROVED_ARTIFACT_REVISION')}"
    except Exception as e:
        return None, None, f"failed to load artifact: {e}"


# Global cached model (loaded at startup if gate passes)
_model: Optional[EssentialGNN] = None
_artifact: Optional[dict] = None
_status: str = "not initialized"


def init_release_gate():
    global _model, _artifact, _status
    _model, _artifact, _status = try_load_model()
    if _model is None:
        _status = _status  # already set


def get_model() -> Optional[EssentialGNN]:
    return _model


def get_artifact() -> Optional[dict]:
    return _artifact


def get_status() -> str:
    return _status


def is_model_loaded() -> bool:
    return _model is not None
