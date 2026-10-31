"""NIST ML-DSA-87 known-answer tests. Ledger §5 Stage 1 D6.

Vectors come from usnistgov/ACVP-Server, gen-val/json-files/
ML-DSA-sigVer-FIPS204, filtered to parameterSet ML-DSA-87 and tgId 5
(external interface, pure pre-hash). Fifteen vectors, both passing and
failing, so the suite proves the verifier accepts valid signatures and
rejects invalid ones.

sigGen vectors are omitted: ACVP stores the 4,896-byte expanded private
key, which cannot be reduced to the 32-byte seed this library requires.
Signer coverage comes from the self-consistency tests below.

Run: PYTHONPATH=src .venv/bin/python -m pytest tests/test_pq_kats.py -q
"""
import json
import pathlib

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa

KAT_PATH = pathlib.Path(__file__).parent / "vectors" / "mldsa87_kat.json"

SIGNATURE_BYTES = 4627
PUBLIC_KEY_BYTES = 2592
SEED_BYTES = 32


def _load_kat() -> dict:
    if not KAT_PATH.exists():
        pytest.fail(f"KAT file missing: {KAT_PATH}")
    return json.loads(KAT_PATH.read_text())


def _ctx(hex_str: str) -> bytes | None:
    return bytes.fromhex(hex_str) if hex_str else None


_KAT = _load_kat()
_POSITIVE = [t for t in _KAT["sigVer"] if t["testPassed"]]


@pytest.fixture(scope="module")
def kat() -> dict:
    return _KAT


@pytest.fixture(scope="module")
def sigver(kat) -> list[dict]:
    return kat["sigVer"]


class TestKatFileIntegrity:
    def test_file_exists(self):
        assert KAT_PATH.exists(), f"missing {KAT_PATH}"

    def test_vector_count(self, sigver):
        assert len(sigver) == 15

    def test_both_outcomes_present(self, sigver):
        assert {t["testPassed"] for t in sigver} == {True, False}

    def test_required_fields(self, sigver):
        for t in sigver:
            for field in ("tcId", "pk", "message", "context", "signature", "testPassed"):
                assert field in t, f"tcId {t.get('tcId')} missing {field}"

    def test_public_key_lengths(self, sigver):
        for t in sigver:
            assert len(bytes.fromhex(t["pk"])) == PUBLIC_KEY_BYTES

    def test_signature_lengths(self, sigver):
        for t in sigver:
            assert len(bytes.fromhex(t["signature"])) == SIGNATURE_BYTES


class TestSigVerVectors:
    @pytest.mark.parametrize("index", range(15))
    def test_vector(self, sigver, index):
        t = sigver[index]
        pk = mldsa.MLDSA87PublicKey.from_public_bytes(bytes.fromhex(t["pk"]))
        sig = bytes.fromhex(t["signature"])
        msg = bytes.fromhex(t["message"])
        ctx = _ctx(t["context"])
        if t["testPassed"]:
            pk.verify(sig, msg, ctx)
        else:
            with pytest.raises(InvalidSignature):
                pk.verify(sig, msg, ctx)


class TestTamperMustFail:
    @pytest.mark.parametrize("t", _POSITIVE, ids=lambda t: f"tc{t['tcId']}")
    def test_flipped_signature_byte(self, t):
        pk = mldsa.MLDSA87PublicKey.from_public_bytes(bytes.fromhex(t["pk"]))
        sig = bytearray(bytes.fromhex(t["signature"]))
        sig[0] ^= 0x01
        with pytest.raises(InvalidSignature):
            pk.verify(bytes(sig), bytes.fromhex(t["message"]), _ctx(t["context"]))

    @pytest.mark.parametrize("t", _POSITIVE, ids=lambda t: f"tc{t['tcId']}")
    def test_flipped_message_byte(self, t):
        pk = mldsa.MLDSA87PublicKey.from_public_bytes(bytes.fromhex(t["pk"]))
        msg = bytearray(bytes.fromhex(t["message"]))
        msg[0] ^= 0x01
        with pytest.raises(InvalidSignature):
            pk.verify(bytes.fromhex(t["signature"]), bytes(msg), _ctx(t["context"]))

    @pytest.mark.parametrize(
        "t", [t for t in _POSITIVE if t["context"]], ids=lambda t: f"tc{t['tcId']}"
    )
    def test_flipped_context_byte(self, t):
        pk = mldsa.MLDSA87PublicKey.from_public_bytes(bytes.fromhex(t["pk"]))
        ctx = bytearray(bytes.fromhex(t["context"]))
        ctx[0] ^= 0x01
        with pytest.raises(InvalidSignature):
            pk.verify(bytes.fromhex(t["signature"]), bytes.fromhex(t["message"]), bytes(ctx))


