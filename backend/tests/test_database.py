import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.repository import DB_PATH, connect, initialize


def test_database_schema_is_migrated_and_indexed():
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
    initialize()
    initialize()

    with connect() as db:
        assert db.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 2
        assert db.execute(
            "SELECT COUNT(*) FROM schema_migrations"
        ).fetchone()[0] == 1


def test_reset_database_returns_synthetic_seed_state():
    from reset_database import reset_database

    reset_database()

    assert DB_PATH.exists()
    with connect() as db:
        assert db.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 2
        assert db.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0] >= 1
