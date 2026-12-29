import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app


client = TestClient(app)


def test_security_headers_are_present():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]


def test_oversized_request_is_rejected(monkeypatch):
    monkeypatch.setenv("MAX_REQUEST_BYTES", "100")
    response = client.post(
        "/api/v1/power-automate/trigger",
        json={
            "case_number": "20961",
            "action": "supplier-followup",
            "idempotency_key": "x" * 200,
        },
    )
    assert response.status_code == 413


def test_rate_limit_headers_are_present():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert "X-RateLimit-Limit" in response.headers
    assert "X-RateLimit-Remaining" in response.headers
