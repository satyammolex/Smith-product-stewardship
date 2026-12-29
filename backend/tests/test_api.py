from fastapi.testclient import TestClient
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import app

client = TestClient(app)


def test_health_is_demo_only():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["mode"] == "local"


def test_health_reports_configured_environment(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["mode"] == "production"


def test_readiness_reports_database_status():
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_local_auth_identity_is_available():
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 200
    assert response.json()["subject"] == "local-demo"


def test_sharepoint_documents_are_available_in_local_mode():
    response = client.get("/api/v1/sharepoint/documents")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert all(item["source"] == "local" for item in body["items"])


def test_salesforce_cases_are_available_in_local_mode():
    response = client.get("/api/v1/salesforce/cases")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert all(item["source"] == "local" for item in body["items"])


def test_dataverse_cases_are_available_in_local_mode():
    response = client.get("/api/v1/dataverse/cases")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert all(item["source"] == "local" for item in body["items"])


def test_power_automate_trigger_is_available_in_local_mode():
    response = client.post(
        "/api/v1/power-automate/trigger",
        json={
            "case_number": "20961",
            "action": "supplier-followup",
            "idempotency_key": "SYN-TEST-001",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "accepted"
    assert body["source"] == "local"


def test_preserves_leading_zero_case_number():
    response = client.get("/api/v1/cases/000245")
    assert response.status_code == 200
    assert response.json()["case_number"] == "000245"


def test_bom_reports_occurrences_and_unique_parts_separately():
    response = client.get("/api/v1/cases/20961/bom")
    assert response.status_code == 200
    body = response.json()
    assert body["occurrences"] == 4
    assert body["unique_parts"] == 3


def test_missing_case_returns_not_found():
    response = client.get("/api/v1/cases/NOT-A-CASE")
    assert response.status_code == 404


def test_coc_is_blocked_by_unreviewed_evidence():
    response = client.post("/api/v1/cases/20961/coc/preview")
    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is False
    assert body["blocked_items"]


def test_search_preserves_exact_leading_zero():
    response = client.get("/api/v1/search", params={"q": "000245"})
    assert response.status_code == 200
    assert any(item["title"] == "000245" for item in response.json()["items"])


def test_tracker_preview_shows_field_level_changes():
    response = client.get("/api/v1/cases/20961/tracker/preview")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "Pending Approval"
    assert body["items"]
    assert all(set(("sheet", "field", "original_value", "proposed_value", "reason", "source")) <= set(item) for item in body["items"])


def test_tracker_approval_is_recorded():
    preview = client.get("/api/v1/cases/20961/tracker/preview")
    assert preview.status_code == 200
    response = client.post(
        "/api/v1/cases/20961/tracker/approve",
        json={"approver": "Synthetic Manager"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "Approved"
    assert body["approved_by"] == "Synthetic Manager"


def test_coc_issue_is_blocked_without_approved_assessments():
    response = client.post(
        "/api/v1/cases/20961/coc/issue",
        json={"approver": "Synthetic Reviewer", "approval_identity": "SYN-REVIEWER"},
    )
    assert response.status_code == 409


def test_coc_issue_succeeds_after_approval_and_is_idempotent():
    for part, regulation in (
        ("SYN-COMP-205", "RoHS"),
        ("SYN-COMP-311", "PFAS"),
    ):
        response = client.post(
            "/api/v1/cases/20961/evidence/review",
            json={
                "part": part,
                "regulation": regulation,
                "decision": "Approved",
                "reviewer": "Synthetic Reviewer",
            },
        )
        assert response.status_code == 200

    first = client.post(
        "/api/v1/cases/20961/coc/issue",
        json={"approver": "Synthetic Reviewer", "approval_identity": "SYN-REVIEWER"},
    )
    second = client.post(
        "/api/v1/cases/20961/coc/issue",
        json={"approver": "Synthetic Reviewer", "approval_identity": "SYN-REVIEWER"},
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["certificate_number"] == second.json()["certificate_number"]
    assert first.json()["finished_goods"] == ["SYN-FG-001", "SYN-FG-002", "SYN-FG-003"]


def test_supplier_request_includes_mapping_and_due_date():
    response = client.get("/api/v1/cases/000245/supplier-requests")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    request = body["items"][0]
    assert request["vendor_number"] == "SYN-V-100"
    assert request["buyer"] == "Synthetic Buyer One"
    assert request["due_at"] == "2026-12-30"


def test_supplier_followup_is_audited():
    requests = client.get("/api/v1/cases/000245/supplier-requests").json()["items"]
    request_id = requests[0]["id"]
    response = client.post(
        f"/api/v1/supplier-requests/{request_id}/followups",
        json={"actor": "Synthetic Engineer", "note": "Requested correct supplier contact information"},
    )
    assert response.status_code == 200
    assert response.json()["result"] == "recorded"


def test_open_tasks_are_listed():
    response = client.get("/api/v1/tasks", params={"status": "Open"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 3
    assert any(task["case_number"] == "20961" for task in body["items"])


def test_task_completion_is_recorded():
    tasks = client.get("/api/v1/tasks", params={"status": "Open"}).json()["items"]
    task_id = tasks[0]["id"]
    response = client.post(
        f"/api/v1/tasks/{task_id}/complete",
        json={"actor": "Synthetic Manager"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "Completed"


def test_notifications_support_unread_and_read_state():
    response = client.get("/api/v1/notifications")
    assert response.status_code == 200
    assert response.json()["unread"] >= 1
    notification_id = response.json()["items"][0]["id"]
    read = client.post(f"/api/v1/notifications/{notification_id}/read")
    assert read.status_code == 200
    assert read.json()["status"] == "Read"


def test_notifications_reject_other_recipient(monkeypatch):
    from app.repository import mark_notification_read

    seed = client.get("/api/v1/notifications")
    notification_id = seed.json()["items"][0]["id"]
    assert mark_notification_read(notification_id, "Different User") is False


def test_business_read_routes_require_entra_auth(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("AUTH_MODE", "entra")
    monkeypatch.setenv("ENTRA_TENANT_ID", "synthetic-tenant")
    monkeypatch.setenv("ENTRA_CLIENT_ID", "synthetic-client")
    monkeypatch.setenv("ENTRA_REQUIRED_ROLE", "Stewardship.Writer")

    for path in (
        "/api/v1/dashboard",
        "/api/v1/cases",
        "/api/v1/cases/20961/bom",
        "/api/v1/tasks",
        "/api/v1/notifications",
        "/api/v1/search?q=20961",
        "/api/v1/declarations",
    ):
        response = client.get(path)
        assert response.status_code == 401


def test_dashboard_exposes_portfolio_chart_metrics():
    response = client.get("/api/v1/dashboard")
    assert response.status_code == 200
    body = response.json()
    assert body["completed_cases"] >= 0
    assert body["parts_listed"] > 0
    assert body["declarations"] > 0
    assert body["growth"]["percent"] > 0


def test_declarations_endpoint_returns_synthetic_library():
    response = client.get("/api/v1/declarations")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert all(item["declaration_number"].startswith("SYN-DEC-") for item in body["items"])
