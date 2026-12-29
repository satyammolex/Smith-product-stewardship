import os
import time
from typing import Protocol
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException


_token_cache = {"value": None, "environment_url": None, "expires_at": 0.0}


class DataverseProvider(Protocol):
    def list_cases(self) -> list[dict]:
        ...


class LocalDataverseProvider:
    def list_cases(self) -> list[dict]:
        return [
            {
                "id": "SYN-DV-20961",
                "case_number": "20961",
                "customer": "Synthetic Aerospace Customer",
                "status": "In Process",
                "source": "local",
            },
            {
                "id": "SYN-DV-000245",
                "case_number": "000245",
                "customer": "Synthetic Test Customer",
                "status": "In Process",
                "source": "local",
            },
        ]


class DataverseApiProvider:
    def __init__(self):
        self.tenant_id = os.getenv("DATAVERSE_TENANT_ID", "").strip()
        self.client_id = os.getenv("DATAVERSE_CLIENT_ID", "").strip()
        self.client_secret = os.getenv("DATAVERSE_CLIENT_SECRET", "").strip()
        self.environment_url = os.getenv("DATAVERSE_ENVIRONMENT_URL", "").strip().rstrip("/")
        self.entity_set = os.getenv(
            "DATAVERSE_ENTITY_SET",
            "cr000_stewardshipcases",
        ).strip().strip("/")

    def _access_token(self) -> str:
        if not all(
            (
                self.tenant_id,
                self.client_id,
                self.client_secret,
                self.environment_url,
            )
        ):
            raise HTTPException(status_code=503, detail="Dataverse is not configured")

        parsed = urlparse(self.environment_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise HTTPException(status_code=503, detail="Dataverse environment URL must be HTTPS")

        now = time.monotonic()
        if (
            _token_cache["value"]
            and _token_cache["environment_url"] == self.environment_url
            and now < _token_cache["expires_at"]
        ):
            return _token_cache["value"]

        try:
            response = httpx.post(
                f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "scope": f"{self.environment_url}/.default",
                },
                timeout=10.0,
            )
            response.raise_for_status()
            body = response.json()
            token = body.get("access_token")
            if not token:
                raise HTTPException(status_code=502, detail="Dataverse returned no access token")
            expires_in = body.get("expires_in", 3600)
            _token_cache["value"] = token
            _token_cache["environment_url"] = self.environment_url
            _token_cache["expires_at"] = now + max(60, int(expires_in) - 300)
            return token
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="Unable to authenticate with Dataverse") from exc

    def list_cases(self) -> list[dict]:
        token = self._access_token()
        try:
            response = httpx.get(
                f"{self.environment_url}/api/data/v9.2/{self.entity_set}",
                params={
                    "$select": "cr000_case_number,cr000_customer,cr000_status",
                    "$top": 100,
                },
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                    "OData-MaxVersion": "4.0",
                    "OData-Version": "4.0",
                    "Prefer": "odata.include-annotations=\"\"",
                },
                timeout=10.0,
            )
            response.raise_for_status()
            records = response.json().get("value", [])
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="Unable to query Dataverse cases") from exc

        return [
            {
                "id": record.get("cr000_caseid") or record.get("cr000_stewardshipcaseid"),
                "case_number": record.get("cr000_case_number"),
                "customer": record.get("cr000_customer"),
                "status": record.get("cr000_status"),
                "source": "dataverse",
            }
            for record in records
        ]


def get_dataverse_provider() -> DataverseProvider:
    if os.getenv("DATAVERSE_MODE", "local").strip().lower() == "dataverse":
        return DataverseApiProvider()
    return LocalDataverseProvider()
