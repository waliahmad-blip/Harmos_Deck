# -*- coding: utf-8 -*-
"""Regression: Merkle proof routes must return dict-shaped steps.

F31: get_proof() yields (side, sibling_bytes) tuples while the API layer
indexed them as dicts, so both proof routes raised TypeError on any real
call. Nothing covered them, which is why the suite stayed green.
"""
import unittest
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from harmos.deps import get_db
from harmos.main import app


class TestConclaveMerkleProof(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        async def mock_get_db():
            session = AsyncMock()
            session.add = lambda x: None
            session.commit = AsyncMock()
            session.rollback = AsyncMock()
            session.refresh = AsyncMock()
            result = AsyncMock()
            result.scalar = lambda: 0
            result.scalar_one_or_none = lambda: None
            result.scalars = lambda: AsyncMock(all=lambda: [])
            session.execute = AsyncMock(return_value=result)
            yield session

        app.dependency_overrides[get_db] = mock_get_db
        cls.client = TestClient(app)

        email = "merkle-proof@harmos.dev"
        password = "Merkle!Proof#2026"
        cls.client.post("/v1/auth/register", json={
            "email": email, "password": password,
            "tenant_name": "Merkle Proof", "plan": "enterprise"})
        token = cls.client.post(
            "/v1/auth/login", json={"email": email, "password": password}
        ).json()["access_token"]
        key = cls.client.post(
            "/v1/auth/api-keys",
            headers={"Authorization": f"Bearer {token}"},
            json={"label": "merkle-proof", "scopes": ["read", "write"], "is_test": True},
        ).json()["api_key"]
        cls.api_headers = {"X-Harmos-API-Key": key}

    def test_merkle_proof_route_returns_hex_steps(self):
        evaluated = self.client.post("/v1/conclave/evaluate", json={
            "agent_id": "merkle_proof_agent",
            "tool_name": "process_refund",
            "parameters": {"order_id": "ORD-9001", "amount": 12.5},
            "raw_prompt": "F31 regression",
        }, headers=self.api_headers)
        self.assertEqual(evaluated.status_code, 200)
        receipt_id = evaluated.json()["receipt"]["receipt_id"]

        resp = self.client.get(
            f"/v1/receipts/{receipt_id}/merkle-proof",
            headers=self.api_headers,
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["proof_path"])
        for step in body["proof_path"]:
            self.assertIn(step["position"], ("left", "right"))
            self.assertEqual(len(bytes.fromhex(step["hash"])), 32)
        self.assertEqual(len(bytes.fromhex(body["merkle_root"])), 32)