class TestLengthGuards:
    def test_short_signature_rejected(self, sigver):
        t = next(x for x in sigver if x["testPassed"])
        pk = mldsa.MLDSA87PublicKey.from_public_bytes(bytes.fromhex(t["pk"]))
        with pytest.raises(InvalidSignature):
            pk.verify(bytes.fromhex(t["signature"])[:-1], bytes.fromhex(t["message"]), _ctx(t["context"]))

    def test_long_signature_rejected(self, sigver):
        t = next(x for x in sigver if x["testPassed"])
        pk = mldsa.MLDSA87PublicKey.from_public_bytes(bytes.fromhex(t["pk"]))
        with pytest.raises(InvalidSignature):
            pk.verify(bytes.fromhex(t["signature"]) + b"\x00", bytes.fromhex(t["message"]), _ctx(t["context"]))

    def test_short_public_key_rejected(self, sigver):
        t = sigver[0]
        with pytest.raises(Exception):
            mldsa.MLDSA87PublicKey.from_public_bytes(bytes.fromhex(t["pk"])[:-1])

    def test_empty_signature_rejected(self, sigver):
        t = sigver[0]
        pk = mldsa.MLDSA87PublicKey.from_public_bytes(bytes.fromhex(t["pk"]))
        with pytest.raises(InvalidSignature):
            pk.verify(b"", bytes.fromhex(t["message"]), _ctx(t["context"]))


class TestSelfConsistency:
    def test_sign_verify_roundtrip(self):
        k = mldsa.MLDSA87PrivateKey.generate()
        sig = k.sign(b"probe")
        assert len(sig) == SIGNATURE_BYTES
        k.public_key().verify(sig, b"probe")

    def test_public_key_length(self):
        k = mldsa.MLDSA87PrivateKey.generate()
        assert len(k.public_key().public_bytes_raw()) == PUBLIC_KEY_BYTES

    def test_seed_length(self):
        k = mldsa.MLDSA87PrivateKey.generate()
        assert len(k.private_bytes_raw()) == SEED_BYTES

    def test_tampered_signature_fails(self):
        k = mldsa.MLDSA87PrivateKey.generate()
        sig = bytearray(k.sign(b"probe"))
        sig[0] ^= 0x01
        with pytest.raises(InvalidSignature):
            k.public_key().verify(bytes(sig), b"probe")

    def test_wrong_message_fails(self):
        k = mldsa.MLDSA87PrivateKey.generate()
        sig = k.sign(b"probe")
        with pytest.raises(InvalidSignature):
            k.public_key().verify(sig, b"probe2")

    def test_context_changes_signature(self):
        k = mldsa.MLDSA87PrivateKey.generate()
        sig = k.sign(b"probe", b"ctx")
        k.public_key().verify(sig, b"probe", b"ctx")
        with pytest.raises(InvalidSignature):
            k.public_key().verify(sig, b"probe")

    def test_seed_roundtrip(self):
        k = mldsa.MLDSA87PrivateKey.generate()
        seed = k.private_bytes_raw()
        k2 = mldsa.MLDSA87PrivateKey.from_seed_bytes(seed)
        assert k2.public_key().public_bytes_raw() == k.public_key().public_bytes_raw()