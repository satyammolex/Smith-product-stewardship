import sys
from pathlib import Path

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.dataverse import DataverseApiProvider, get_dataverse_provider


def test_local_dataverse_provider(monkeypatch):
    monkeypatch.setenv("DATAVERSE_MODE", "local")
    provider = get_dataverse_provider()
    cases = provider.list_cases()
    assert len(cases) == 2
    assert all(case["source"] == "local" for case in cases)


def test_dataverse_provider_requires_configuration(monkeypatch):
    for name in (
        "DATAVERSE_TENANT_ID",
        "DATAVERSE_CLIENT_ID",
        "DATAVERSE_CLIENT_SECRET",
        "DATAVERSE_ENVIRONMENT_URL",
    ):
        monkeypatch.delenv(name, raising=False)

    provider = DataverseApiProvider()
    try:
        provider.list_cases()
    except HTTPException as exc:
        assert exc.status_code == 503
    else:
        raise AssertionError("Dataverse provider accepted missing configuration")


def test_dataverse_environment_url_requires_https(monkeypatch):
    monkeypatch.setenv("DATAVERSE_TENANT_ID", "synthetic-tenant")
    monkeypatch.setenv("DATAVERSE_CLIENT_ID", "synthetic-client")
    monkeypatch.setenv("DATAVERSE_CLIENT_SECRET", "synthetic-secret")
    monkeypatch.setenv("DATAVERSE_ENVIRONMENT_URL", "http://example.invalid")

    provider = DataverseApiProvider()
    try:
        provider.list_cases()
    except HTTPException as exc:
        assert exc.status_code == 503
    else:
        raise AssertionError("Dataverse provider accepted an insecure environment URL")
