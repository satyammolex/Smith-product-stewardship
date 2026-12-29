import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from check_release import check_release


def configure_valid_release(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("AUTH_MODE", "entra")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://ci:ci@127.0.0.1:5432/ci")
    monkeypatch.setenv("ENTRA_TENANT_ID", "ci-tenant")
    monkeypatch.setenv("ENTRA_CLIENT_ID", "ci-client")
    monkeypatch.setenv("ENTRA_REQUIRED_ROLE", "Stewardship.Writer")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://app.example.com")
    monkeypatch.setenv("VITE_AUTH_MODE", "entra")
    monkeypatch.setenv("VITE_ENTRA_TENANT_ID", "ci-tenant")
    monkeypatch.setenv("VITE_ENTRA_CLIENT_ID", "ci-client")
    monkeypatch.setenv("VITE_ENTRA_API_SCOPE", "api://ci-client/access_as_user")


def test_valid_release_configuration(monkeypatch):
    configure_valid_release(monkeypatch)
    check_release()


def test_release_rejects_http_cors(monkeypatch):
    configure_valid_release(monkeypatch)
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
    with pytest.raises(RuntimeError):
        check_release()


def test_release_rejects_missing_frontend_entra_config(monkeypatch):
    configure_valid_release(monkeypatch)
    monkeypatch.delenv("VITE_ENTRA_CLIENT_ID")
    with pytest.raises(RuntimeError):
        check_release()
