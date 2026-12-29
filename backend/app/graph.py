import os
import time
from typing import Protocol

import httpx
from fastapi import HTTPException


_token_cache = {"value": None, "expires_at": 0.0}


class DocumentProvider(Protocol):
    def list_documents(self) -> list[dict]:
        ...


class LocalDocumentProvider:
    def list_documents(self) -> list[dict]:
        return [
            {
                "id": "SYN-DOC-001",
                "name": "Synthetic RoHS Declaration.pdf",
                "web_url": None,
                "last_modified": "2026-12-28T00:00:00Z",
                "source": "local",
            },
            {
                "id": "SYN-DOC-002",
                "name": "Synthetic Supplier Evidence.pdf",
                "web_url": None,
                "last_modified": "2026-12-27T00:00:00Z",
                "source": "local",
            },
        ]


class GraphDocumentProvider:
    def __init__(self):
        self.tenant_id = os.getenv("GRAPH_TENANT_ID", "").strip()
        self.client_id = os.getenv("GRAPH_CLIENT_ID", "").strip()
        self.client_secret = os.getenv("GRAPH_CLIENT_SECRET", "").strip()
        self.site_id = os.getenv("GRAPH_SITE_ID", "").strip()
        self.drive_id = os.getenv("GRAPH_DRIVE_ID", "").strip()

    def _access_token(self) -> str:
        if not all((self.tenant_id, self.client_id, self.client_secret)):
            raise HTTPException(status_code=503, detail="Microsoft Graph is not configured")

        now = time.monotonic()
        if _token_cache["value"] and now < _token_cache["expires_at"]:
            return _token_cache["value"]

        try:
            response = httpx.post(
                f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token",
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "scope": "https://graph.microsoft.com/.default",
                    "grant_type": "client_credentials",
                },
                timeout=10.0,
            )
            response.raise_for_status()
            token = response.json().get("access_token")
            if not token:
                raise HTTPException(status_code=502, detail="Microsoft Graph returned no access token")
            expires_in = response.json().get("expires_in", 3600)
            _token_cache["value"] = token
            _token_cache["expires_at"] = now + max(60, int(expires_in) - 300)
            return token
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="Unable to authenticate with Microsoft Graph") from exc

    def list_documents(self) -> list[dict]:
        if not self.drive_id:
            raise HTTPException(status_code=503, detail="Microsoft Graph drive ID is not configured")

        token = self._access_token()
        try:
            response = httpx.get(
                f"https://graph.microsoft.com/v1.0/drives/{self.drive_id}/root/children",
                params={"$top": 100, "$select": "id,name,webUrl,lastModifiedDateTime,folder"},
                headers={"Authorization": f"Bearer {token}"},
                timeout=10.0,
            )
            response.raise_for_status()
            items = response.json().get("value", [])
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="Unable to list SharePoint documents") from exc

        return [
            {
                "id": item["id"],
                "name": item["name"],
                "web_url": item.get("webUrl"),
                "last_modified": item.get("lastModifiedDateTime"),
                "source": "sharepoint",
                "is_folder": "folder" in item,
            }
            for item in items
            if "folder" not in item
        ]


def get_document_provider() -> DocumentProvider:
    if os.getenv("GRAPH_MODE", "local").strip().lower() == "graph":
        return GraphDocumentProvider()
    return LocalDocumentProvider()
