import os
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from .repository import (
    approve_tracker_preview,
    complete_task,
    get_assessments as repository_assessments,
    get_bom as repository_bom,
    get_case as repository_case,
    get_tracker_preview,
    initialize,
    issue_coc_certificate,
    list_coc_certificates,
    list_cases as repository_cases,
    list_supplier_requests,
    list_tasks,
    list_notifications,
    mark_notification_read,
    record_flow_trigger,
    record_supplier_followup,
    update_assessment,
    connect,
)
from .auth import require_authenticated
from .graph import get_document_provider
from .salesforce import get_salesforce_provider
from .dataverse import get_dataverse_provider
from .power_automate import get_flow_provider
from .security import (
    RateLimitMiddleware,
    RequestSizeMiddleware,
    SecurityHeadersMiddleware,
    StructuredLoggingMiddleware,
)
from .auth import validate_auth_configuration

initialize()
validate_auth_configuration()

app = FastAPI(
    title="Stewardship One API",
    version="0.1.0",
    description="Synthetic Product Stewardship workflow API. All data is fictional and local-mode writes are demonstration operations.",
    contact={"name": "Stewardship One", "url": "https://github.com/satyammolex/Smith-product-stewardship"},
    openapi_tags=[
        {"name": "system", "description": "Service health and authenticated identity"},
        {"name": "cases", "description": "Case, BOM, evidence, and CoC workflows"},
        {"name": "integrations", "description": "SharePoint, Salesforce, Dataverse, and Power Automate adapters"},
    ],
    docs_url=None if os.getenv("APP_ENV", "local").strip().lower() == "production" else "/docs",
    redoc_url=None if os.getenv("APP_ENV", "local").strip().lower() == "production" else "/redoc",
    openapi_url=None if os.getenv("APP_ENV", "local").strip().lower() == "production" else "/openapi.json",
)
configured_origins = os.getenv("CORS_ALLOWED_ORIGINS", "").strip()
allowed_origins = [
    origin.strip()
    for origin in configured_origins.split(",")
    if origin.strip()
] if configured_origins else (
    ["http://localhost:5173", "http://127.0.0.1:5173"]
    if os.getenv("APP_ENV", "local").strip().lower() != "production"
    else []
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestSizeMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(StructuredLoggingMiddleware)


class CaseSummary(BaseModel):
    case_number: str
    customer: str
    business_unit: str
    owner: str
    stage: str
    status: str
    requested_regulations: list[str]
    finished_goods: list[str]
    opened_at: str
    updated_at: str


class EvidenceReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    part: str = Field(min_length=1, max_length=100)
    regulation: str = Field(min_length=1, max_length=100)
    decision: Literal["Approved", "Rejected", "Pending Review"]
    reviewer: str = Field(default="Synthetic Reviewer", min_length=1, max_length=200)


class TrackerApproval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approver: str = Field(min_length=1, max_length=200)


class CoCIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approver: str = Field(min_length=1, max_length=200)
    approval_identity: str = Field(min_length=1, max_length=200)


class SupplierFollowup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: str = Field(min_length=1, max_length=200)
    note: str = Field(min_length=1, max_length=2000)


class TaskCompletion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: str = Field(min_length=1, max_length=200)


class FlowTrigger(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_number: str = Field(min_length=1, max_length=50)
    action: str = Field(min_length=1, max_length=100)
    idempotency_key: str | None = Field(default=None, max_length=200)


@app.get("/api/v1/health", tags=["system"])
def health():
    import os
    database = "PostgreSQL" if os.getenv("DATABASE_URL", "").strip() else "local SQLite"
    mode = os.getenv("APP_ENV", "local").strip().lower()
    return {"status": "ok", "mode": mode, "database": database, "live_integrations": "pending"}


@app.get("/api/v1/ready", tags=["system"])
def ready():
    try:
        with connect() as db:
            db.execute("SELECT 1").fetchone()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc
    return {"status": "ready"}


@app.get("/api/v1/auth/me", tags=["system"])
def auth_me(identity: dict = Depends(require_authenticated)):
    return identity


@app.get("/api/v1/sharepoint/documents", tags=["integrations"])
def sharepoint_documents(identity: dict = Depends(require_authenticated)):
    items = get_document_provider().list_documents()
    return {"items": items, "total": len(items)}


@app.get("/api/v1/salesforce/cases", tags=["integrations"])
def salesforce_cases(identity: dict = Depends(require_authenticated)):
    items = get_salesforce_provider().list_cases()
    return {"items": items, "total": len(items)}


@app.get("/api/v1/dataverse/cases", tags=["integrations"])
def dataverse_cases(identity: dict = Depends(require_authenticated)):
    items = get_dataverse_provider().list_cases()
    return {"items": items, "total": len(items)}


@app.post("/api/v1/power-automate/trigger", tags=["integrations"])
def power_automate_trigger(
    trigger: FlowTrigger,
    identity: dict = Depends(require_authenticated),
):
    if not trigger.case_number.strip():
        raise HTTPException(status_code=422, detail="Case number is required")
    if not trigger.action.strip():
        raise HTTPException(status_code=422, detail="Flow action is required")
    if not repository_case(trigger.case_number):
        raise HTTPException(status_code=404, detail="Case not found")

    actor = identity["name"] or "Local Demo User"
    payload = {
        "caseNumber": trigger.case_number,
        "action": trigger.action,
        "requestedBy": actor,
        "idempotencyKey": trigger.idempotency_key,
    }
    result = get_flow_provider().trigger(payload)
    record_flow_trigger(
        trigger.case_number,
        actor,
        trigger.action,
        result["flow_run_id"] or "pending",
        result["source"],
    )
    return result


@app.get("/api/v1/dashboard")
def dashboard(identity: dict = Depends(require_authenticated)):
    cases = repository_cases()
    return {
        "case_counts": {"open": 2, "in_process": 2, "overdue": 1, "closed": 0},
        "completed_cases": 0,
        "parts_listed": 3,
        "declarations": 2,
        "growth": {"percent": 12.5, "period": "Overall portfolio growth"},
        "pending_reviews": 3,
        "supplier_responses_due": 1,
        "workload": [
            {"owner": "Alex Morgan", "cases": 1, "overdue": 1},
            {"owner": "Jamie Chen", "cases": 1, "overdue": 0},
        ],
        "recent_cases": cases,
    }


@app.get("/api/v1/cases")
def list_cases(
    search: Optional[str] = Query(default=None, max_length=200),
    status: Optional[Literal["In Process", "Closed", "Open"]] = Query(default=None),
    identity: dict = Depends(require_authenticated),
):
    result = repository_cases(search=search, status=status)
    return {"items": result, "total": len(result)}


@app.get("/api/v1/cases/{case_number}")
def get_case(
    case_number: str = Path(min_length=1, max_length=50),
    identity: dict = Depends(require_authenticated),
):
    case = repository_case(case_number)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@app.get("/api/v1/cases/{case_number}/bom")
def get_bom(
    case_number: str = Path(min_length=1, max_length=50),
    identity: dict = Depends(require_authenticated),
):
    if not repository_case(case_number):
        raise HTTPException(status_code=404, detail="BOM not found")
    rows = repository_bom(case_number)
    unique_parts = len({row["part"] for row in rows})
    return {"occurrences": len(rows), "unique_parts": unique_parts, "items": rows}


@app.get("/api/v1/cases/{case_number}/assessments")
def get_assessments(
    case_number: str = Path(min_length=1, max_length=50),
    identity: dict = Depends(require_authenticated),
):
    if not repository_case(case_number):
        raise HTTPException(status_code=404, detail="Assessments not found")
    return {"items": repository_assessments(case_number)}


@app.post("/api/v1/cases/{case_number}/evidence/review")
def review_evidence(
    review: EvidenceReview,
    case_number: str = Path(min_length=1, max_length=50),
    identity: dict = Depends(require_authenticated),
):
    if review.decision not in {"Approved", "Rejected", "Pending Review"}:
        raise HTTPException(status_code=422, detail="Unsupported review decision")
    if not update_assessment(
        case_number,
        review.part,
        review.regulation,
        review.decision,
        identity["name"] or review.reviewer,
    ):
        raise HTTPException(status_code=404, detail="Assessment not found")
    return {"case_number": case_number, "result": "recorded", "decision": review.decision}


@app.post("/api/v1/cases/{case_number}/coc/preview")
def coc_preview(
    case_number: str = Path(min_length=1, max_length=50),
    identity: dict = Depends(require_authenticated),
):
    case = repository_case(case_number)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    assessments = repository_assessments(case_number)
    unresolved = [item for item in assessments if item["review"] != "Approved"]
    if not assessments:
        return {
            "eligible": False,
            "reason": "No evidence assessment matrix exists",
            "finished_goods": [],
            "blocked_items": [],
        }
    if unresolved:
        return {
            "eligible": False,
            "reason": "Unverified or unresolved evidence",
            "finished_goods": [],
            "blocked_items": unresolved,
        }
    return {
        "eligible": True,
        "reason": "All mapped evidence is approved",
        "finished_goods": case["finished_goods"],
        "blocked_items": [],
    }


@app.post("/api/v1/cases/{case_number}/coc/issue")
def coc_issue(
    issue: CoCIssue,
    case_number: str = Path(min_length=1, max_length=50),
    identity: dict = Depends(require_authenticated),
):
    approver = identity["name"] or issue.approver
    certificate, error = issue_coc_certificate(case_number, approver)
    if error:
        raise HTTPException(status_code=409, detail=error)
    return certificate


@app.get("/api/v1/cases/{case_number}/coc")
def coc_list(
    case_number: str = Path(min_length=1, max_length=50),
    identity: dict = Depends(require_authenticated),
):
    if not repository_case(case_number):
        raise HTTPException(status_code=404, detail="Case not found")
    return {"items": list_coc_certificates(case_number), "total": len(list_coc_certificates(case_number))}


@app.get("/api/v1/cases/{case_number}/supplier-requests")
def supplier_requests(
    case_number: str = Path(min_length=1, max_length=50),
    identity: dict = Depends(require_authenticated),
):
    if not repository_case(case_number):
        raise HTTPException(status_code=404, detail="Case not found")
    items = list_supplier_requests(case_number)
    return {"items": items, "total": len(items)}


@app.post("/api/v1/supplier-requests/{request_id}/followups")
def supplier_followup(
    followup: SupplierFollowup,
    request_id: int = Path(gt=0),
    identity: dict = Depends(require_authenticated),
):
    if not followup.note.strip():
        raise HTTPException(status_code=422, detail="Follow-up note is required")
    actor = identity["name"] or followup.actor
    if not record_supplier_followup(request_id, actor, followup.note):
        raise HTTPException(status_code=404, detail="Supplier request not found")
    return {"request_id": request_id, "result": "recorded"}


@app.get("/api/v1/tasks")
def tasks(
    assignee: Optional[str] = None,
    status: Optional[str] = None,
    identity: dict = Depends(require_authenticated),
):
    items = list_tasks(assignee=assignee, status=status)
    return {"items": items, "total": len(items)}


@app.post("/api/v1/tasks/{task_id}/complete")
def complete(
    completion: TaskCompletion,
    task_id: int = Path(gt=0),
    identity: dict = Depends(require_authenticated),
):
    actor = identity["name"] or completion.actor
    if not complete_task(task_id, actor):
        raise HTTPException(status_code=404, detail="Task not found")
    return {"task_id": task_id, "status": "Completed"}


@app.get("/api/v1/notifications")
def notifications(identity: dict = Depends(require_authenticated)):
    recipient = identity["name"] or "Alex Morgan"
    items = list_notifications(recipient=recipient)
    unread = len([item for item in items if item["read_at"] is None])
    return {"items": items, "total": len(items), "unread": unread}


@app.post("/api/v1/notifications/{notification_id}/read")
def notification_read(
    identity: dict = Depends(require_authenticated),
    notification_id: int = Path(gt=0),
):
    recipient = identity["name"] or "Alex Morgan"
    if not mark_notification_read(notification_id, recipient):
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"notification_id": notification_id, "status": "Read"}


@app.get("/api/v1/cases/{case_number}/tracker/preview")
def tracker_preview(
    case_number: str = Path(min_length=1, max_length=50),
    identity: dict = Depends(require_authenticated),
):
    preview = get_tracker_preview(case_number)
    if not preview:
        raise HTTPException(status_code=404, detail="Case not found")
    return preview


@app.post("/api/v1/cases/{case_number}/tracker/approve")
def tracker_approve(
    approval: TrackerApproval,
    case_number: str = Path(min_length=1, max_length=50),
    identity: dict = Depends(require_authenticated),
):
    approver = identity["name"] or approval.approver
    preview = approve_tracker_preview(case_number, approver)
    if not preview:
        raise HTTPException(status_code=404, detail="Tracker change set not found")
    return preview


@app.get("/api/v1/search")
def search(
    q: str = Query(min_length=1, max_length=200),
    identity: dict = Depends(require_authenticated),
):
    q = q.lower()
    results = []
    for case in repository_cases():
        if q in case["case_number"].lower() or q in case["customer"].lower():
            results.append({"type": "Case", "title": case["case_number"], "subtitle": case["customer"]})
    for row in repository_bom("20961"):
        if q in row["part"].lower():
            results.append({"type": "Part", "title": row["part"], "subtitle": row["description"]})
    return {"items": results}


@app.get("/api/v1/declarations")
def declarations(identity: dict = Depends(require_authenticated)):
    return {
        "items": [
            {
                "declaration_number": "SYN-DEC-001",
                "type": "RoHS",
                "supplier": "Synthetic Supplier Alpha",
                "part": "SYN-COMP-100",
                "revision": "A",
                "status": "Approved",
                "valid_through": "2027-12-31",
                "coverage": "Exact-part declaration",
            },
            {
                "declaration_number": "SYN-DEC-002",
                "type": "REACH SVHC",
                "supplier": "Synthetic Supplier Alpha",
                "part": "SYN-COMP-100",
                "revision": "A",
                "status": "Approved",
                "valid_through": "2027-12-31",
                "coverage": "Exact-part declaration",
            },
        ],
        "total": 2,
    }
