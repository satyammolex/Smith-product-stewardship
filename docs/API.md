# Stewardship One API

The API is versioned under `/api/v1`. The OpenAPI 3 contract is committed at [openapi.json](openapi.json).

## Core endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Service and database status |
| `GET` | `/api/v1/auth/me` | Authenticated identity |
| `GET` | `/api/v1/dashboard` | Synthetic portfolio metrics |
| `GET` | `/api/v1/cases` | Case list and search |
| `GET` | `/api/v1/cases/{case_number}` | Case details |
| `GET` | `/api/v1/cases/{case_number}/bom` | Case BOM |
| `GET` | `/api/v1/cases/{case_number}/assessments` | Evidence assessment matrix |
| `POST` | `/api/v1/cases/{case_number}/evidence/review` | Record an evidence review |
| `POST` | `/api/v1/cases/{case_number}/coc/issue` | Issue or return a synthetic CoC |
| `POST` | `/api/v1/power-automate/trigger` | Trigger an approved flow |

## Authentication

`AUTH_MODE=local` is the demo default and provides a synthetic local identity. When `AUTH_MODE=entra`, protected mutation endpoints require an Entra bearer access token and optionally an application role.

Example:

```http
Authorization: Bearer <access-token>
Content-Type: application/json
```

## Contract

Generate or refresh the committed contract from the repository root:

```bash
python backend/export_openapi.py
python backend/export_openapi.py --check
```

Contract tests verify the committed OpenAPI document, core paths, and mutation operation declarations.
