import os
import sqlite3
from pathlib import Path
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[2]
configured_db_path = os.getenv("DATABASE_PATH")
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DB_PATH = Path(configured_db_path).expanduser() if configured_db_path else PROJECT_ROOT / "stewardship.db"
if not DB_PATH.is_absolute():
    DB_PATH = (PROJECT_ROOT / DB_PATH).resolve()


class PostgresCursor:
    def __init__(self, cursor):
        self.cursor = cursor

    def fetchone(self):
        row = self.cursor.fetchone()
        return PostgresRow(row) if row else None

    def fetchall(self):
        return [PostgresRow(row) for row in self.cursor.fetchall()]

    @property
    def rowcount(self):
        return self.cursor.rowcount

    @property
    def lastrowid(self):
        if not self.rowcount:
            return None
        try:
            row = self.cursor.fetchone()
            return row["id"] if row else None
        except Exception:
            return None


class PostgresRow(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(super().values())[key]
        return super().__getitem__(key)


def postgres_sql(query):
    query = query.replace("INSERT OR IGNORE INTO", "INSERT INTO")
    question_mark_count = query.count("?")
    if question_mark_count:
        query = query.replace("?", "%s")
    if "INSERT INTO supplier_requests" in query:
        query = query.rstrip(";") + " ON CONFLICT DO NOTHING"
    return query


class PostgresConnection:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type:
            self.connection.rollback()
        else:
            self.connection.commit()
        self.connection.close()

    def execute(self, query, params=None):
        cursor = self.connection.execute(postgres_sql(query), params)
        return PostgresCursor(cursor)

    def executemany(self, query, params):
        cursor = None
        for row in params:
            cursor = self.connection.execute(postgres_sql(query), row)
        return PostgresCursor(cursor) if cursor else None

    def close(self):
        self.connection.close()


def connect():
    if DATABASE_URL:
        import psycopg
        psycopg_url = DATABASE_URL.replace("postgresql+psycopg://", "postgresql://", 1)
        if psycopg_url.startswith("postgres://"):
            psycopg_url = psycopg_url.replace("postgres://", "postgresql://", 1)

        connection = psycopg.connect(psycopg_url, row_factory=psycopg.rows.dict_row)
        connection.execute("SET application_name = 'stewardship-one'")
        return PostgresConnection(connection)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def initialize():
    if DATABASE_URL:
        from alembic import command
        from alembic.config import Config

        migrate_on_startup = os.getenv("MIGRATE_ON_STARTUP", "1").strip().lower() in {"1", "true", "yes"}
        if migrate_on_startup:
            project_root = Path(__file__).resolve().parents[2]
            alembic_ini = Path("/app/alembic.ini")
            if not alembic_ini.exists():
                alembic_ini = project_root / "alembic.ini"
            alembic_config = Config(str(alembic_ini))
            migration_dir = Path("/app/alembic")
            if not migration_dir.exists():
                migration_dir = project_root / "backend" / "alembic"
            alembic_config.set_main_option("script_location", str(migration_dir))
            alembic_config.set_main_option("sqlalchemy.url", DATABASE_URL)
            command.upgrade(alembic_config, "head")
        with connect() as db:
            count = db.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
            if count == 0:
                seed(db)
            task_count = db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
            if task_count == 0:
                db.executemany(
                    "INSERT INTO tasks(title, description, case_number, assignee, task_type, due_at, priority, status) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 'Open')",
                    [
                        ("Review unresolved evidence", "Complete RoHS and PFAS evidence review.",
                         "20961", "Alex Morgan", "Evidence Review", "2026-12-29", "High"),
                        ("Follow up with supplier", "Request complete declaration and supplier contact.",
                         "000245", "Jamie Chen", "Supplier Follow-up", "2026-12-30", "Normal"),
                        ("Approve reconciliation", "Review proposed tracker changes.",
                         "20961", "Synthetic Manager", "Tracker Approval", "2026-12-31", "Normal"),
                    ],
                )
            notification_count = db.execute("SELECT COUNT(*) FROM notifications").fetchone()[0]
            if notification_count == 0:
                db.execute(
                    "INSERT INTO notifications(recipient, title, message, case_number) "
                    "VALUES (?, ?, ?, ?)",
                    ("Alex Morgan", "Evidence review required",
                     "Case 20961 has 2 unresolved assessment items.", "20961"),
                )
        return

    with connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS cases (
                case_number TEXT PRIMARY KEY,
                customer TEXT NOT NULL,
                business_unit TEXT NOT NULL,
                owner TEXT NOT NULL,
                stage TEXT NOT NULL,
                status TEXT NOT NULL,
                requested_regulations TEXT NOT NULL,
                finished_goods TEXT NOT NULL,
                opened_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS bom_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_number TEXT NOT NULL,
                part TEXT NOT NULL,
                revision TEXT,
                description TEXT,
                level INTEGER,
                quantity INTEGER,
                supplier TEXT,
                status TEXT,
                FOREIGN KEY(case_number) REFERENCES cases(case_number)
            );
            CREATE TABLE IF NOT EXISTS assessments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_number TEXT NOT NULL,
                part TEXT NOT NULL,
                regulation TEXT NOT NULL,
                status TEXT NOT NULL,
                coverage TEXT NOT NULL,
                review TEXT NOT NULL,
                UNIQUE(case_number, part, regulation),
                FOREIGN KEY(case_number) REFERENCES cases(case_number)
            );
            CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_number TEXT,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS tracker_change_sets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_number TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending Approval',
                approved_by TEXT,
                approved_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(case_number)
            );
            CREATE TABLE IF NOT EXISTS tracker_change_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                change_set_id INTEGER NOT NULL,
                sheet TEXT NOT NULL,
                row_key TEXT NOT NULL,
                field TEXT NOT NULL,
                original_value TEXT,
                proposed_value TEXT,
                reason TEXT NOT NULL,
                source TEXT NOT NULL,
                FOREIGN KEY(change_set_id) REFERENCES tracker_change_sets(id),
                UNIQUE(change_set_id, sheet, row_key, field)
            );
            CREATE TABLE IF NOT EXISTS coc_certificates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                certificate_number TEXT NOT NULL UNIQUE,
                case_number TEXT NOT NULL,
                finished_goods TEXT NOT NULL,
                issued_by TEXT NOT NULL,
                approval_identity TEXT NOT NULL,
                evidence_references TEXT NOT NULL,
                issue_status TEXT NOT NULL,
                issued_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(case_number) REFERENCES cases(case_number)
            );
            CREATE TABLE IF NOT EXISTS suppliers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                vendor_number TEXT,
                email TEXT,
                mas_loc TEXT,
                category TEXT,
                po TEXT,
                buyer TEXT,
                site TEXT,
                UNIQUE(vendor_number)
            );
            CREATE TABLE IF NOT EXISTS supplier_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_number TEXT NOT NULL,
                supplier_id INTEGER NOT NULL,
                part TEXT,
                regulations TEXT NOT NULL,
                request_status TEXT NOT NULL DEFAULT 'Open',
                requested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                due_at TEXT,
                reply_at TEXT,
                evidence_document TEXT,
                FOREIGN KEY(case_number) REFERENCES cases(case_number),
                FOREIGN KEY(supplier_id) REFERENCES suppliers(id)
            );
            CREATE TABLE IF NOT EXISTS supplier_followups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id INTEGER NOT NULL,
                followup_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                actor TEXT NOT NULL,
                note TEXT NOT NULL,
                FOREIGN KEY(request_id) REFERENCES supplier_requests(id)
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                case_number TEXT,
                assignee TEXT NOT NULL,
                task_type TEXT NOT NULL,
                due_at TEXT,
                priority TEXT NOT NULL DEFAULT 'Normal',
                status TEXT NOT NULL DEFAULT 'Open',
                completed_at TEXT,
                FOREIGN KEY(case_number) REFERENCES cases(case_number)
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipient TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                case_number TEXT,
                read_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        migration_version = 1
        applied = db.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?",
            (migration_version,),
        ).fetchone()
        if not applied:
            db.executescript(
                """
                CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status);
                CREATE INDEX IF NOT EXISTS idx_bom_items_case ON bom_items(case_number);
                CREATE INDEX IF NOT EXISTS idx_assessments_case ON assessments(case_number);
                CREATE INDEX IF NOT EXISTS idx_supplier_requests_case ON supplier_requests(case_number);
                CREATE INDEX IF NOT EXISTS idx_supplier_requests_supplier ON supplier_requests(supplier_id);
                CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
                CREATE INDEX IF NOT EXISTS idx_tasks_assignee ON tasks(assignee);
                CREATE INDEX IF NOT EXISTS idx_notifications_recipient ON notifications(recipient);
                CREATE INDEX IF NOT EXISTS idx_notifications_read ON notifications(read_at);
                """
            )
            db.execute(
                "INSERT INTO schema_migrations(version) VALUES (?)",
                (migration_version,),
            )
        count = db.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
        if count == 0:
            seed(db)
        supplier_count = db.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
        if supplier_count == 0:
            db.execute(
                "INSERT INTO suppliers(name, vendor_number, email, mas_loc, category, po, buyer, site) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("Synthetic Supplier Alpha", "SYN-V-100", "supplier.alpha@example.invalid",
                 "SYN-MAS-1", "Electronic Components", "SYN-PO-100", "Synthetic Buyer One", "SYN-SITE-1"),
            )
            supplier_id = db.execute(
                "SELECT id FROM suppliers WHERE vendor_number = 'SYN-V-100'"
            ).fetchone()["id"]
            db.execute(
                "INSERT OR IGNORE INTO supplier_requests("
                "case_number, supplier_id, part, regulations, request_status, due_at"
                ") VALUES (?, ?, ?, ?, 'Open', ?)",
                ("000245", supplier_id, "SYN-COMP-205",
                 "RoHS,REACH SVHC", "2026-12-30"),
            )
        task_count = db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        if task_count == 0:
            db.executemany(
                "INSERT INTO tasks(title, description, case_number, assignee, task_type, due_at, priority, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'Open')",
                [
                    ("Review unresolved evidence", "Complete RoHS and PFAS evidence review.",
                     "20961", "Alex Morgan", "Evidence Review", "2026-12-29", "High"),
                    ("Follow up with supplier", "Request complete declaration and supplier contact.",
                     "000245", "Jamie Chen", "Supplier Follow-up", "2026-12-30", "Normal"),
                    ("Approve reconciliation", "Review proposed tracker changes.",
                     "20961", "Synthetic Manager", "Tracker Approval", "2026-12-31", "Normal"),
                ],
            )
        notification_count = db.execute("SELECT COUNT(*) FROM notifications").fetchone()[0]
        if notification_count == 0:
            db.execute(
                "INSERT INTO notifications(recipient, title, message, case_number) "
                "VALUES (?, ?, ?, ?)",
                ("Alex Morgan", "Evidence review required",
                 "Case 20961 has 2 unresolved assessment items.", "20961"),
            )


