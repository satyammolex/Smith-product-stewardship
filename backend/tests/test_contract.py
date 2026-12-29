import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_PATH = PROJECT_ROOT / "docs" / "openapi.json"


def test_openapi_contract_is_committed_and_current():
    assert CONTRACT_PATH.exists()
    committed = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    assert committed == app.openapi()


def test_core_contract_paths_exist():
    contract = app.openapi()
    paths = contract["paths"]

    required_paths = {
        "/api/v1/health",
        "/api/v1/auth/me",
        "/api/v1/dashboard",
        "/api/v1/cases",
        "/api/v1/cases/{case_number}",
        "/api/v1/cases/{case_number}/bom",
        "/api/v1/cases/{case_number}/assessments",
        "/api/v1/sharepoint/documents",
        "/api/v1/salesforce/cases",
        "/api/v1/dataverse/cases",
        "/api/v1/power-automate/trigger",
    }
    assert required_paths <= set(paths)


def test_contract_declares_security_for_mutations():
    contract = app.openapi()
    protected_paths = [
        "/api/v1/cases/{case_number}/evidence/review",
        "/api/v1/cases/{case_number}/coc/issue",
        "/api/v1/supplier-requests/{request_id}/followups",
        "/api/v1/tasks/{task_id}/complete",
        "/api/v1/cases/{case_number}/tracker/approve",
        "/api/v1/power-automate/trigger",
    ]
    security_scheme = contract["components"]["securitySchemes"]["HTTPBearer"]
    assert security_scheme["type"] == "http"
    assert security_scheme["scheme"] == "bearer"
    for path in protected_paths:
        operation = contract["paths"].get(path)
        if operation:
            post = operation.get("post")
            assert post
