import sys
from pathlib import Path

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.auth import require_authenticated


def test_local_mode_returns_demo_identity(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "local")
    identity = require_authenticated(None)
    assert identity["subject"] == "local-demo"


def test_entra_mode_requires_bearer_token(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "entra")
    monkeypatch.setenv("ENTRA_TENANT_ID", "synthetic-tenant")
    monkeypatch.setenv("ENTRA_CLIENT_ID", "synthetic-client")

    try:
        require_authenticated(None)
    except HTTPException as exc:
        assert exc.status_code == 401
    else:
        raise AssertionError("Missing bearer token was accepted")