def seed(db):
    import json

    cases = [
        ("20961", "Synthetic Aerospace Customer", "Smiths Interconnect", "Alex Morgan",
         "Evidence Review", "In Process",
         ["RoHS", "REACH SVHC", "Annex XVII", "FMD", "IMDS", "TSCA PBT", "EU POPs", "PFAS", "Prop65"],
         ["SYN-FG-001", "SYN-FG-002", "SYN-FG-003"], "2026-10-03", "2026-12-28"),
        ("000245", "Synthetic Test Customer", "Smiths Interconnect", "Jamie Chen",
         "Supplier Request", "In Process",
         ["RoHS", "REACH SVHC"], ["SYN-FG-104"], "2026-11-12", "2026-12-27"),
    ]
    db.executemany(
        "INSERT INTO cases VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(n, c, bu, o, st, s, json.dumps(r), json.dumps(f), opened, updated)
         for n, c, bu, o, st, s, r, f, opened, updated in cases],
    )
    db.executemany(
        "INSERT INTO bom_items(case_number, part, revision, description, level, quantity, supplier, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("20961", "SYN-COMP-100", "A", "Synthetic connector shell", 1, 2, "Synthetic Supplier Alpha", "Exact evidence"),
            ("20961", "SYN-COMP-100", "A", "Synthetic connector shell", 2, 4, "Synthetic Supplier Alpha", "Exact evidence"),
            ("20961", "SYN-COMP-205", "C", "Synthetic terminal", 2, 8, "Unknown", "Pending Review"),
            ("20961", "SYN-COMP-311", "B", "Synthetic contact plating", 3, 16, "Synthetic Supplier Beta", "Material evidence"),
        ],
    )
    db.executemany(
        "INSERT INTO assessments(case_number, part, regulation, status, coverage, review) VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("20961", "SYN-COMP-100", "RoHS", "Compliant", "Exact-part declaration", "Approved"),
            ("20961", "SYN-COMP-100", "REACH SVHC", "Compliant", "Exact-part declaration", "Approved"),
            ("20961", "SYN-COMP-205", "RoHS", "Pending Review", "Missing declaration", "Required"),
            ("20961", "SYN-COMP-311", "PFAS", "Pending Review", "Material-level evidence", "Required"),
        ],
    )
    db.execute(
        "INSERT OR IGNORE INTO suppliers(name, vendor_number, email, mas_loc, category, po, buyer, site) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        ("Synthetic Supplier Alpha", "SYN-V-100", "supplier.alpha@example.invalid",
         "SYN-MAS-1", "Electronic Components", "SYN-PO-100", "Synthetic Buyer One", "SYN-SITE-1"),
    )
    supplier_id = db.execute(
        "SELECT id FROM suppliers WHERE vendor_number = 'SYN-V-100'"
    ).fetchone()["id"]
    db.execute(
        "INSERT OR IGNORE INTO supplier_requests("
        "case_number, supplier_id, part, regulations, request_status, due_at"
        ") VALUES (?, ?, ?, ?, 'Open', ?)",
        ("000245", supplier_id, "SYN-COMP-205",
         "RoHS,REACH SVHC", "2026-12-30"),
    )


