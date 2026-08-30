"""Data helpers."""
from __future__ import annotations

from pathlib import Path
import torch


def load_dataset(path: str | Path):
    return torch.load(path, weights_only=False)
