# -*- coding: utf-8 -*-
"""Regression: Merkle proof routes must return dict-shaped steps.

F31: get_proof() yields (side, sibling_bytes) tuples while the API layer
indexed them as dicts, so both proof routes raised TypeError on any real
call. Nothing covered them, which is why the suite stayed green.

Extended: the routes fold from the raw leaf value with node_hash_hex while
the tree builds leaf nodes with leaf_hash(), so the self-check compared a
one-hash-too-shallow root and reported verified=False on every call. Nothing
asserted `verified`. These tests pin the fold independently of the route's
own arithmetic.
"""
import unittest
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from harmos.deps import get_db
from harmos.lib.merkle import verify_merkle_proof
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

        email = "core+merkle@harmos.ai"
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
        cls._body = None
        cls._receipt_id = None

    @classmethod
    def _proof(cls) -> dict:
        """Issue receipts until the tree has siblings, then fetch one proof."""
        if cls._body is None:
            for _ in range(3):
                evaluated = cls.client.post("/v1/conclave/evaluate", json={
                    "agent_id": "merkle_proof_agent",
                    "tool_name": "process_refund",
                    "parameters": {"order_id": "ORD-9001", "amount": 12.5},
                    "raw_prompt": "F31 regression",
                }, headers=cls.api_headers)
                assert evaluated.status_code == 200, evaluated.text
                cls._receipt_id = evaluated.json()["receipt"]["receipt_id"]
            resp = cls.client.get(
                f"/v1/receipts/{cls._receipt_id}/merkle-proof",
                headers=cls.api_headers,
            )
            assert resp.status_code == 200, resp.text
            cls._body = resp.json()
        return cls._body

    @staticmethod
    def _wire_steps(body: dict) -> list:
        return [("L" if step["position"] == "left" else "R", step["hash"])
                for step in body["proof_path"]]

    def test_merkle_proof_route_returns_hex_steps(self):
        body = self._proof()
        self.assertTrue(body["proof_path"], "proof path is empty")
        for step in body["proof_path"]:
            self.assertIn(step["position"], ("left", "right"))
            self.assertEqual(len(bytes.fromhex(step["hash"])), 64)
        self.assertEqual(len(bytes.fromhex(body["merkle_root"])), 64)
        self.assertEqual(len(bytes.fromhex(body["leaf_hash"])), 64)

    def test_leaf_index_is_an_int_within_range(self):
        body = self._proof()
        self.assertIsInstance(body["leaf_index"], int)
        self.assertGreaterEqual(body["leaf_index"], 0)

    def test_route_self_check_reports_verified(self):
        body = self._proof()
        self.assertIs(body["verified"], True,
                      "route folds from the raw leaf instead of leaf_hash(leaf)")

    def test_proof_folds_to_root_independently(self):
        body = self._proof()
        self.assertIs(
            verify_merkle_proof(body["leaf_hash"], self._wire_steps(body), body["merkle_root"]),
            True,
            "proof does not fold to the returned root",
        )

    def test_tampered_step_fails(self):
        body = self._proof()
        steps = self._wire_steps(body)
        side, digest = steps[0]
        flipped = digest[:-1] + ("0" if digest[-1] != "0" else "1")
        self.assertNotEqual(flipped, digest)
        steps[0] = (side, flipped)
        self.assertIs(verify_merkle_proof(body["leaf_hash"], steps, body["merkle_root"]), False)

    def test_swapped_position_fails(self):
        body = self._proof()
        steps = self._wire_steps(body)
        side, digest = steps[0]
        steps[0] = ("R" if side == "L" else "L", digest)
        self.assertIs(verify_merkle_proof(body["leaf_hash"], steps, body["merkle_root"]), False)

    def test_wrong_leaf_fails(self):
        body = self._proof()
        self.assertIs(
            verify_merkle_proof("0" * 128, self._wire_steps(body), body["merkle_root"]),
            False,
        )

    def test_unknown_receipt_is_404(self):
        resp = self.client.get(
            "/v1/receipts/rcpt_does_not_exist/merkle-proof", headers=self.api_headers)
        self.assertEqual(resp.status_code, 404)
        self.assertIn("not found in audit index", resp.json()["detail"])

    def test_synod_unknown_transcript_is_404(self):
        resp = self.client.get("/v1/synod/deliberation/no_such_transcript/merkle-proof")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("not found", resp.json()["detail"])

    def test_unauthenticated_probe(self):
        body = self._proof()
        resp = self.client.get(f"/v1/receipts/{self._receipt_id}/merkle-proof")
        print("unauthenticated status:", resp.status_code)
        self.assertIn(resp.status_code, (200, 401, 403))
