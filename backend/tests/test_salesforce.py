import sys
from pathlib import Path

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.salesforce import SalesforceApiProvider, get_salesforce_provider


def test_local_salesforce_provider(monkeypatch):
    monkeypatch.setenv("SALESFORCE_MODE", "local")
    provider = get_salesforce_provider()
    cases = provider.list_cases()
    assert len(cases) == 2
    assert all(case["source"] == "local" for case in cases)


def test_salesforce_provider_requires_configuration(monkeypatch):
    monkeypatch.delenv("SALESFORCE_INSTANCE_URL", raising=False)
    monkeypatch.delenv("SALESFORCE_CLIENT_ID", raising=False)
    monkeypatch.delenv("SALESFORCE_CLIENT_SECRET", raising=False)

    provider = SalesforceApiProvider()
    try:
        provider.list_cases()
    except HTTPException as exc:
        assert exc.status_code == 503
    else:
        raise AssertionError("Salesforce provider accepted missing configuration")
