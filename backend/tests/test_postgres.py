import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.repository import connect, initialize


pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL", "").strip(),
    reason="PostgreSQL integration test",
)


def test_postgres_migration_and_seed():
    initialize()

    with connect() as db:
        migration = db.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()
        case_count = db.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
        supplier_count = db.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]

    assert migration["version_num"] == "20261229_0001"
    assert case_count == 2
    assert supplier_count >= 1


def test_postgres_foreign_keys_are_enforced():
    initialize()

    import psycopg

    with pytest.raises(psycopg.IntegrityError):
        with connect() as db:
            db.execute(
                "INSERT INTO bom_items(case_number, part) VALUES (?, ?)",
                ("NOT-A-CASE", "SYN-INVALID"),
            )
