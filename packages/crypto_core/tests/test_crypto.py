# -*- coding: utf-8 -*-
"""Unit tests for Harmos Crypto Core"""
import sys
import os
import unittest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
from packages.crypto_core import (
    MerkleTree,
    verify_merkle_proof,
    generate_code_manifest,
    PQCSigner,
    ExecutionReceipt,
    ConclaveVerdict
)
from packages.crypto_core.signer import PostQuantumBindingError


class TestHarmosCryptoCore(unittest.TestCase):

    def test_merkle_tree_proofs(self):
        tree = MerkleTree()
        data_items = ["tx_01", "tx_02", "tx_03", "tx_04"]
        hashes = [tree.add_leaf(item) for item in data_items]

        self.assertIsNotNone(tree.root)
        self.assertEqual(len(tree.leaves), 4)

        # Verify inclusion proof for leaf 2 ("tx_03")
        proof = tree.get_proof(2)
        is_valid = verify_merkle_proof(hashes[2], proof, tree.root)
        self.assertTrue(is_valid)

    def test_code_manifest(self):
        manifest = generate_code_manifest(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
        self.assertIn("root_manifest_hash", manifest)
        self.assertGreater(len(manifest["root_manifest_hash"]), 0)
        self.assertGreaterEqual(manifest["files_analyzed_count"], 3)

    def test_classical_signer_refuses_to_sign(self):
        # The classical signer was removed. Constructing or signing must fail closed.
        with self.assertRaises(PostQuantumBindingError):
            PQCSigner()

    def test_verification_without_binding_fails_closed(self):
        # No signature verifies through the frozen tree, whatever its length.
        self.assertFalse(PQCSigner.verify_signature_static("ab" * 32, "04mldsa_" + "00" * 64, "cd" * 32))
        self.assertFalse(PQCSigner.verify_signature_static("ab" * 32, "", "cd" * 32))

    def test_receipt_signing_refuses_without_binding(self):
        verdict = ConclaveVerdict(
            status="APPROVED",
            confidence_score=95,
            red_team_risk=5,
            compliance_risk=0,
            reality_check_status="VERIFIED",
            reasoning="All checks passed."
        )
        with self.assertRaises(PostQuantumBindingError):
            ExecutionReceipt.create_and_sign(
                receipt_id="rcpt_test_001",
                agent_id="agent_alpha",
                action={"tool": "issue_refund", "amount": 25.0},
                verdict=verdict,
                manifest_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                merkle_root="7f83b1657ff1fc53b92dc18148a1d65dfc2d4b1fa3d677284addd200126d9069",
                signer=None,
            )


if __name__ == "__main__":
    unittest.main()
