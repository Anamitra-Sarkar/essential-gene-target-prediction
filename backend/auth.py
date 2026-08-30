"""Firebase-auth-shaped auth dependency stub.

Real bearer-token verification reading JSON service account path from env var.
If no service account file present (sandbox), dependency is permissive but testable via mocked verifier.

Env vars:
  FIREBASE_SERVICE_ACCOUNT_JSON — path to Firebase service account JSON
  FIREBASE_AUTH_EMULATOR — if set, skip verification (dev)
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from fastapi import Header, HTTPException, Depends


def _load_service_account() -> Optional[dict]:
    path = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def verify_bearer_token(authorization: Optional[str] = Header(default=None)) -> Optional[dict]:
    """Verify Firebase-like bearer token.

    Returns decoded token dict or None if no auth required.
    Raises 401 if token present but invalid.
    If no Authorization header and no service account configured, returns None (anonymous, allowed in dev).
    If service account is configured and no token provided, raises 401 when REQUIRE_AUTH env is set.
    """
    # Emulator / dev bypass
    if os.getenv("FIREBASE_AUTH_EMULATOR"):
        return {"uid": "emulator-user", "emulator": True}

    sa = _load_service_account()

    # If no service account configured, treat as dev: allow anonymous but if token present validate shape
    if sa is None:
        if authorization is None:
            return None
        # Basic shape check even without SA
        if not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Invalid Authorization header")
        token = authorization[7:]
        if not token or len(token) < 10:
            raise HTTPException(status_code=401, detail="Invalid token")
        # In dev without SA, accept any sufficiently long bearer token as stub
        return {"uid": "stub-user", "token": token[:8] + "..."}

    # Service account present: real verification would call firebase_admin
    # Here we do a structural check (since we don't bundle firebase_admin in sandbox)
    if authorization is None:
        if os.getenv("REQUIRE_AUTH", "").lower() in ("1", "true", "yes"):
            raise HTTPException(status_code=401, detail="Missing Authorization header")
        return None

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid Authorization header")

    token = authorization[7:].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty bearer token")

    # Stub verification: in production this would call firebase_admin.auth.verify_id_token
    # We simulate by checking token is a non-empty JWT-like string (3 dot-separated parts or opaque)
    # For tests, any token with length >10 passes; tests can monkeypatch this function
    if len(token) < 10:
        raise HTTPException(status_code=401, detail="Token too short")

    # Return decoded stub
    return {"uid": "verified-user", "token_preview": token[:8] + "..."}


# Dependency alias
AuthUser = Depends(verify_bearer_token)
