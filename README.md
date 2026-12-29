# Stewardship One

Stewardship One is a complete local-first Product Stewardship application using fully synthetic data.

## Important
- All sample customers, parts, cases and declarations are fictional.
- Local mode is not connected to Salesforce, SharePoint or any live system.
- No real compliance outcome or certificate is generated.

## Run locally

### Frontend and backend

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
.venv/bin/uvicorn app.main:app --app-dir backend --reload --port 8000

cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

The SQLite database is stored at `stewardship.db` in the project root regardless of the directory where the server command is started.

Reset all local data to the fully synthetic seed state:

```bash
.venv/bin/python backend/reset_database.py --confirm
```

Import a Master List CSV into the configured SQLite or PostgreSQL database:

```bash
.venv/bin/python backend/import_master_list.py --source /path/to/master-list.csv --confirm
```

For PostgreSQL, set `DATABASE_URL` before running the import. The command replaces application data with the CSV contents and creates a SQLite backup of the local database before import. PostgreSQL should be backed up with `scripts/pg-backup.sh` first.

### Docker Compose

```bash
docker compose up --build
```

Open `http://localhost:5173`.

## Tests

```bash
.venv/bin/pytest -q backend/tests
cd frontend && npm run build
```

## API
FastAPI documentation is available at `http://localhost:8000/docs` while the backend is running.

- `GET /api/v1/health`
- `GET /api/v1/dashboard`
- `GET /api/v1/cases`
- `GET /api/v1/cases/{case_number}`
- `GET /api/v1/cases/{case_number}/bom`
- `GET /api/v1/cases/{case_number}/assessments`
- `GET /api/v1/search?q=...`

## Microsoft Entra ID

The demo uses `AUTH_MODE=local` and does not require a token. For Entra validation, set:

- `AUTH_MODE=entra`
- `ENTRA_TENANT_ID`
- `ENTRA_CLIENT_ID`
- `ENTRA_JWKS_URI` (optional when the tenant discovery endpoint is sufficient)
- `ENTRA_ISSUER` (optional; defaults to the tenant v2 issuer)
- `ENTRA_REQUIRED_ROLE` (optional application role)

Protected mutation endpoints require a valid bearer access token. The API identity is exposed through `GET /api/v1/auth/me`.

## Frontend Microsoft sign-in

Set `VITE_AUTH_MODE=entra`, `VITE_ENTRA_TENANT_ID`, `VITE_ENTRA_CLIENT_ID`, and optionally `VITE_ENTRA_API_SCOPE` and `VITE_ENTRA_REDIRECT_URI`. Register the frontend redirect URI in the SPA platform of the Entra app registration. The UI uses MSAL authorization-code sign-in and sends the access token to `/api/v1` requests.

## Microsoft Graph / SharePoint

The demo uses `GRAPH_MODE=local` and exposes synthetic documents through `GET /api/v1/sharepoint/documents`. For read-only Graph access, set:

- `GRAPH_MODE=graph`
- `GRAPH_TENANT_ID`
- `GRAPH_CLIENT_ID`
- `GRAPH_CLIENT_SECRET`
- `GRAPH_DRIVE_ID`

Register a daemon application with the Microsoft Graph `Files.Read.All` application permission and grant tenant administrator consent. The adapter is read-only and requires the target SharePoint document library drive ID.

## Salesforce

The demo uses `SALESFORCE_MODE=local` and exposes synthetic cases through `GET /api/v1/salesforce/cases`. For read-only Salesforce access, set:

- `SALESFORCE_MODE=salesforce`
- `SALESFORCE_INSTANCE_URL`
- `SALESFORCE_CLIENT_ID`
- `SALESFORCE_CLIENT_SECRET`

Use an approved OAuth client-credentials connected app. The adapter is read-only and queries a maximum of 100 open Salesforce case records through the REST API.

## Dataverse

The demo uses `DATAVERSE_MODE=local` and exposes synthetic cases through `GET /api/v1/dataverse/cases`. For read-only Dataverse access, set:

- `DATAVERSE_MODE=dataverse`
- `DATAVERSE_TENANT_ID`
- `DATAVERSE_CLIENT_ID`
- `DATAVERSE_CLIENT_SECRET`
- `DATAVERSE_ENVIRONMENT_URL`
- `DATAVERSE_ENTITY_SET` (defaults to `cr000_stewardshipcases`)

Register an Entra application, grant it Dataverse environment permissions, and configure the application user. The adapter is read-only and queries a maximum of 100 table rows.

## Power Automate

The demo uses `POWER_AUTOMATE_MODE=local` and accepts approved-flow trigger requests through `POST /api/v1/power-automate/trigger`. For live flows, set:

- `POWER_AUTOMATE_MODE=power-automate`
- `POWER_AUTOMATE_TRIGGER_URL`

Trigger URLs must use HTTPS. Requests include an optional `idempotency_key`, which is sent as the `Idempotency-Key` header. Trigger attempts are recorded in the local audit event table.

## PostgreSQL

SQLite remains the default local database. For PostgreSQL, set `DATABASE_URL=postgresql+psycopg://user:password@host:5432/stewardship` and run:

```bash
.venv/bin/alembic -c alembic.ini upgrade head
docker compose up --build
```

Docker Compose provides a PostgreSQL 16 service and starts migrations through the application initialization path.

See [deployment configuration](docs/DEPLOYMENT.md) for environment and container setup.

See [architecture](docs/ARCHITECTURE.md) and [integration readiness](docs/INTEGRATION_READINESS.md).

See [API documentation](docs/API.md) and the [OpenAPI 3 contract](docs/openapi.json).

Before a production launch, follow the [production release checklist](docs/RELEASE_CHECKLIST.md).
