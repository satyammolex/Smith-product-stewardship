import argparse
import json
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.main import app


OUTPUT = PROJECT_ROOT / "docs" / "openapi.json"


def export_contract(check: bool = False) -> int:
    contract = app.openapi()
    rendered = json.dumps(contract, indent=2, sort_keys=True) + "\n"

    if check:
        if not OUTPUT.exists():
            print(f"Missing OpenAPI contract: {OUTPUT}")
            return 1
        existing = OUTPUT.read_text(encoding="utf-8")
        if existing != rendered:
            print(f"OpenAPI contract is stale: {OUTPUT}")
            return 1
        print(f"OpenAPI contract is current: {OUTPUT}")
        return 0

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(rendered, encoding="utf-8")
    print(f"OpenAPI contract written: {OUTPUT}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export or verify the Stewardship One OpenAPI contract.")
    parser.add_argument("--check", action="store_true", help="Fail if docs/openapi.json is stale.")
    args = parser.parse_args()
    raise SystemExit(export_contract(check=args.check))
