# Stewardship One Architecture

## Boundaries
- `frontend/`: React/TypeScript enterprise interface.
- `backend/app/`: versioned FastAPI domain/API entry point.
- `backend/tests/`: API behavior tests.
- `backend/seed/`: clearly fictional demo data.
- Integration implementations must use provider adapters so no SharePoint, Salesforce, Graph or Dataverse credential is embedded.

## Demo data
The prototype is deliberately disconnected from organization systems. Case 20961 and all part, supplier and customer values are synthetic. It makes no compliance conclusions.

## Production direction
Use PostgreSQL and Alembic migrations. Add independent SharePoint, Salesforce, Graph, Dataverse and storage adapters behind interfaces. Use idempotent change sets, ETags, optimistic concurrency, audit events and verified readback for tracker writes.

## Security
Demo mode has no authentication. Production work requires Microsoft Entra ID, RBAC, record authorization, secret management, TLS and encrypted storage.
