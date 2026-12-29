import argparse
import csv
import json
import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from app.repository import DB_PATH, initialize


REGULATION_COLUMNS = {
    "RoHS": "RoHS Status",
    "REACH SVHC": "REACH SVHC Status",
    "FMD/IMDS": "FMD/IMDS Status",
    "TSCA PBT": "TSCA PBT",
    "EU POPs": "Eu POPs",
    "PFAS": "PFAS",
    "Prop65": "Prop65",
}


def parse_date(value):
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%d-%b-%y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    return value


def fill_segment(rows):
    for row in rows:
        for field in ("Case Number", "BU", "Case Status", "Case Owner", "Case Open Date", "Case Closed Date"):
            if row[field].strip():
                break
        yield row


def load_source_rows(source):
    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"Case Number", "BU", "Case Status", "Case Owner", "Part Number"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing required CSV columns: {', '.join(sorted(missing))}")
        return reader.fieldnames, list(reader)


def import_csv(source: Path, database: Path):
    fieldnames, rows = load_source_rows(source)
    segment = {}
    filled_rows = []

    for row in rows:
        for field in ("Case Number", "BU", "Case Status", "Case Owner", "Case Open Date", "Case Closed Date"):
            value = (row.get(field) or "").strip()
            if value:
                segment[field] = value
            elif field in segment:
                row[field] = segment[field]

        if not row.get("Case Number"):
            continue
        filled_rows.append(row)

    database.parent.mkdir(parents=True, exist_ok=True)
    initialize()

    case_rows = {}
    bom_rows = []
    assessment_rows = []
    regulation_requests = {}

    for row in filled_rows:
        case_number = row["Case Number"].strip()
        bu = row["BU"].strip() or "Unknown"
        status = row["Case Status"].strip() or "Unknown"
        owner = row["Case Owner"].strip() or "Unassigned"
        opened = parse_date(row["Case Open Date"])
        closed = parse_date(row["Case Closed Date"])
        part_number = row["Part Number"].strip()

        if case_number not in case_rows:
            case_rows[case_number] = {
                "customer": f"{bu} Customer",
                "business_unit": bu,
                "owner": owner,
                "stage": "Evidence Review" if status not in {"Completed", "Closed"} else "Completed",
                "status": status,
                "finished_goods": [],
                "opened_at": opened or "",
                "updated_at": closed or opened or "",
            }

        case = case_rows[case_number]
        if row["Part Type"].strip().lower() in {"finished good", "finished goods"} and part_number:
            if part_number not in case["finished_goods"]:
                case["finished_goods"].append(part_number)

        part_type = row["Part Type"].strip()
        level = 1 if part_type.lower() == "finished good" else 2 if part_type.lower() == "sub assembly" else 3
        if part_number:
            bom_rows.append(
                (
                    case_number,
                    part_number,
                    row["Description"].strip(),
                    level,
                    row["Supplier Name"].strip(),
                    row["Part Status"].strip(),
                )
            )

        for regulation, status_column in REGULATION_COLUMNS.items():
            raw_status = row.get(status_column, "").strip()
            if not raw_status:
                continue
            regulation_requests.setdefault(case_number, set()).add(regulation)
            normalized = raw_status.lower()
            if "compliant" in normalized or "not contained" in normalized or "no scope" in normalized:
                review = "Approved"
                evidence_status = "Compliant"
            elif "missing" in normalized:
                review = "Required"
                evidence_status = "Pending Review"
            elif "in progress" in normalized:
                review = "Pending Review"
                evidence_status = "Pending Review"
            else:
                review = "Pending Review"
                evidence_status = raw_status
            assessment_rows.append(
                (
                    case_number,
                    part_number or "Unknown",
                    regulation,
                    evidence_status,
                    "Imported master list",
                    review,
                )
            )

    with sqlite3.connect(database) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(
            """
            DELETE FROM tracker_change_items;
            DELETE FROM tracker_change_sets;
            DELETE FROM coc_certificates;
            DELETE FROM supplier_followups;
            DELETE FROM supplier_requests;
            DELETE FROM notifications;
            DELETE FROM tasks;
            DELETE FROM audit_events;
            DELETE FROM assessments;
            DELETE FROM bom_items;
            DELETE FROM suppliers;
            DELETE FROM cases;
            DROP TABLE IF EXISTS master_list_rows;
            CREATE TABLE master_list_rows (
                id INTEGER PRIMARY KEY,
                source_row_id TEXT,
                case_number TEXT,
                source_json TEXT NOT NULL
            );
            """
        )

        for case_number, case in case_rows.items():
            regulations = sorted(regulation_requests.get(case_number, set()))
            db.execute(
                "INSERT INTO cases("
                "case_number, customer, business_unit, owner, stage, status, "
                "requested_regulations, finished_goods, opened_at, updated_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    case_number,
                    case["customer"],
                    case["business_unit"],
                    case["owner"],
                    case["stage"],
                    case["status"],
                    json.dumps(regulations),
                    json.dumps(case["finished_goods"]),
                    case["opened_at"],
                    case["updated_at"],
                ),
            )

        db.executemany(
            "INSERT INTO bom_items(case_number, part, description, level, supplier, status) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [(case, part, desc, level, supplier, status) for case, part, desc, level, supplier, status in bom_rows],
        )

        seen_assessments = set()
        for assessment in assessment_rows:
            key = assessment[:3]
            if key in seen_assessments:
                continue
            seen_assessments.add(key)
            db.execute(
                "INSERT OR IGNORE INTO assessments("
                "case_number, part, regulation, status, coverage, review"
                ") VALUES (?, ?, ?, ?, ?, ?)",
                assessment,
            )

        db.executemany(
            "INSERT INTO master_list_rows(source_row_id, case_number, source_json) VALUES (?, ?, ?)",
            [
                (
                    row.get("ID", ""),
                    row["Case Number"].strip(),
                    json.dumps({key: row.get(key, "") for key in fieldnames}, ensure_ascii=False),
                )
                for row in filled_rows
            ],
        )

    return {
        "cases": len(case_rows),
        "bom_rows": len(bom_rows),
        "assessments": len(seen_assessments),
        "raw_rows": len(filled_rows),
    }


def main():
    parser = argparse.ArgumentParser(description="Import the Master List CSV into SQLite.")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--database", type=Path, default=DB_PATH)
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()

    source = args.source.expanduser().resolve()
    database = args.database.expanduser().resolve()
    if not source.exists():
        raise SystemExit(f"Source CSV not found: {source}")

    if not args.confirm:
        answer = input(
            f"Replace data in {database} with {source}? [y/N]: "
        ).strip().lower()
        if answer not in {"y", "yes"}:
            raise SystemExit("Import cancelled.")

    backup = None
    if database.exists():
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = database.with_name(f"{database.name}.backup-{timestamp}")
        shutil.copy2(database, backup)

    counts = import_csv(source, database)
    print(json.dumps({"database": str(database), "backup": str(backup) if backup else None, **counts}, indent=2))


if __name__ == "__main__":
    main()