def list_cases(search=None, status=None):
    import json

    query = "SELECT * FROM cases WHERE 1=1"
    params = []
    if search:
        query += " AND (lower(case_number) LIKE ? OR lower(customer) LIKE ?)"
        params += [f"%{search.lower()}%", f"%{search.lower()}%"]
    if status:
        query += " AND lower(status) = ?"
        params.append(status.lower())
    with connect() as db:
        rows = db.execute(query + " ORDER BY case_number", params).fetchall()
    return [
        {
            "case_number": r["case_number"],
            "customer": r["customer"],
            "business_unit": r["business_unit"],
            "owner": r["owner"],
            "stage": r["stage"],
            "status": r["status"],
            "requested_regulations": (
                r["requested_regulations"]
                if isinstance(r["requested_regulations"], list)
                else json.loads(r["requested_regulations"])
            ),
            "finished_goods": (
                r["finished_goods"]
                if isinstance(r["finished_goods"], list)
                else json.loads(r["finished_goods"])
            ),
            "opened_at": r["opened_at"],
            "updated_at": r["updated_at"],
        }
        for r in rows
    ]


def get_case(case_number):
    for case in list_cases():
        if case["case_number"] == case_number:
            return case
    return None


def get_bom(case_number):
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM bom_items WHERE case_number = ? ORDER BY level, id",
            (case_number,),
        ).fetchall()
    items = [
        {"part": r["part"], "revision": r["revision"], "description": r["description"],
         "level": r["level"], "quantity": r["quantity"], "supplier": r["supplier"], "status": r["status"]}
        for r in rows
    ]
    return items


