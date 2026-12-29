import argparse
import os
from pathlib import Path

from app.repository import DB_PATH, initialize


def reset_database() -> Path:
    if os.getenv("DATABASE_URL", "").strip():
        from alembic import command
        from alembic.config import Config

        project_root = Path(__file__).resolve().parents[1]
        config = Config(str(project_root / "alembic.ini"))
        config.set_main_option("script_location", str(project_root / "backend" / "alembic"))
        config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        return Path(os.environ["DATABASE_URL"])
    if DB_PATH.exists():
        DB_PATH.unlink()
    initialize()
    return DB_PATH


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reset the local SQLite database with synthetic seed data.")
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Reset the database without prompting.",
    )
    args = parser.parse_args()

    if not args.confirm:
        answer = input(f"Reset {DB_PATH}? [y/N]: ").strip().lower()
        if answer not in {"y", "yes"}:
            raise SystemExit("Database reset cancelled.")

    print(f"Database reset: {reset_database()}")
