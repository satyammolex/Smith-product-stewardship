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

Optional:

- Entra tenant, client, issuer, JWKS, and role variables
- Microsoft Graph and SharePoint credentials
- Salesforce credentials
- Dataverse credentials
- Power Automate HTTPS trigger URL

The backend applies the Alembic schema migration during initialization. PostgreSQL 16 is provided locally through Docker Compose. The frontend exposes HTTP headers for frame, MIME, and referrer protection and proxies `/api/` to the backend.

TLS should terminate at a reverse proxy or platform ingress. The application container sets forwarded-header handling for trusted proxy deployments.
