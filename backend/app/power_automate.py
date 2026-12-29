import os
import secrets
from typing import Protocol
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException


class FlowProvider(Protocol):
    def trigger(self, payload: dict) -> dict:
        ...


class LocalFlowProvider:
    def trigger(self, payload: dict) -> dict:
        return {
            "status": "accepted",
            "source": "local",
            "flow_run_id": f"SYN-FLOW-{secrets.token_hex(6).upper()}",
            "payload": payload,
        }


class PowerAutomateProvider:
    def __init__(self):
        self.trigger_url = os.getenv("POWER_AUTOMATE_TRIGGER_URL", "").strip()

    def trigger(self, payload: dict) -> dict:
        if not self.trigger_url:
            raise HTTPException(status_code=503, detail="Power Automate is not configured")

        parsed = urlparse(self.trigger_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise HTTPException(status_code=503, detail="Power Automate trigger URL must be HTTPS")

        try:
            headers = {"X-Synthetic-Demo": "false"}
            if payload.get("idempotencyKey"):
                headers["Idempotency-Key"] = str(payload["idempotencyKey"])
            response = httpx.post(
                self.trigger_url,
                json=payload,
                headers=headers,
                timeout=10.0,
            )
            response.raise_for_status()
            body = response.json() if response.content else {}
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(status_code=502, detail="Unable to trigger Power Automate flow") from exc

        return {
            "status": "accepted",
            "source": "power-automate",
            "flow_run_id": body.get("runId") or body.get("id"),
            "payload": payload,
        }


def get_flow_provider() -> FlowProvider:
    if os.getenv("POWER_AUTOMATE_MODE", "local").strip().lower() == "power-automate":
        return PowerAutomateProvider()
    return LocalFlowProvider()
