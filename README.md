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

See [architecture](docs/ARCHITECTURE.md) and [integration readiness](docs/INTEGRATION_READINESS.md).
