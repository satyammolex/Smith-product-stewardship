import os
import time

import httpx
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


JWKS_CACHE_TTL_SECONDS = 3600
_jwks_cache = {"value": None, "expires_at": 0.0}
bearer_scheme = HTTPBearer(auto_error=False)


def auth_mode() -> str:
    return os.getenv("AUTH_MODE", "local").strip().lower()


def validate_auth_configuration() -> None:
    mode = auth_mode()
    environment = os.getenv("APP_ENV", "local").strip().lower()

    if environment == "production" and mode == "local":
        raise RuntimeError("AUTH_MODE=local is prohibited in production")

    if mode == "entra":
        missing = [
            name
            for name, value in (
                ("ENTRA_TENANT_ID", os.getenv("ENTRA_TENANT_ID", "").strip()),
                ("ENTRA_CLIENT_ID", os.getenv("ENTRA_CLIENT_ID", "").strip()),
                ("ENTRA_REQUIRED_ROLE", os.getenv("ENTRA_REQUIRED_ROLE", "").strip()),
            )
            if not value
        ]
        if missing:
            raise RuntimeError(
                "Missing Microsoft Entra configuration: " + ", ".join(missing)
            )


def _get_jwks(jwks_uri: str) -> dict:
    now = time.monotonic()
    if _jwks_cache["value"] and now < _jwks_cache["expires_at"]:
        return _jwks_cache["value"]

    try:
        response = httpx.get(jwks_uri, timeout=10.0)
        response.raise_for_status()
        value = response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Unable to retrieve identity signing keys") from exc

    _jwks_cache["value"] = value
    _jwks_cache["expires_at"] = now + JWKS_CACHE_TTL_SECONDS
    return value


def require_authenticated(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    mode = auth_mode()
    environment = os.getenv("APP_ENV", "local").strip().lower()
    if environment == "production" and mode == "local":
        raise HTTPException(status_code=503, detail="Production authentication is not configured")

    if mode == "local":
        return {
            "subject": "local-demo",
            "name": None,
            "roles": ["Demo"],
        }

    tenant_id = os.getenv("ENTRA_TENANT_ID", "").strip()
    client_id = os.getenv("ENTRA_CLIENT_ID", "").strip()
    jwks_uri = os.getenv("ENTRA_JWKS_URI", "").strip()
    required_role = os.getenv("ENTRA_REQUIRED_ROLE", "").strip()
    if not tenant_id or not client_id or not required_role:
        raise HTTPException(status_code=503, detail="Microsoft Entra ID is not configured")

    if not credentials:
        raise HTTPException(status_code=401, detail="Bearer access token is required")

    token = credentials.credentials.strip()
    jwks_uri = jwks_uri or f"https://login.microsoftonline.com/{tenant_id}/discovery/v2.0/keys"
    try:
        jwks = _get_jwks(jwks_uri)
        header = jwt.get_unverified_header(token)
        signing_key = jwt.PyJWK.from_dict(
            next(key for key in jwks.get("keys", []) if key.get("kid") == header.get("kid"))
        )
        issuer = os.getenv(
            "ENTRA_ISSUER",
            f"https://login.microsoftonline.com/{tenant_id}/v2.0",
        )
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=client_id,
            issuer=issuer,
        )
    except StopIteration as exc:
        raise HTTPException(status_code=401, detail="Access token signing key is unavailable") from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired access token") from exc

    roles = claims.get("roles")
    if isinstance(roles, str):
        roles = [roles]
    elif not isinstance(roles, list):
        roles = []

    if required_role not in roles:
        raise HTTPException(status_code=403, detail="Required application role is missing")

    return {
        "subject": claims.get("sub") or claims.get("oid"),
        "name": claims.get("name") or claims.get("preferred_username"),
        "roles": roles,
    }
