# Deployment

## Local Docker deployment

1. Copy `.env.example` to `.env`.
2. Set `POSTGRES_PASSWORD` to a strong, unique value.
3. Start the stack:

```bash
docker compose up --build -d
```

4. Open `http://localhost:5173`.

## Production configuration

Set secrets in a managed secret store or deployment platform rather than committing `.env`.

Required:

- `POSTGRES_PASSWORD`
- `DATABASE_URL` for an externally managed PostgreSQL database
- `ENTRA_REQUIRED_ROLE` when `AUTH_MODE=entra`

Optional:

- Entra tenant, client, issuer, JWKS, and role variables
- Microsoft Graph and SharePoint credentials
- Salesforce credentials
- Dataverse credentials
- Power Automate HTTPS trigger URL
- Frontend `VITE_AUTH_MODE=entra`, tenant, client, API scope, and redirect URI for Microsoft sign-in

The backend applies the Alembic schema migration during initialization. PostgreSQL 16 is provided locally through Docker Compose. The frontend exposes HTTP headers for frame, MIME, and referrer protection and proxies `/api/` to the backend.

TLS should terminate at a reverse proxy or platform ingress. The application container sets forwarded-header handling for trusted proxy deployments.

Production Docker deployments default to Entra authentication. `AUTH_MODE=local` is rejected when `APP_ENV=production`, and Entra startup requires tenant ID, client ID, and an application role. PostgreSQL is bound to host loopback for local Compose access rather than all network interfaces.

Use `scripts/pg-backup.sh` to create a PostgreSQL custom-format backup and `scripts/pg-restore.sh <backup.dump>` for an approved restore. Never run restore against a live database without a rollback window and verified backup.

## Security controls

Configure these values explicitly for production:

- `CORS_ALLOWED_ORIGINS`: comma-separated HTTPS origins allowed to call the API
- `MAX_REQUEST_BYTES`: maximum request body size
- `RATE_LIMIT_REQUESTS`: requests allowed per client within the rate-window
- `RATE_LIMIT_WINDOW_SECONDS`: rate-limit window in seconds

The API adds browser security headers, rejects oversized request bodies, limits per-client request volume, hides OpenAPI documentation in production, and restricts CORS and HTTP methods. Production deployments must enforce HTTPS and use a secrets manager.
