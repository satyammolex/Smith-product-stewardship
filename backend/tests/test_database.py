import sqlite3
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.repository import DB_PATH, connect, initialize


def test_database_schema_is_migrated_and_indexed():
    if os.getenv("DATABASE_URL", "").strip():
        pytest.skip("SQLite-specific schema test")
    initialize()

    with connect() as db:
        migration = db.execute(
            "SELECT version FROM schema_migrations WHERE version = 1"
        ).fetchone()
        indexes = {
            row["name"]
            for row in db.execute("PRAGMA index_list('cases')")
        }

    assert migration["version"] == 1
    assert "idx_cases_status" in indexes


def test_database_enforces_foreign_keys():
    if os.getenv("DATABASE_URL", "").strip():
        pytest.skip("Covered by the PostgreSQL integration job")
    initialize()

    try:
        with connect() as db:
            db.execute(
                "INSERT INTO bom_items(case_number, part) VALUES (?, ?)",
                ("NOT-A-CASE", "SYN-INVALID"),
            )
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("Foreign-key enforcement accepted an orphan BOM item")


def test_initialize_is_idempotent():
    if os.getenv("DATABASE_URL", "").strip():
        pytest.skip("SQLite-specific migration table test")
    initialize()
    initialize()

    with connect() as db:
        assert db.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 2
        assert db.execute(
            "SELECT COUNT(*) FROM schema_migrations"
        ).fetchone()[0] == 1


def test_reset_database_returns_synthetic_seed_state():
    if os.getenv("DATABASE_URL", "").strip():
        pytest.skip("Covered by the PostgreSQL integration job")
    from reset_database import reset_database

    reset_database()

    assert DB_PATH.exists()
    with connect() as db:
        assert db.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 2
        assert db.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0] >= 1


def test_master_list_import_handles_optional_columns(tmp_path):
    if os.getenv("DATABASE_URL", "").strip():
        pytest.skip("PostgreSQL import is covered separately")

    from import_master_list import import_csv

    source = tmp_path / "master.csv"
    source.write_text(
        "Case Number,BU,Case Status,Case Owner,Part Number,Part Type,Description,"
        "Supplier Name,Part Status,RoHS Status\n"
        "CASE-100,BU 1,Open,Alice,PART-1,Sub Assembly,Main board,Vendor A,Active,Compliant\n",
        encoding="utf-8",
    )
    database = tmp_path / "import.db"

    counts = import_csv(source, database)

    assert counts == {
        "cases": 1,
        "bom_rows": 1,
        "assessments": 1,
        "raw_rows": 1,
    }
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        assert db.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM bom_items").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM assessments").fetchone()[0] == 1
