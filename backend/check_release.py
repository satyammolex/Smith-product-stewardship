import os
import sys


def required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required production setting: {name}")
    return value


def check_release() -> None:
    app_env = os.getenv("APP_ENV", "").strip().lower()
    if app_env != "production":
        raise RuntimeError("APP_ENV must be production")

    auth_mode = os.getenv("AUTH_MODE", "").strip().lower()
    if auth_mode != "entra":
        raise RuntimeError("AUTH_MODE must be entra in production")

    for name in (
        "DATABASE_URL",
        "ENTRA_TENANT_ID",
        "ENTRA_CLIENT_ID",
        "ENTRA_REQUIRED_ROLE",
        "CORS_ALLOWED_ORIGINS",
    ):
        required(name)

    cors_origins = os.getenv("CORS_ALLOWED_ORIGINS", "")
    for origin in cors_origins.split(","):
        origin = origin.strip()
        if not origin.startswith("https://"):
            raise RuntimeError("CORS_ALLOWED_ORIGINS must contain HTTPS origins only")

    database_url = os.getenv("DATABASE_URL", "")
    if not database_url.startswith(("postgresql://", "postgresql+psycopg://")):
        raise RuntimeError("DATABASE_URL must use PostgreSQL")


if __name__ == "__main__":
    try:
        check_release()
    except RuntimeError as exc:
        print(f"Release check failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
    print("Production release configuration is valid.")