def get_assessments(case_number):
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM assessments WHERE case_number = ? ORDER BY part, regulation",
            (case_number,),
        ).fetchall()
    return [
        {"part": r["part"], "regulation": r["regulation"], "status": r["status"],
         "coverage": r["coverage"], "review": r["review"]}
        for r in rows
    ]


def update_assessment(case_number, part, regulation, review, actor):
    with connect() as db:
        cursor = db.execute(
            "UPDATE assessments SET review = ?, status = CASE WHEN ? = 'Approved' THEN 'Compliant' ELSE status END "
            "WHERE case_number = ? AND part = ? AND regulation = ?",
            (review, review, case_number, part, regulation),
        )
        if cursor.rowcount == 0:
            return False
        db.execute(
            "INSERT INTO audit_events(case_number, action, actor, detail) VALUES (?, ?, ?, ?)",
            (case_number, "evidence_review", actor, f"{part}/{regulation}: {review}"),
        )
    return True


def get_tracker_preview(case_number):
    case = get_case(case_number)
    if not case:
        return None
    with connect() as db:
        change_set = db.execute(
            "SELECT * FROM tracker_change_sets WHERE case_number = ?",
            (case_number,),
        ).fetchone()
        if not change_set:
            cursor = db.execute(
                "INSERT INTO tracker_change_sets(case_number) VALUES (?)"
                + (" RETURNING id" if DATABASE_URL else ""),
                (case_number,),
            )
            change_set_id = cursor.lastrowid
            items = [
                ("Components", f"{case_number}|SYN-COMP-100|A", "Review Status",
                 "Pending", "In Review", "Synthetic evidence is awaiting final review", "Case 20961 evidence matrix"),
                ("Components", f"{case_number}|SYN-COMP-205|C", "Compliance Status",
                 "Missing", "Pending Review", "No supported exact-part declaration was found", "Synthetic declaration library"),
                ("Master Tracker", f"{case_number}|SYN-FG-001", "Owner",
                 None, case["owner"], "Add missing synthetic case assignment", "Synthetic case record"),
            ]
            db.executemany(
                "INSERT INTO tracker_change_items(change_set_id, sheet, row_key, field, original_value, proposed_value, reason, source) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(change_set_id, *item) for item in items],
            )
            change_set = db.execute(
                "SELECT * FROM tracker_change_sets WHERE id = ?",
                (change_set_id,),
            ).fetchone()
        else:
            change_set_id = change_set["id"]
        rows = db.execute(
            "SELECT * FROM tracker_change_items WHERE change_set_id = ? ORDER BY id",
            (change_set_id,),
        ).fetchall()
    return {
        "case_number": case_number,
        "status": change_set["status"],
        "approved_by": change_set["approved_by"],
        "approved_at": change_set["approved_at"],
        "items": [
            {
                "sheet": r["sheet"],
                "row_key": r["row_key"],
                "field": r["field"],
                "original_value": r["original_value"],
                "proposed_value": r["proposed_value"],
                "reason": r["reason"],
                "source": r["source"],
            }
            for r in rows
        ],
    }


