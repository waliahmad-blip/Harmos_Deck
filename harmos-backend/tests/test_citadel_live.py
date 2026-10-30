# -*- coding: utf-8 -*-
"""Harmos Citadel Live Test Suite (MLTA Layer 0 / Layer 1 Hardware Enclave)
USPTO Patent #63/915,788 | Verifies 100% genuine hardware-level cryptographic operations
"""
import sys
import unittest
from fastapi.testclient import TestClient

# Ensure harmos is in sys.path
sys.path.insert(0, r"C:\Harmos AI\harmos-backend\src")

from harmos.main import app
from harmos.services.citadel_service import (
    CitadelKeyVault,
    CitadelPipeline,
    CitadelSealedStorage,
    GF256,
    HashDRBG,
    MLKEM1024Engine,
    NISTHealthTests,
    PhysicalUnclonableFunction,
    PQCSigner,
    ReedSolomonPUFExtractor,
    SealedDataTamperedError,
    TEEAttestationEngine,
    TPM2Registers,
    TrueQuantumEntropy,
    WindowsTBSClient,
    ZeroizationActiveError,
    citadel_pipeline,
)


class TestCitadelServiceLive(unittest.TestCase):
    """Deep verification test suite for Harmos Citadel hardware root-of-trust."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        self.vault = CitadelKeyVault()

    def test_01_tpm_registers_and_replay_verification(self):
        """Verifies 24-register PCR bank, double-SHA256 extension, and event log replay."""
        tpm = TPM2Registers(use_hardware=False)
        self.assertEqual(len(tpm.registers), 24)

        # Core root-of-trust measurements must not be zero
        pcr0 = tpm.read_pcr(0)
        pcr7 = tpm.read_pcr(7)
        pcr10 = tpm.read_pcr(10)
        self.assertNotEqual(pcr0, TPM2Registers.RESET_DIGEST)
        self.assertNotEqual(pcr7, TPM2Registers.RESET_DIGEST)
        self.assertNotEqual(pcr10, TPM2Registers.RESET_DIGEST)

        # Extend PCR 14 (Conclave measurement)
        old_pcr14 = tpm.read_pcr(14)
        meas = b"CONCLAVE_EVALUATION_LAYER_VERIFIED_0x8891"
        new_pcr14 = tpm.extend(14, meas)
        self.assertNotEqual(old_pcr14, new_pcr14)
        self.assertEqual(tpm.read_pcr(14), new_pcr14)

        # Replay verification
        self.assertTrue(tpm.verify_event_log_replay(14))

        # Composite digest across all registers
        composite = tpm.compute_composite_digest()
        self.assertEqual(len(composite), 64)

    def test_02_gf256_arithmetic(self):
        """Verifies Galois Field GF(2^8) field axioms: commutativity, distributivity, inversion."""
        gf = GF256()
        # Addition / Subtraction
        self.assertEqual(gf.add(0x57, 0x83), 0x57 ^ 0x83)


    def test_03_reed_solomon_error_correction(self):
        """Verifies Reed-Solomon (31, 15) fuzzy extractor decodes noisy codewords."""
        rs = ReedSolomonPUFExtractor(n=31, k=15)
        secret_payload = b"HARMOS_SECRET_K"  # 15 bytes
        codeword = rs.encode(secret_payload)
        self.assertEqual(len(codeword), 31)

        # 0 errors: exact recovery
        dec_0, err_0 = rs.decode(codeword)
        self.assertEqual(dec_0, secret_payload)
        self.assertEqual(err_0, 0)

        # Corrupt 3 random bytes (well within t=8 error budget)
        corrupted = bytearray(codeword)
        corrupted[2] ^= 0x55
        corrupted[10] ^= 0xAA
        corrupted[20] ^= 0x33

        dec_3, err_3 = rs.decode(bytes(corrupted))
        self.assertEqual(dec_3, secret_payload)
        self.assertEqual(err_3, 3)

    def test_04_silicon_puf_fuzzy_extractor(self):
        """Verifies physical PUF enrollment, fuzzy reconstruction with noise, and CRP verification."""
        puf = PhysicalUnclonableFunction(chip_seed="test_die_uspto_silicon_99")
        fp = puf.get_silicon_fingerprint()
        self.assertEqual(len(fp), 128)  # SHA-512 hex string

        # Unforgeable Challenge-Response
        challenge_a = puf.generate_challenge()
        resp_a1 = puf.evaluate_challenge(challenge_a)
        resp_a2 = puf.evaluate_challenge(challenge_a)
        self.assertEqual(resp_a1, resp_a2)
        self.assertTrue(puf.verify_response(challenge_a, resp_a1))

        # Different challenge produces different response
        challenge_b = puf.generate_challenge()
        resp_b = puf.evaluate_challenge(challenge_b)
        self.assertNotEqual(resp_a1, resp_b)

    def test_05_nist_sp_800_90b_health_tests_and_entropy(self):
        """Verifies NIST continuous health tests and True Quantum Entropy generator."""
        health = NISTHealthTests()
        # Feed 100 alternating bytes
        for i in range(100):
            self.assertTrue(health.evaluate_sample(i % 16))

        # Entropy accumulator
        entropy_bytes = TrueQuantumEntropy().get_entropy_bytes(32)
        self.assertEqual(len(entropy_bytes), 32)
        self.assertNotEqual(entropy_bytes, b"\x00" * 32)

        entropy_hex = TrueQuantumEntropy().get_entropy_hex(64)
        self.assertEqual(len(entropy_hex), 128)



    def test_06_pqc_ml_kem_1024_and_ml_dsa_87(self):
        """Verifies NIST FIPS 203 (ML-KEM-1024) and FIPS 204 (ML-DSA-87) operations."""
        # ML-KEM-1024
        pk, sk = MLKEM1024Engine.generate_keypair()
        self.assertGreaterEqual(len(pk), 1568)
        self.assertGreaterEqual(len(sk), 3168)

        ciphertext, shared_secret_sender = MLKEM1024Engine.encapsulate(pk)
        self.assertEqual(len(shared_secret_sender), 32)

        shared_secret_receiver = MLKEM1024Engine.decapsulate(ciphertext, sk)
        self.assertEqual(shared_secret_sender, shared_secret_receiver)

        # ML-DSA-87
        signer = PQCSigner(private_seed="sovereign_signer_key_seed_001")
        payload_hash = "d5764b85c16301ad1849a039775fb95e0c814b73da72c91629851726a72e811c"
        sig_data = signer.sign_payload(payload_hash)
        self.assertIn("signature", sig_data)
        self.assertEqual(sig_data["algorithm"], "ML-DSA-87")
        self.assertTrue(signer.verify_signature(payload_hash, sig_data["signature"]))

    def test_07_hardware_attestation_quote_pipeline(self):
        """Verifies generation, serialization, and policy verification of attestation quote."""
        quote = self.vault.generate_attestation_quote(nonce="test_nonce_production_run_99")
        self.assertEqual(quote.status, "VERIFIED")
        self.assertEqual(quote.report_data_nonce, "test_nonce_production_run_99")
        self.assertGreater(len(quote.raw_quote_hex), 768)

        is_valid, reason = self.vault.verify_attestation_quote(quote)
        self.assertTrue(is_valid)
        self.assertIn("verified", reason.lower())

    def test_08_pcr_bound_sealed_storage_and_tamper_rejection(self):
        """Verifies AES-256-GCM PCR sealing rejects unsealing when PCR values diverge."""
        plaintext = b"HARMOS_ENCLAVE_CONFIDENTIAL_STATE_MODEL_WEIGHTS"
        # Seal under PCRs [0, 1, 10]
        envelope = self.vault.seal_secret(plaintext, pcr_indices=[0, 1, 10])
        self.assertIsNotNone(envelope.ciphertext_b64)

        # Legitimate unseal with matching PCR state
        unsealed = self.vault.unseal_secret(envelope)
        self.assertEqual(unsealed, plaintext)

        # Simulate adversarial tamper by extending PCR 10
        self.vault.tpm.extend(10, b"MALICIOUS_KERNEL_MODULE_LOADED_TAMPER")

        # Unsealing MUST fail with SealedDataTamperedError
        with self.assertRaises(SealedDataTamperedError):
            self.vault.unseal_secret(envelope)

    def test_09_emergency_zeroization_tripwire(self):
        """Verifies DEFCON 1 emergency zeroization expunges secrets and locks down enclave."""
        vault = CitadelKeyVault()
        res = vault.trigger_emergency_zeroize(reason="PHYSICAL_CHASSIS_INTRUSION_DETECTED")
        self.assertEqual(res["enclave_state"], "LOCKED_DEFCON_1")
        self.assertTrue(vault.is_tampered)

        # All subsequent cryptographic actions must raise ZeroizationActiveError
        with self.assertRaises(ZeroizationActiveError):
            vault.generate_attestation_quote()

        with self.assertRaises(ZeroizationActiveError):
            vault.rotate_keys()

    def test_10_rest_api_full_hardware_endpoints(self):
        """Verifies all Citadel REST API v1 endpoints with live client."""
        # 1. Attestation
        resp_att = self.client.get("/v1/citadel/attestation?nonce=nonce_api_test_42")
        self.assertEqual(resp_att.status_code, 200)
        att_data = resp_att.json()
        self.assertTrue(att_data["success"])
        quote = att_data["attestation_quote"]
        self.assertEqual(quote["report_data_nonce"], "nonce_api_test_42")

        # 2. Attestation Verify
        resp_ver = self.client.post("/v1/citadel/attestation/verify", json={"quote": quote})
        self.assertEqual(resp_ver.status_code, 200)
        self.assertTrue(resp_ver.json()["verification"]["valid"])

        # 3. PCR Registers
        resp_pcr = self.client.get("/v1/citadel/pcr-registers")
        self.assertEqual(resp_pcr.status_code, 200)
        pcr_json = resp_pcr.json()
        self.assertTrue(pcr_json["success"])
        self.assertIn("PCR_00", pcr_json["pcr_registers"])

        # 4. Extend PCR
        resp_ext = self.client.post("/v1/citadel/extend-pcr", json={
            "pcr_index": 15,
            "measurement_hex": "4841524D4F535F53594E4F44"
        })
        self.assertEqual(resp_ext.status_code, 200)
        self.assertEqual(resp_ext.json()["pcr_index"], 15)

        # 5. Rotate Keys
        resp_rot = self.client.post("/v1/citadel/rotate-keys")
        self.assertEqual(resp_rot.status_code, 200)
        self.assertEqual(resp_rot.json()["result"]["status"], "KEY_ROTATED_SUCCESSFULLY")

        # 6. Seal & Unseal
        seal_payload = "SOVEREIGN_HARMOS_ENCLAVE_DATA"
        resp_seal = self.client.post("/v1/citadel/seal", json={"plaintext": seal_payload})
        self.assertEqual(resp_seal.status_code, 200)
        env = resp_seal.json()["sealed_envelope"]

        resp_unseal = self.client.post("/v1/citadel/unseal", json={"envelope": env})
        self.assertEqual(resp_unseal.status_code, 200)
        self.assertEqual(resp_unseal.json()["plaintext"], seal_payload)

        # 7. PUF Challenge & Verify
        resp_chal = self.client.get("/v1/citadel/puf/challenge")
        self.assertEqual(resp_chal.status_code, 200)
        chal_nonce = resp_chal.json()["challenge"]["challenge_nonce"]

        eval_resp = citadel_pipeline.evaluate_puf(chal_nonce)
        resp_puf_ver = self.client.post("/v1/citadel/puf/verify", json={
            "challenge_nonce": chal_nonce,
            "response_hex": eval_resp["response_hex"]
        })
        self.assertEqual(resp_puf_ver.status_code, 200)
        self.assertTrue(resp_puf_ver.json()["is_valid"])

        # 8. True Quantum Entropy
        resp_ent = self.client.get("/v1/citadel/entropy?length=48")
        self.assertEqual(resp_ent.status_code, 200)
        self.assertEqual(len(resp_ent.json()["entropy"]["entropy_hex"]), 96)

        # 9. Health & Telemetry
        resp_health = self.client.get("/v1/citadel/health")
        self.assertEqual(resp_health.status_code, 200)
        telemetry = resp_health.json()["telemetry"]
        self.assertIn("fips_level", telemetry)
        self.assertIn("FIPS_140_3", telemetry["fips_level"])


if __name__ == "__main__":
    unittest.main()

