# Production Release Checklist

## 1. Configuration gate

- [ ] Set `APP_ENV=production`
- [ ] Set `AUTH_MODE=entra`
- [ ] Set `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_REQUIRED_ROLE`
- [ ] Configure frontend `VITE_ENTRA_TENANT_ID`, `VITE_ENTRA_CLIENT_ID`, `VITE_ENTRA_API_SCOPE`, and redirect URI
- [ ] Set `DATABASE_URL` to managed PostgreSQL
- [ ] Set `CORS_ALLOWED_ORIGINS` to explicit HTTPS origins
- [ ] Store secrets in a managed secrets platform
- [ ] Remove development credentials and demo triggers

Run:

```bash
APP_ENV=production \
AUTH_MODE=entra \
DATABASE_URL=postgresql+psycopg://... \
ENTRA_TENANT_ID=... \
ENTRA_CLIENT_ID=... \
ENTRA_REQUIRED_ROLE=Stewardship.Writer \
CORS_ALLOWED_ORIGINS=https://app.example.com \
python backend/check_release.py
```

## 2. Database readiness

- [ ] Back up PostgreSQL and verify restoreability
- [ ] Run `alembic upgrade head` in a controlled migration step
- [ ] Verify migration revision and required indexes
- [ ] Confirm foreign-key enforcement and application connectivity
- [ ] Prepare the migration downgrade command and rollback owner

## 3. Security readiness

- [ ] Entra app registration and redirect URIs approved
- [ ] Application role assignment tested
- [ ] TLS certificates and HTTPS redirects verified
- [ ] Trusted reverse proxy forwarding configured
- [ ] CORS, rate limits, request limits, and security headers verified
- [ ] Integration credentials use least privilege
- [ ] Secrets never appear in logs or CI output

## 4. Integration readiness

- [ ] SharePoint/Graph `Files.Read.All` consent approved
- [ ] Salesforce connected app and SOQL permissions approved
- [ ] Dataverse application user permissions approved
- [ ] Power Automate HTTPS trigger reviewed and idempotency tested
- [ ] Live writes disabled until each flow has audit and readback controls

## 5. Verification

- [ ] SQLite CI job passes
- [ ] PostgreSQL CI job passes
- [ ] OpenAPI contract freshness check passes
- [ ] Frontend lint and build pass
- [ ] Health and readiness probes pass
- [ ] Smoke test core read and protected mutation paths
- [ ] Monitoring, alerts, log retention, and rollback owner assigned

## 6. Rollback

1. Stop traffic or route it to the previous release.
2. Restore the previous application image.
3. Run the previous migration revision only if the forward migration changed incompatible schema:

```bash
alembic -c alembic.ini downgrade <previous-revision>
```

4. Restore PostgreSQL from backup only under the incident runbook.
5. Verify health, authentication, core reads, and audit event integrity.