def approve_tracker_preview(case_number, approved_by):
    with connect() as db:
        cursor = db.execute(
            "UPDATE tracker_change_sets SET status = 'Approved', approved_by = ?, approved_at = CURRENT_TIMESTAMP "
            "WHERE case_number = ?",
            (approved_by, case_number),
        )
        if cursor.rowcount == 0:
            return None
        db.execute(
            "INSERT INTO audit_events(case_number, action, actor, detail) VALUES (?, 'tracker_approval', ?, 'Approved reconciliation change set')",
            (case_number, approved_by),
        )
    return get_tracker_preview(case_number)


def list_coc_certificates(case_number=None):
    import json

    query = "SELECT * FROM coc_certificates"
    params = []
    if case_number:
        query += " WHERE case_number = ?"
        params.append(case_number)
    with connect() as db:
        rows = db.execute(query + " ORDER BY id DESC", params).fetchall()
    return [
        {
            "certificate_number": r["certificate_number"],
            "case_number": r["case_number"],
            "finished_goods": (
                r["finished_goods"]
                if isinstance(r["finished_goods"], list)
                else json.loads(r["finished_goods"])
            ),
            "issued_by": r["issued_by"],
            "approval_identity": r["approval_identity"],
            "evidence_references": (
                r["evidence_references"]
                if isinstance(r["evidence_references"], list)
                else json.loads(r["evidence_references"])
            ),
            "issue_status": r["issue_status"],
            "issued_at": r["issued_at"],
        }
        for r in rows
    ]


def issue_coc_certificate(case_number, approver):
    case = get_case(case_number)
    if not case:
        return None, "Case not found"
    assessments = get_assessments(case_number)
    if not assessments:
        return None, "No evidence assessment matrix exists"
    unresolved = [item for item in assessments if item["review"] != "Approved"]
    if unresolved:
        return None, "Unverified or unresolved evidence"
    import json

    evidence_references = [
        f"{item['part']}/{item['regulation']}:{item['coverage']}"
        for item in assessments
    ]
    certificate_number = f"SYN-CoC-{case_number}-001"
    with connect() as db:
        existing = db.execute(
            "SELECT certificate_number FROM coc_certificates "
            "WHERE case_number = ? AND issue_status = 'Issued' ORDER BY id DESC LIMIT 1",
            (case_number,),
        ).fetchone()
        if existing:
            certificate_number = existing["certificate_number"]
        else:
            db.execute(
                "INSERT INTO coc_certificates("
                "certificate_number, case_number, finished_goods, issued_by, approval_identity, "
                "evidence_references, issue_status"
                ") VALUES (?, ?, ?, ?, ?, ?, 'Issued')",
                (
                    certificate_number,
                    case_number,
                    json.dumps(case["finished_goods"]),
                    approver,
                    approver,
                    json.dumps(evidence_references),
                ),
            )
            db.execute(
                "INSERT INTO audit_events(case_number, action, actor, detail) "
                "VALUES (?, 'coc_issued', ?, ?)",
                (case_number, approver, certificate_number),
            )
    return next(
        (item for item in list_coc_certificates(case_number)
         if item["certificate_number"] == certificate_number),
        None,
    ), None


