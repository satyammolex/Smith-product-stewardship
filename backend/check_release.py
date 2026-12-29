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
        "VITE_ENTRA_TENANT_ID",
        "VITE_ENTRA_CLIENT_ID",
        "VITE_ENTRA_API_SCOPE",
    ):
        required(name)

    if os.getenv("VITE_AUTH_MODE", "").strip().lower() != "entra":
        raise RuntimeError("VITE_AUTH_MODE must be entra in production")

    integration_requirements = {
        "GRAPH_MODE": ("graph", "GRAPH_TENANT_ID", "GRAPH_CLIENT_ID", "GRAPH_CLIENT_SECRET", "GRAPH_DRIVE_ID"),
        "SALESFORCE_MODE": ("salesforce", "SALESFORCE_INSTANCE_URL", "SALESFORCE_CLIENT_ID", "SALESFORCE_CLIENT_SECRET"),
        "DATAVERSE_MODE": ("dataverse", "DATAVERSE_TENANT_ID", "DATAVERSE_CLIENT_ID", "DATAVERSE_CLIENT_SECRET", "DATAVERSE_ENVIRONMENT_URL"),
        "POWER_AUTOMATE_MODE": ("power-automate", "POWER_AUTOMATE_TRIGGER_URL"),
    }
    for mode_name, values in integration_requirements.items():
        live_mode = values[0]
        credential_names = values[1:]
        mode_value = os.getenv(mode_name, "local").strip().lower()
        if mode_value not in {"local", live_mode}:
            raise RuntimeError(f"Unsupported mode for {mode_name}")
        if mode_value != "local":
            for credential_name in credential_names:
                required(credential_name)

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
