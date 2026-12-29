import sys
from pathlib import Path

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.auth import require_authenticated
from app.auth import validate_auth_configuration


def test_local_mode_returns_demo_identity(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "local")
    monkeypatch.setenv("APP_ENV", "local")
    identity = require_authenticated(None)
    assert identity["subject"] == "local-demo"


def test_entra_mode_requires_bearer_token(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "entra")
    monkeypatch.setenv("ENTRA_TENANT_ID", "synthetic-tenant")
    monkeypatch.setenv("ENTRA_CLIENT_ID", "synthetic-client")
    monkeypatch.setenv("ENTRA_REQUIRED_ROLE", "Stewardship.Writer")

    try:
        require_authenticated(None)
    except HTTPException as exc:
        assert exc.status_code == 401
    else:
        raise AssertionError("Missing bearer token was accepted")


def test_production_rejects_local_auth(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("AUTH_MODE", "local")

    try:
        validate_auth_configuration()
    except RuntimeError:
        pass
    else:
        raise AssertionError("Production startup accepted local authentication")


def test_entra_requires_application_role(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("AUTH_MODE", "entra")
    monkeypatch.setenv("ENTRA_TENANT_ID", "synthetic-tenant")
    monkeypatch.setenv("ENTRA_CLIENT_ID", "synthetic-client")
    monkeypatch.delenv("ENTRA_REQUIRED_ROLE", raising=False)

    try:
        validate_auth_configuration()
    except RuntimeError:
        pass
    else:
        raise AssertionError("Entra startup accepted an empty application role")
