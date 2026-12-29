import os
import time
from typing import Protocol

import httpx
from fastapi import HTTPException


_token_cache = {"value": None, "instance_url": None, "expires_at": 0.0}


class SalesforceProvider(Protocol):
    def list_cases(self) -> list[dict]:
        ...


class LocalSalesforceProvider:
    def list_cases(self) -> list[dict]:
        return [
            {
                "id": "SYN-SF-20961",
                "case_number": "20961",
                "customer": "Synthetic Aerospace Customer",
                "status": "In Process",
                "source": "local",
            },
            {
                "id": "SYN-SF-000245",
                "case_number": "000245",
                "customer": "Synthetic Test Customer",
                "status": "In Process",
                "source": "local",
            },
        ]


class SalesforceApiProvider:
    def __init__(self):
        self.instance_url = os.getenv("SALESFORCE_INSTANCE_URL", "").strip().rstrip("/")
        self.client_id = os.getenv("SALESFORCE_CLIENT_ID", "").strip()
        self.client_secret = os.getenv("SALESFORCE_CLIENT_SECRET", "").strip()

    def _access_token(self) -> tuple[str, str]:
        if not all((self.instance_url, self.client_id, self.client_secret)):
            raise HTTPException(status_code=503, detail="Salesforce is not configured")

        now = time.monotonic()
        if _token_cache["value"] and _token_cache["instance_url"] == self.instance_url and now < _token_cache["expires_at"]:
            return _token_cache["value"], self.instance_url

        try:
            response = httpx.post(
                f"{self.instance_url}/services/oauth2/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
                timeout=10.0,
            )
            response.raise_for_status()
            body = response.json()
            token = body.get("access_token")
            returned_instance_url = body.get("instance_url", self.instance_url).rstrip("/")
            if not token:
                raise HTTPException(status_code=502, detail="Salesforce returned no access token")
            _token_cache["value"] = token
            _token_cache["instance_url"] = returned_instance_url
            _token_cache["expires_at"] = now + 3300
            return token, returned_instance_url
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="Unable to authenticate with Salesforce") from exc

    def list_cases(self) -> list[dict]:
        token, instance_url = self._access_token()
        query = (
            "SELECT Id, CaseNumber, Account.Name, Status "
            "FROM Case WHERE IsDeleted = false ORDER BY LastModifiedDate DESC LIMIT 100"
        )
        try:
            response = httpx.get(
                f"{instance_url}/services/data/v59.0/query",
                params={"q": query},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                },
                timeout=10.0,
            )
            response.raise_for_status()
            records = response.json().get("records", [])
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="Unable to query Salesforce cases") from exc

        return [
            {
                "id": record.get("Id"),
                "case_number": record.get("CaseNumber"),
                "customer": (record.get("Account") or {}).get("Name"),
                "status": record.get("Status"),
                "source": "salesforce",
            }
            for record in records
        ]


def get_salesforce_provider() -> SalesforceProvider:
    if os.getenv("SALESFORCE_MODE", "local").strip().lower() == "salesforce":
        return SalesforceApiProvider()
    return LocalSalesforceProvider()
