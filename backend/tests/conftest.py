import os
from pathlib import Path


if os.getenv("DATABASE_URL", "").strip():
    os.environ.pop("DATABASE_PATH", None)
else:
    TEST_DB_DIR = Path(os.getenv("TMPDIR", "/tmp")) / "stewardship-tests"
    TEST_DB_DIR.mkdir(parents=True, exist_ok=True)
    TEST_DB_PATH = TEST_DB_DIR / "stewardship.db"
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    os.environ["DATABASE_PATH"] = str(TEST_DB_PATH)
