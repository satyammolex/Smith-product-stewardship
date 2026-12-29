# Integration Readiness Checklist

| Integration | Demo status | Production prerequisite |
|---|---|---|
| Microsoft Entra ID | Backend foundation ready | App registration, redirect URIs, scopes, RBAC mapping and frontend sign-in |
| SharePoint/Graph | Read-only adapter ready | Least-privilege app registration, `Files.Read.All` consent and approved document libraries |
| Salesforce | Read-only adapter ready | Named credential or approved OAuth connected app |
| Dataverse | Read-only adapter ready | Environment, application identity and table permissions |
| Power Automate | HTTP trigger adapter ready | Approved flows, HTTPS trigger, service account and idempotency policy |
| Local documents | Ready | Synthetic demo documents only |

Live integration writes are disabled in the prototype. An authorized connection must support ETag/optimistic concurrency, retry, audit, backup and exact readback.
