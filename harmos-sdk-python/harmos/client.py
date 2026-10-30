# Harmos AI — Python SDK v2.0
# USPTO Patent #63/915,788
from __future__ import annotations
from typing import Any, Optional
import httpx


class HarmosGateway:
    """Zero-Trust Execution Verification Gateway Client."""

    def __init__(self, origin: str = "http://127.0.0.1:8002", api_key: Optional[str] = None):
        self.origin = origin.rstrip("/")
        self.api_key = api_key
        self.token: Optional[str] = None
        self.last_receipt_id: Optional[str] = None
        self._client = httpx.Client(timeout=30.0)

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.token: h["Authorization"] = f"Bearer {self.token}"
        if self.api_key: h["X-Harmos-API-Key"] = self.api_key
        return h

    def _request(self, method: str, path: str, **kwargs) -> dict:
        res = self._client.request(method, f"{self.origin}{path}", headers=self._headers(), **kwargs)
        data = res.json()
        if not res.is_success: raise Exception(data.get("detail", f"HTTP {res.status_code}"))
        return data

    def login(self, email: str, password: str) -> dict:
        res = self._request("POST", "/v1/auth/login", json={"email": email, "password": password})
        self.token = res["access_token"]
        return res

    def evaluate(self, agent_id: str, tool_name: str, parameters: dict, raw_prompt: str = "") -> dict:
        res = self._request("POST", "/v1/conclave/evaluate", json={
            "agent_id": agent_id, "tool_name": tool_name, "parameters": parameters, "raw_prompt": raw_prompt,
        })
        self.last_receipt_id = res.get("receipt", {}).get("receipt_id")
        return res

    def get_receipts(self, limit: int = 50, verdict: Optional[str] = None) -> dict:
        params = {"limit": limit}
        if verdict: params["verdict"] = verdict
        return self._request("GET", "/v1/receipts", params=params)

    def get_receipt(self, receipt_id: str) -> dict:
        return self._request("GET", f"/v1/receipts/{receipt_id}")

    def verify_receipt(self, receipt: dict) -> dict:
        return self._request("POST", "/v1/receipts/verify", json={"receipt": receipt})

    def synod_deliberate(self, agent_id: str, tool_name: str, parameters: dict, raw_prompt: str = "") -> dict:
        return self._request("POST", "/v1/synod/deliberate", json={
            "agent_id": agent_id, "tool_name": tool_name, "parameters": parameters, "raw_prompt": raw_prompt,
        })

    def get_fleet_status(self) -> dict: return self._request("GET", "/v1/fleet/status")
    def set_fleet_containment(self, contained: bool, reason: str = "") -> dict:
        return self._request("POST", "/v1/fleet/containment", json={"contained": contained, "reason": reason})
    def get_usage(self) -> dict: return self._request("GET", "/v1/billing/usage")
    def get_plans(self) -> dict: return self._request("GET", "/v1/billing/plans")

    def get_studio_agents(self, tier: Optional[str] = None) -> dict:
        return self._request("GET", "/v1/studio/agents", params={"tier": tier} if tier else {})
    def create_agent(self, name: str, callsign: str, **kwargs) -> dict:
        return self._request("POST", "/v1/studio/agents", json={"name": name, "callsign": callsign, **kwargs})
    def execute_agent(self, agent_id: str, prompt: str = "", tool_name: Optional[str] = None,
                      parameters: Optional[dict] = None, scenario: str = "NORMAL") -> dict:
        return self._request("POST", f"/v1/studio/agents/{agent_id}/execute", json={
            "prompt": prompt, "tool_name": tool_name, "parameters": parameters, "scenario": scenario})

    def join_waitlist(self, email: str, organization: str = "") -> dict:
        return self._request("POST", "/v1/waitlist/join", json={"email": email, "organization": organization})
    def register_twin(self, asset_name: str, asset_type: str, puf_fingerprint: str, owner_pubkey: str, metadata: Optional[dict] = None) -> dict:
        return self._request("POST", "/v1/stamp/twins", json={"asset_name": asset_name, "asset_type": asset_type, "puf_fingerprint": puf_fingerprint, "owner_pubkey": owner_pubkey, "metadata": metadata or {}})
    def register_passport(self, agent_id: str, operator_entity: str, public_key_hex: str, capabilities: Optional[list] = None) -> dict:
        return self._request("POST", "/v1/machina/passports/register", json={"agent_id": agent_id, "operator_entity": operator_entity, "public_key_hex": public_key_hex, "capabilities": capabilities or ["*"]})

    def health(self) -> dict: return self._request("GET", "/healthz")
    def info(self) -> dict: return self._request("GET", "/api/info")
    def close(self): self._client.close()