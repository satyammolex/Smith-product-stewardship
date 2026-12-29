import sys
from pathlib import Path

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.power_automate import PowerAutomateProvider, get_flow_provider


def test_local_flow_provider(monkeypatch):
    monkeypatch.setenv("POWER_AUTOMATE_MODE", "local")
    provider = get_flow_provider()
    result = provider.trigger({"caseNumber": "20961", "action": "supplier-followup"})
    assert result["status"] == "accepted"
    assert result["source"] == "local"


def test_power_automate_provider_requires_https_trigger(monkeypatch):
    monkeypatch.setenv("POWER_AUTOMATE_TRIGGER_URL", "http://example.invalid/flow")
    provider = PowerAutomateProvider()
    try:
        provider.trigger({"caseNumber": "20961", "action": "supplier-followup"})
    except HTTPException as exc:
        assert exc.status_code == 503
    else:
        raise AssertionError("Power Automate provider accepted an insecure trigger URL")


def test_power_automate_provider_requires_configuration(monkeypatch):
    monkeypatch.delenv("POWER_AUTOMATE_TRIGGER_URL", raising=False)
    provider = PowerAutomateProvider()
    try:
        provider.trigger({"caseNumber": "20961", "action": "supplier-followup"})
    except HTTPException as exc:
        assert exc.status_code == 503
    else:
        raise AssertionError("Power Automate provider accepted missing configuration")