def list_supplier_requests(case_number=None):
    query = """
        SELECT r.*, s.name AS supplier_name, s.vendor_number, s.email, s.mas_loc,
               s.category, s.po, s.buyer, s.site
        FROM supplier_requests r
        JOIN suppliers s ON s.id = r.supplier_id
    """
    params = []
    if case_number:
        query += " WHERE r.case_number = ?"
        params.append(case_number)
    with connect() as db:
        rows = db.execute(query + " ORDER BY r.requested_at DESC", params).fetchall()
    return [
        {
            "id": r["id"],
            "case_number": r["case_number"],
            "supplier": r["supplier_name"],
            "vendor_number": r["vendor_number"],
            "email": r["email"],
            "mas_loc": r["mas_loc"],
            "category": r["category"],
            "po": r["po"],
            "buyer": r["buyer"],
            "site": r["site"],
            "part": r["part"],
            "regulations": r["regulations"].split(","),
            "status": r["request_status"],
            "requested_at": r["requested_at"],
            "due_at": r["due_at"],
            "reply_at": r["reply_at"],
            "evidence_document": r["evidence_document"],
        }
        for r in rows
    ]


def record_supplier_followup(request_id, actor, note):
    with connect() as db:
        request = db.execute(
            "SELECT case_number FROM supplier_requests WHERE id = ?",
            (request_id,),
        ).fetchone()
        if not request:
            return False
        db.execute(
            "INSERT INTO supplier_followups(request_id, actor, note) VALUES (?, ?, ?)",
            (request_id, actor, note),
        )
        db.execute(
            "INSERT INTO audit_events(case_number, action, actor, detail) "
            "VALUES (?, 'supplier_followup', ?, ?)",
            (request["case_number"], actor, f"Request {request_id}: {note}"),
        )
    return True


def list_tasks(assignee=None, status=None):
    query = "SELECT * FROM tasks WHERE 1=1"
    params = []
    if assignee:
        query += " AND assignee = ?"
        params.append(assignee)
    if status:
        query += " AND status = ?"
        params.append(status)
    with connect() as db:
        rows = db.execute(query + " ORDER BY due_at, priority DESC, id", params).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "description": r["description"],
            "case_number": r["case_number"],
            "assignee": r["assignee"],
            "task_type": r["task_type"],
            "due_at": r["due_at"],
            "priority": r["priority"],
            "status": r["status"],
            "completed_at": r["completed_at"],
        }
        for r in rows
    ]


def complete_task(task_id, actor):
    with connect() as db:
        cursor = db.execute(
            "UPDATE tasks SET status = 'Completed', completed_at = CURRENT_TIMESTAMP "
            "WHERE id = ?",
            (task_id,),
        )
        if cursor.rowcount == 0:
            return False
        task = db.execute("SELECT case_number, title FROM tasks WHERE id = ?", (task_id,)).fetchone()
        db.execute(
            "INSERT INTO audit_events(case_number, action, actor, detail) "
            "VALUES (?, 'task_completed', ?, ?)",
            (task["case_number"], actor, task["title"]),
        )
    return True


def list_notifications(recipient=None):
    query = "SELECT * FROM notifications WHERE 1=1"
    params = []
    if recipient:
        query += " AND recipient = ?"
        params.append(recipient)
    with connect() as db:
        rows = db.execute(query + " ORDER BY created_at DESC, id DESC", params).fetchall()
    return [
        {
            "id": r["id"],
            "recipient": r["recipient"],
            "title": r["title"],
            "message": r["message"],
            "case_number": r["case_number"],
            "read_at": r["read_at"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def mark_notification_read(notification_id, recipient):
    with connect() as db:
        cursor = db.execute(
            "UPDATE notifications SET read_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND recipient = ?",
            (notification_id, recipient),
        )
    return cursor.rowcount > 0


def record_flow_trigger(case_number, actor, action, flow_run_id, source):
    with connect() as db:
        db.execute(
            "INSERT INTO audit_events(case_number, action, actor, detail) "
            "VALUES (?, 'power_automate_trigger', ?, ?)",
            (
                case_number,
                actor,
                f"{action}: {flow_run_id} ({source})",
            ),
        )
