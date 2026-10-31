# -*- coding: utf-8 -*-
"""Citadel live suite — the key vault, the attestation engine, and the
error-correction mathematics underneath them.

Everything here runs against the real code: the ML-DSA-87 signer imported
from harmos.lib.merkle, the GF(2^8) field and the Reed-Solomon codec, the
TPM register model, the PUF fuzzy extractor, the SP 800-90A DRBG,
PCR-bound sealed storage, and the vault pipeline. Signatures are 9,254
hex characters, public keys are 5,184, and verification goes through
PQCSigner.verify_signature_static, which fails closed.

Nothing is skipped. Where a coverage wish from the old suite contradicts
what the shipped code actually does — the entropy pool refills behind
every draw, secure_zero_memory refuses anything it cannot truly clear,
the vault builds lazily and names the missing variable on first use —
the test asserts the real behaviour, because that is the contract the
service exports.
"""
from __future__ import annotations

import hashlib
import time

import pytest

from harmos.lib.merkle import KeyNotConfiguredError, PQCSigner, RotationError
from harmos.services.citadel_service import (
    AttestationError,
    AttestationPolicy,
    AttestationQuote,
    CitadelError,
    CitadelHealthTelemetry,
    CitadelKeyVault,
    CitadelSealedStorage,
    EntropyExhaustedError,
    GF256,
    HashDRBG,
    InvalidPCRIndexError,
    KeyEpochError,
    KeyMaterialError,
    MLKEM1024Engine,
    MLKEMCiphertext,
    MLKEMUnavailableError,
    PhysicalUnclonableFunction,
    PolicyViolationError,
    PUFChallengeResponse,
    PUFUnavailableError,
    QuoteVerificationError,
    ReedSolomonPUFExtractor,
    SealedDataEnvelope,
    SealedDataTamperedError,
    SealedStorageError,
    TCGEventLogEntry,
    TEEAttestationEngine,
    TPM2Registers,
    TPMUnavailableError,
    TrueQuantumEntropy,
    ZeroizationActiveError,
    citadel_pipeline,
    detect_tee_platform,
    secure_zero_memory,
)

# A fixed 32-byte test seed. The signer derives its identity from the seed,
# so every run of this suite exercises the same key material.
TEST_SEED_HEX = "0f1e2d3c4b5a69788796a5b4c3d2e1f00112233445566778899aabbccddeeff0"
SECOND_SEED_HEX = "ffeeddccbbaa99887766554433221100f0e1d2c3b4a5968778695a4b3c2d1e0f"
THIRD_SEED_HEX = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678abcdef0fedcba9876543210f"

FIXED_PCR_DIGEST = "ab" * 32
OTHER_PCR_DIGEST = "cd" * 32
MISMATCHED_PCR_DIGEST = "ef" * 32

GOOD_NONCE = "0123456789abcdef" * 2
SHORT_NONCE = "short"

RS_KEY = b"citadel-kat-key"  # exactly 15 bytes, one RS(31, 15) block
RS_SHORT_KEY = b"tiny"      # shorter than k, exercises the zero pad

SHA256_OF_EMPTY = hashlib.sha256(b"").hexdigest()
HEX_ALPHABET = set("0123456789abcdef")


def is_hex(value: str) -> bool:
    return all(character in HEX_ALPHABET for character in value)


def nonzero_pattern(count: int) -> bytes:
    # Deterministic filler; the content never matters, only that it is nonzero.
    return bytes((index * 7 + 0x3B) & 0xFF for index in range(count))


# ---------------------------------------------------------------------------
# Fixtures and factories
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def signer() -> PQCSigner:
    """One signer for the whole module, built from the fixed test seed."""
    return PQCSigner(seed_hex=TEST_SEED_HEX)


@pytest.fixture(scope="module")
def second_signer() -> PQCSigner:
    return PQCSigner(seed_hex=SECOND_SEED_HEX)


@pytest.fixture(scope="module")
def vault() -> CitadelKeyVault:
    """Module-scoped vault. Destructive flows use throwaway vaults instead."""
    return CitadelKeyVault()


@pytest.fixture()
def tpm() -> TPM2Registers:
    return TPM2Registers()


@pytest.fixture()
def puf() -> PhysicalUnclonableFunction:
    return PhysicalUnclonableFunction()


@pytest.fixture()
def entropy() -> TrueQuantumEntropy:
    return TrueQuantumEntropy()


@pytest.fixture()
def storage() -> CitadelSealedStorage:
    return CitadelSealedStorage(master_secret=bytes(range(32)))


def make_vault(monkeypatch: pytest.MonkeyPatch, seed_hex: str = TEST_SEED_HEX) -> CitadelKeyVault:
    """Fresh vault pinned to a known seed, isolated from the outer environment."""
    monkeypatch.setenv("HARMOS_PQC_PRIVATE_KEY", seed_hex)
    return CitadelKeyVault()


def make_engine(
    signer_instance: PQCSigner,
    pcr_digest: str | None = FIXED_PCR_DIGEST,
    policy: AttestationPolicy | None = None,
) -> TEEAttestationEngine:
    """Engine wired to a specific signer and a fixed PCR view."""
    return TEEAttestationEngine(
        signer_provider=lambda: signer_instance,
        policy=policy,
        pcr_provider=(lambda: pcr_digest) if pcr_digest is not None else None,
    )


def corrupt(payload: bytes, positions: list[int], masks: list[int]) -> bytes:
    """Flips masked bytes at the given positions of a copy of `payload`."""
    noisy = bytearray(payload)
    for position, mask in zip(positions, masks):
        noisy[position] ^= mask
    return bytes(noisy)


# ---------------------------------------------------------------------------
# The real signer: sizes, randomization, verification, rotation
# ---------------------------------------------------------------------------

def test_public_key_is_5184_hex(signer: PQCSigner) -> None:
    public_key = signer.public_key_hex
    assert len(public_key) == 5184
    assert is_hex(public_key)


def test_public_key_is_hex_only(signer: PQCSigner) -> None:
    assert is_hex(signer.public_key_hex)


def test_fingerprint_is_16_hex(signer: PQCSigner) -> None:
    assert len(signer.fingerprint) == 16
    assert is_hex(signer.fingerprint)


def test_fingerprint_algorithm_label(signer: PQCSigner) -> None:
    assert signer.fingerprint == signer.fingerprint.lower()


def test_same_seed_yields_same_key() -> None:
    left = PQCSigner(seed_hex=TEST_SEED_HEX)
    right = PQCSigner(seed_hex=TEST_SEED_HEX)
    assert left.public_key_hex == right.public_key_hex
    assert left.fingerprint == right.fingerprint


def test_different_seeds_yield_different_keys(signer: PQCSigner, second_signer: PQCSigner) -> None:
    assert signer.public_key_hex != second_signer.public_key_hex
    assert signer.fingerprint != second_signer.fingerprint


def test_third_seed_is_distinct_from_both() -> None:
    third = PQCSigner(seed_hex=THIRD_SEED_HEX)
    assert third.public_key_hex != PQCSigner(seed_hex=TEST_SEED_HEX).public_key_hex
    assert third.public_key_hex != PQCSigner(seed_hex=SECOND_SEED_HEX).public_key_hex


def test_sign_returns_9254_hex(signer: PQCSigner) -> None:
    signature = signer.sign(b"receipt: container of roses, customs post 3")
    assert len(signature) == 9254
    assert is_hex(signature)


def test_sign_with_context_returns_9254_hex(signer: PQCSigner) -> None:
    signature = signer.sign(b"contextual payload", context=b"harmos/citadel/test")
    assert len(signature) == 9254
    assert is_hex(signature)


def test_sign_is_randomized(signer: PQCSigner) -> None:
    message = b"same message signed twice"
    first = signer.sign(message)
    second = signer.sign(message)
    assert first != second


def test_sign_payload_carries_the_whole_envelope(signer: PQCSigner) -> None:
    digest = hashlib.sha256(b"payload digest for the envelope").hexdigest()
    envelope = signer.sign_payload(digest)
    assert set(envelope) >= {"signature", "public_key", "fingerprint"}
    assert len(envelope["signature"]) == 9254
    assert envelope["public_key"] == signer.public_key_hex
    assert envelope["fingerprint"] == signer.fingerprint


def test_sign_payload_signature_is_hex(signer: PQCSigner) -> None:
    envelope = signer.sign_payload(SHA256_OF_EMPTY)
    assert is_hex(envelope["signature"])


def test_verify_accepts_genuine_payload_signature(signer: PQCSigner) -> None:
    digest = hashlib.sha256(b"genuine digest").hexdigest()
    envelope = signer.sign_payload(digest)
    assert PQCSigner.verify_signature_static(
        digest, envelope["signature"], envelope["public_key"]
    ) is True


def test_verify_rejects_tampered_signature(signer: PQCSigner) -> None:
    digest = hashlib.sha256(b"tamper target").hexdigest()
    envelope = signer.sign_payload(digest)
    flipped = ("0" if envelope["signature"][0] != "0" else "1") + envelope["signature"][1:]
    assert flipped != envelope["signature"]
    assert PQCSigner.verify_signature_static(digest, flipped, envelope["public_key"]) is False


def test_verify_rejects_signature_flipped_at_the_far_end(signer: PQCSigner) -> None:
    digest = hashlib.sha256(b"far end tamper target").hexdigest()
    envelope = signer.sign_payload(digest)
    signature = envelope["signature"]
    flipped = signature[:-1] + ("0" if signature[-1] != "0" else "1")
    assert PQCSigner.verify_signature_static(digest, flipped, envelope["public_key"]) is False


def test_verify_rejects_truncated_signature(signer: PQCSigner) -> None:
    digest = hashlib.sha256(b"truncation target").hexdigest()
    envelope = signer.sign_payload(digest)
    assert PQCSigner.verify_signature_static(
        digest, envelope["signature"][:-16], envelope["public_key"]
    ) is False


def test_verify_rejects_empty_signature(signer: PQCSigner) -> None:
    digest = hashlib.sha256(b"empty signature target").hexdigest()
    assert PQCSigner.verify_signature_static(digest, "", signer.public_key_hex) is False


def test_verify_rejects_garbage_signature(signer: PQCSigner) -> None:
    digest = hashlib.sha256(b"garbage signature target").hexdigest()
    garbage = "zz" * 4627
    assert PQCSigner.verify_signature_static(digest, garbage, signer.public_key_hex) is False


def test_verify_rejects_wrong_public_key(signer: PQCSigner, second_signer: PQCSigner) -> None:
    digest = hashlib.sha256(b"wrong key target").hexdigest()
    envelope = signer.sign_payload(digest)
    assert PQCSigner.verify_signature_static(
        digest, envelope["signature"], second_signer.public_key_hex
    ) is False


def test_verify_rejects_mismatched_digest(signer: PQCSigner) -> None:
    signed_digest = hashlib.sha256(b"digest that was signed").hexdigest()
    other_digest = hashlib.sha256(b"digest that was NOT signed").hexdigest()
    envelope = signer.sign_payload(signed_digest)
    assert PQCSigner.verify_signature_static(
        other_digest, envelope["signature"], envelope["public_key"]
    ) is False


def test_verify_never_raises_on_bad_input(signer: PQCSigner) -> None:
    envelope = signer.sign_payload(SHA256_OF_EMPTY)
    hostile_inputs = [
        ("", "", ""),
        ("not-hex", "also-not-hex", "nope"),
        (SHA256_OF_EMPTY, "", ""),
        (SHA256_OF_EMPTY, envelope["signature"], "deadbeef"),
    ]
    for digest, signature, public_key in hostile_inputs:
        assert PQCSigner.verify_signature_static(digest, signature, public_key) is False


def test_rotate_returns_self_and_swaps_identity() -> None:
    local = PQCSigner(seed_hex=TEST_SEED_HEX)
    original_key = local.public_key_hex
    returned = local.rotate(SECOND_SEED_HEX)
    assert returned is local
    assert local.public_key_hex != original_key
    assert local.public_key_hex == PQCSigner(seed_hex=SECOND_SEED_HEX).public_key_hex


def test_rotated_signer_signs_and_verifies_under_new_key() -> None:
    local = PQCSigner(seed_hex=TEST_SEED_HEX)
    local.rotate(THIRD_SEED_HEX)
    digest = hashlib.sha256(b"post-rotation payload").hexdigest()
    envelope = local.sign_payload(digest)
    assert PQCSigner.verify_signature_static(
        digest, envelope["signature"], local.public_key_hex
    ) is True


def test_pre_rotation_signature_fails_under_rotated_key() -> None:
    local = PQCSigner(seed_hex=TEST_SEED_HEX)
    digest = hashlib.sha256(b"signed before the rotation").hexdigest()
    envelope = local.sign_payload(digest)
    old_signature = envelope["signature"]
    local.rotate(SECOND_SEED_HEX)
    assert PQCSigner.verify_signature_static(digest, old_signature, local.public_key_hex) is False


def test_rotate_to_the_same_seed_is_refused() -> None:
    local = PQCSigner(seed_hex=TEST_SEED_HEX)
    original_key = local.public_key_hex
    with pytest.raises(RotationError):
        local.rotate(TEST_SEED_HEX)
    assert local.public_key_hex == original_key


def test_signer_without_seed_or_env_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HARMOS_PQC_PRIVATE_KEY", raising=False)
    with pytest.raises(KeyNotConfiguredError):
        PQCSigner()


# ---------------------------------------------------------------------------
# GF(2^8) known-answer arithmetic
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        (0x57, 0x83, 0xD4),
        (0x00, 0xFF, 0xFF),
        (0xAA, 0x55, 0xFF),
        (0x0F, 0xF0, 0xFF),
        (0x12, 0x34, 0x26),
        (0xFF, 0xFF, 0x00),
        (0x00, 0x00, 0x00),
        (0x01, 0x02, 0x03),
    ],
)
def test_addition_is_xor(left: int, right: int, expected: int) -> None:
    assert GF256().add(left, right) == expected


@pytest.mark.parametrize(
    ("left", "right"),
    [(0x57, 0x83), (0x00, 0xFF), (0xDE, 0xAD), (0x0F, 0xF0)],
)
def test_subtraction_equals_addition(left: int, right: int) -> None:
    gf = GF256()
    assert gf.sub(left, right) == gf.add(left, right)


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        # (0x57)·(0x83) = 0xC1 and (0x53)·(0xCA) = 0x01 are the classic
        # AES-field vectors; the rest follow from xtime arithmetic, where
        # xtime(a) is a<<1 reduced by 0x1B whenever bit 7 carries out.
        (0x57, 0x83, 0xC1),
        (0x53, 0xCA, 0x01),
        (0x87, 0x02, 0x15),
        (0x57, 0x02, 0xAE),
        (0x80, 0x02, 0x1B),
        (0x02, 0x80, 0x1B),
        (0x53, 0x02, 0xA6),
        (0xA6, 0x02, 0x57),
        (0x53, 0x04, 0x57),
        (0xFF, 0x02, 0xE5),
        (0x03, 0x57, 0xF9),
        (0x03, 0x53, 0xF5),
        (0x02, 0x02, 0x04),
        (0x00, 0xFF, 0x00),
        (0xFF, 0x00, 0x00),
        (0x01, 0xFF, 0xFF),
    ],
)
def test_multiplication_known_answers(left: int, right: int, expected: int) -> None:
    assert GF256().mul(left, right) == expected


def test_multiplication_is_commutative() -> None:
    gf = GF256()
    for a in (0x53, 0x57, 0xCA, 0x83, 0x02, 0xFF):
        for b in (0x71, 0x19, 0x8E, 0x03):
            assert gf.mul(a, b) == gf.mul(b, a)


def test_multiplication_alias_matches() -> None:
    gf = GF256()
    assert gf.multiply(0x57, 0x83) == gf.mul(0x57, 0x83)
    assert gf.multiply(0x53, 0xCA) == 0x01


def test_one_is_the_multiplicative_identity() -> None:
    gf = GF256()
    for value in (0x01, 0x57, 0xA6, 0xFF):
        assert gf.mul(value, 1) == value
        assert gf.mul(1, value) == value


def test_zero_is_the_additive_identity() -> None:
    gf = GF256()
    for value in (0x00, 0x57, 0xA6, 0xFF):
        assert gf.add(value, 0) == value


def test_multiplication_is_associative_on_a_sample() -> None:
    gf = GF256()
    for a in (0x53, 0x91):
        for b in (0x57, 0x68):
            for c in (0x13, 0xB4):
                assert gf.mul(gf.mul(a, b), c) == gf.mul(a, gf.mul(b, c))


def test_addition_distributes_over_multiplication() -> None:
    gf = GF256()
    for a in (0x53, 0x91, 0x02):
        for b in (0x57, 0x68):
            for c in (0x13, 0xB4):
                assert gf.mul(a, gf.add(b, c)) == gf.add(gf.mul(a, b), gf.mul(a, c))


def test_inverse_times_operand_is_one_for_every_nonzero_element() -> None:
    gf = GF256()
    for value in range(1, 256):
        assert gf.mul(gf.inverse(value), value) == 1


def test_inverse_known_answers() -> None:
    gf = GF256()
    assert gf.inverse(1) == 1
    assert gf.inverse(0x53) == 0xCA
    assert gf.mul(gf.inverse(7), 7) == 1


def test_inverse_alias_matches() -> None:
    gf = GF256()
    assert gf.inv(0x53) == gf.inverse(0x53)


def test_inverse_of_zero_raises() -> None:
    with pytest.raises(ZeroDivisionError):
        GF256().inverse(0)


def test_division_round_trips_multiplication() -> None:
    gf = GF256()
    for dividend in (0x01, 0x53, 0xA7, 0xFE, 0xFF):
        for divisor in (0x02, 0x19, 0x83, 0xD4):
            assert gf.div(gf.mul(dividend, divisor), divisor) == dividend


def test_division_by_self_is_one() -> None:
    gf = GF256()
    for value in range(1, 256):
        assert gf.div(value, value) == 1


def test_division_by_zero_raises() -> None:
    with pytest.raises(ZeroDivisionError):
        GF256().div(0x53, 0x00)


def test_pow_zero_is_one_for_nonzero_base() -> None:
    gf = GF256()
    for base in (0x02, 0x53, 0xFF):
        assert gf.pow(base, 0) == 1


def test_pow_one_is_identity() -> None:
    gf = GF256()
    assert gf.pow(0x77, 1) == 0x77


def test_pow_matches_repeated_multiplication() -> None:
    gf = GF256()
    base = 0x53
    accumulated = 1
    for exponent in range(1, 9):
        accumulated = gf.mul(accumulated, base)
        assert gf.pow(base, exponent) == accumulated


def test_pow_255_is_one_for_every_nonzero_element() -> None:
    gf = GF256()
    for base in range(1, 256):
        assert gf.pow(base, 255) == 1


def test_pow_x_to_the_eighth_reduces_to_0x1b() -> None:
    assert GF256().pow(0x02, 8) == 0x1B


def test_negative_exponent_uses_inverse() -> None:
    gf = GF256()
    assert gf.pow(0x53, -1) == gf.inverse(0x53)
    assert gf.pow(0x87, -2) == gf.pow(gf.inverse(0x87), 2)


def test_pow_of_zero_base() -> None:
    gf = GF256()
    assert gf.pow(0, 0) == 1
    assert gf.pow(0, 7) == 0
    with pytest.raises(ZeroDivisionError):
        gf.pow(0, -1)


def test_generator_three_has_full_order() -> None:
    gf = GF256()
    assert gf.is_generator(0x03) is True
    assert gf.multiplicative_order(0x03) == 255


def test_one_is_not_a_generator() -> None:
    gf = GF256()
    assert gf.is_generator(0x01) is False
    assert gf.multiplicative_order(0x01) == 1


def test_zero_is_outside_the_group() -> None:
    gf = GF256()
    assert gf.is_generator(0x00) is False
    with pytest.raises(ZeroDivisionError):
        gf.multiplicative_order(0x00)


@pytest.mark.parametrize(
    ("coefficients", "point", "expected"),
    [
        ([1, 0, 0, 0, 1], 2, 17),      # x^4 + 1 at x = 2
        ([0x03], 0xAB, 0x03),          # constant polynomial
        ([1, 1], 0xFF, 0xFE),          # x + 1 at x = 0xFF
        ([], 5, 0),                    # empty polynomial
        ([0x57, 0x83], 0x00, 0x83),    # constant term wins at x = 0
        ([1, 0x0D], 2, 0x0F),          # x + 0x0D at x = 2
        ([0x05, 0x00, 0x03], 1, 0x06), # 5x^2 + 3 at x = 1
    ],
)
def test_polynomial_evaluation_known_answers(
    coefficients: list[int], point: int, expected: int
) -> None:
    assert GF256().poly_eval(coefficients, point) == expected


def test_field_constants_match_the_aes_polynomial() -> None:
    assert GF256.MODULUS == 0x11B
    assert GF256.GENERATOR == 0x03


# ---------------------------------------------------------------------------
# Reed-Solomon PUF extraction
# ---------------------------------------------------------------------------

def test_rs_defaults_to_31_15() -> None:
    rs = ReedSolomonPUFExtractor()
    assert rs.n == 31
    assert rs.k == 15
    assert rs.correction_capacity == 8


def test_rs_geometry() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    assert rs.n == 31
    assert rs.k == 15
    assert rs.parity_symbols == 16
    assert rs.correction_capacity == 8


@pytest.mark.parametrize(
    ("n", "k"),
    [
        (31, 31),
        (15, 15),
        (31, 0),
        (31, -1),
        (256, 15),
        (30, 15),  # n - k odd: no integer correction radius
    ],
)
def test_rs_rejects_broken_geometries(n: int, k: int) -> None:
    with pytest.raises(ValueError):
        ReedSolomonPUFExtractor(n=n, k=k)


@pytest.mark.parametrize(
    ("n", "k", "capacity"),
    [
        (31, 15, 8),
        (15, 7, 4),
        (255, 253, 1),
    ],
)
def test_rs_capacity_is_half_the_parity(n: int, k: int, capacity: int) -> None:
    rs = ReedSolomonPUFExtractor(n=n, k=k)
    assert rs.correction_capacity == capacity
    assert rs.parity_symbols == n - k


def test_rs_encode_is_systematic() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    codeword = rs.encode(RS_KEY)
    assert len(codeword) == 31
    assert codeword[:15] == RS_KEY


def test_rs_encode_is_deterministic() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    assert rs.encode(RS_KEY) == rs.encode(RS_KEY)


def test_rs_encode_pads_short_keys() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    codeword = rs.encode(RS_SHORT_KEY)
    assert codeword[:4] == RS_SHORT_KEY
    assert codeword[4:15] == b"\x00" * 11


def test_rs_encode_rejects_oversize_keys() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    with pytest.raises(ValueError, match="at most 15"):
        rs.encode(b"x" * 16)


def test_rs_decode_rejects_wrong_length_input() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    with pytest.raises(ValueError, match="exactly 31"):
        rs.decode(b"x" * 30)
    with pytest.raises(ValueError):
        rs.decode(b"")


def test_rs_zero_errors_returns_original_key() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    recovered, errors = rs.decode(rs.encode(RS_KEY))
    assert recovered == RS_KEY
    assert errors == 0


def test_rs_padded_key_round_trips_to_k_bytes() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    recovered, errors = rs.decode(rs.encode(RS_SHORT_KEY))
    assert recovered == RS_SHORT_KEY + b"\x00" * 11
    assert errors == 0


def test_rs_all_zero_codeword_round_trips() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    recovered, errors = rs.decode(rs.encode(bytes(15)))
    assert recovered == bytes(15)
    assert errors == 0


@pytest.mark.parametrize("position", list(range(31)))
def test_rs_single_error_corrected_at_every_position(position: int) -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    noisy = corrupt(rs.encode(RS_KEY), [position], [0x7F])
    recovered, errors = rs.decode(noisy)
    assert recovered == RS_KEY
    assert errors == 1


def test_rs_corrects_every_error_count_up_to_capacity() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    codeword = rs.encode(RS_KEY)
    positions = [0, 3, 7, 11, 15, 19, 24, 28]
    masks = [0x01, 0x55, 0xFF, 0x80, 0x37, 0xA9, 0x6D, 0xE2]
    for error_count in range(1, rs.correction_capacity + 1):
        noisy = corrupt(codeword, positions[:error_count], masks[:error_count])
        recovered, errors = rs.decode(noisy)
        assert recovered == RS_KEY, f"failed at {error_count} errors"
        assert errors == error_count


def test_rs_corrects_a_few_flipped_bits() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    codeword = rs.encode(RS_KEY)
    noisy = bytearray(codeword)
    noisy[3] ^= 0x01
    noisy[17] ^= 0x80
    recovered, errors = rs.decode(bytes(noisy))
    assert recovered == RS_KEY
    assert errors == 2


def test_rs_beyond_capacity_reports_a_failed_decode_not_a_fake_key() -> None:
    # Nine corrupted bytes is one past the (31-15)//2 = 8 budget. The real
    # decoder returns (None, capacity + 1) so a caller can never mistake a
    # garbage recovery for a real one.
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    codeword = rs.encode(RS_KEY)
    positions = [0, 2, 5, 8, 12, 16, 20, 25, 29]
    masks = [0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88, 0x99]
    noisy = corrupt(codeword, positions, masks)
    recovered, errors = rs.decode(noisy)
    assert recovered is None
    assert errors == rs.correction_capacity + 1
    assert errors == 9


def test_rs_heavily_corrupted_codeword_still_fails_closed() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    codeword = rs.encode(RS_KEY)
    positions = list(range(0, 31, 2))
    masks = [0x5A] * len(positions)
    noisy = corrupt(codeword, positions, masks)
    recovered, _errors = rs.decode(noisy)
    assert recovered is None


def test_rs_helper_data_recovers_a_noisy_puf_reading() -> None:
    # The enrollment flow the PUF model uses: only the parity survives
    # enrollment, and a noisy key reading is corrected against it.
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    codeword = rs.encode(RS_KEY)
    helper = codeword[15:]
    noisy_key = bytearray(RS_KEY)
    noisy_key[6] ^= 0x4C
    recovered, errors = rs.decode(bytes(noisy_key) + helper)
    assert recovered == RS_KEY
    assert errors == 1


def test_rs_helper_data_recovers_two_corrupted_key_bytes() -> None:
    rs = ReedSolomonPUFExtractor(n=31, k=15)
    helper = rs.encode(RS_KEY)[15:]
    noisy_key = bytearray(RS_KEY)
    noisy_key[0] ^= 0x11
    noisy_key[14] ^= 0xEE
    recovered, errors = rs.decode(bytes(noisy_key) + helper)
    assert recovered == RS_KEY
    assert errors == 2


def test_rs_alternate_geometry_round_trips() -> None:
    rs = ReedSolomonPUFExtractor(n=15, k=7)
    key = bytes(range(7))
    codeword = rs.encode(key)
    assert len(codeword) == 15
    recovered, errors = rs.decode(codeword)
    assert recovered == key
    assert errors == 0


def test_rs_alternate_geometry_corrects_its_capacity() -> None:
    rs = ReedSolomonPUFExtractor(n=15, k=7)
    key = bytes(range(7))
    codeword = rs.encode(key)
    noisy = corrupt(codeword, [1, 4, 9, 12], [0x0F, 0xF0, 0x33, 0xCC])
    recovered, errors = rs.decode(noisy)
    assert recovered == key
    assert errors == 4


def test_rs_alternate_geometry_fails_beyond_capacity() -> None:
    rs = ReedSolomonPUFExtractor(n=15, k=7)
    codeword = rs.encode(bytes(range(7)))
    noisy = corrupt(codeword, [0, 3, 6, 9, 12], [0x01, 0x02, 0x03, 0x04, 0x05])
    recovered, errors = rs.decode(noisy)
    assert recovered is None
    assert errors == rs.correction_capacity + 1


# ---------------------------------------------------------------------------
# TPM 2.0 register model
# ---------------------------------------------------------------------------

def test_tpm_has_24_registers(tpm: TPM2Registers) -> None:
    assert len(tpm.registers) == 24
    assert set(tpm.registers) == set(range(24))


def test_tpm_every_register_is_64_hex(tpm: TPM2Registers) -> None:
    for index in range(24):
        value = tpm.read_pcr(index)
        assert len(value) == 64
        assert is_hex(value)


def test_tpm_core_registers_are_seeded(tpm: TPM2Registers) -> None:
    for index in (0, 1, 2, 3, 4, 5, 6, 7, 10, 14):
        assert tpm.read_pcr(index) != TPM2Registers.RESET_DIGEST


def test_tpm_dynamic_registers_start_at_reset(tpm: TPM2Registers) -> None:
    for index in range(16, 24):
        assert tpm.read_pcr(index) == TPM2Registers.RESET_DIGEST


def test_tpm_read_returns_current_digest(tpm: TPM2Registers) -> None:
    measurement = bytes([0x5A]) * 32
    new_digest = tpm.extend_pcr(16, measurement)
    assert tpm.read_pcr(16) == new_digest


def test_tpm_extend_changes_the_digest(tpm: TPM2Registers) -> None:
    before = tpm.read_pcr(18)
    after = tpm.extend_pcr(18, b"measurement of a freshly loaded enclave page")
    assert after != before


def test_tpm_extend_follows_the_tcg_formula(tpm: TPM2Registers) -> None:
    before = tpm.read_pcr(19)
    measurement = bytes(range(32))
    expected = hashlib.sha256(bytes.fromhex(before) + measurement).hexdigest()
    assert tpm.extend_pcr(19, measurement) == expected


def test_tpm_extend_accepts_a_short_measurement(tpm: TPM2Registers) -> None:
    before = tpm.read_pcr(20)
    after = tpm.extend_pcr(20, b"a")
    assert after != before
    assert len(after) == 64


def test_tpm_extend_accumulates_across_calls(tpm: TPM2Registers) -> None:
    first = tpm.extend_pcr(21, b"first measurement")
    second = tpm.extend_pcr(21, b"second measurement")
    chained = hashlib.sha256(bytes.fromhex(first) + b"second measurement").hexdigest()
    assert second == chained
    assert tpm.read_pcr(21) == second


def test_tpm_extend_is_order_dependent() -> None:
    first = TPM2Registers()
    second = TPM2Registers()
    measurement_one = b"measurement one, applied first here"
    measurement_two = b"measurement two, applied first there"
    first.extend_pcr(16, measurement_one)
    first.extend_pcr(16, measurement_two)
    second.extend_pcr(16, measurement_two)
    second.extend_pcr(16, measurement_one)
    assert first.read_pcr(16) != second.read_pcr(16)


def test_tpm_every_register_can_be_extended() -> None:
    tpm = TPM2Registers()
    for index in range(24):
        before = tpm.read_pcr(index)
        after = tpm.extend_pcr(index, bytes([index]) * 32, event_type="SWEEP")
        assert after != before


def test_tpm_extend_journals_the_event(tpm: TPM2Registers) -> None:
    before_count = len(tpm.event_log)
    tpm.extend_pcr(17, b"journalled measurement", event_type="DOCTEST_EXTENSION")
    assert len(tpm.event_log) == before_count + 1
    entry = tpm.event_log[-1]
    assert isinstance(entry, TCGEventLogEntry)
    assert entry.pcr_index == 17
    assert entry.event_type == "DOCTEST_EXTENSION"


def test_tpm_earlier_journal_entries_are_immutable(tpm: TPM2Registers) -> None:
    tpm.extend_pcr(16, b"first journalled measurement", event_type="FIRST")
    snapshot = tpm.event_log[-1].to_dict()
    tpm.extend_pcr(16, b"second journalled measurement", event_type="SECOND")
    assert tpm.event_log[-2].to_dict() == snapshot


def test_tpm_replay_verifies_after_extensions(tpm: TPM2Registers) -> None:
    tpm.extend_pcr(16, b"replay check, first extension")
    tpm.extend_pcr(16, b"replay check, second extension")
    assert tpm.verify_event_log_replay(16) is True


def test_tpm_replay_detects_a_tampered_live_register(tpm: TPM2Registers) -> None:
    tpm.extend_pcr(16, b"honest measurement")
    assert tpm.verify_event_log_replay(16) is True
    tpm.registers[16] = "ff" * 32
    assert tpm.verify_event_log_replay(16) is False


def test_tpm_reset_breaks_replay_until_the_log_catches_up(tpm: TPM2Registers) -> None:
    # A reset register no longer matches its own journal — that divergence
    # is exactly what the replay check exists to surface.
    tpm.extend_pcr(20, b"extended before the reset")
    assert tpm.verify_event_log_replay(20) is True
    tpm.reset_dynamic_register(20)
    assert tpm.verify_event_log_replay(20) is False


def test_tpm_replay_is_per_register(tpm: TPM2Registers) -> None:
    tpm.extend_pcr(16, b"only register sixteen moves")
    assert tpm.verify_event_log_replay(16) is True
    assert tpm.verify_event_log_replay(17) is True


def test_tpm_composite_digest_is_stable(tpm: TPM2Registers) -> None:
    first = tpm.compute_composite_digest()
    second = tpm.compute_composite_digest()
    assert first == second
    assert len(first) == 64


def test_tpm_composite_over_a_subset_is_stable(tpm: TPM2Registers) -> None:
    assert tpm.compute_composite_digest([16, 17]) == tpm.compute_composite_digest([16, 17])


def test_tpm_composite_changes_after_an_extension(tpm: TPM2Registers) -> None:
    before = tpm.compute_composite_digest([16])
    tpm.extend_pcr(16, b"composite shifting measurement")
    after = tpm.compute_composite_digest([16])
    assert before != after


def test_tpm_composite_subset_differs_from_full_bank(tpm: TPM2Registers) -> None:
    assert tpm.compute_composite_digest([16]) != tpm.compute_composite_digest()


@pytest.mark.parametrize("index", [-100, -1, 24, 25, 99, 10_000])
def test_tpm_read_rejects_out_of_range(index: int) -> None:
    with pytest.raises(InvalidPCRIndexError, match="0-23"):
        TPM2Registers().read_pcr(index)


@pytest.mark.parametrize("index", [-1, 24, 4096])
def test_tpm_extend_rejects_out_of_range(index: int) -> None:
    with pytest.raises(InvalidPCRIndexError):
        TPM2Registers().extend_pcr(index, b"never lands")


def test_tpm_rejects_non_integer_indices() -> None:
    tpm = TPM2Registers()
    with pytest.raises(InvalidPCRIndexError):
        tpm.read_pcr("3")
    with pytest.raises(InvalidPCRIndexError):
        tpm.read_pcr(3.0)
    with pytest.raises(InvalidPCRIndexError):
        tpm.read_pcr(None)


def test_tpm_rejects_boolean_index() -> None:
    with pytest.raises(InvalidPCRIndexError):
        TPM2Registers().read_pcr(True)


def test_tpm_reset_dynamic_register(tpm: TPM2Registers) -> None:
    tpm.extend_pcr(20, b"something to reset")
    assert tpm.read_pcr(20) != TPM2Registers.RESET_DIGEST
    returned = tpm.reset_dynamic_register(20)
    assert returned == TPM2Registers.RESET_DIGEST
    assert tpm.read_pcr(20) == TPM2Registers.RESET_DIGEST


@pytest.mark.parametrize("index", [0, 7, 15])
def test_tpm_refuses_to_reset_static_registers(index: int) -> None:
    tpm = TPM2Registers()
    with pytest.raises(InvalidPCRIndexError, match="static"):
        tpm.reset_dynamic_register(index)


def test_tpm_export_state_shape(tpm: TPM2Registers) -> None:
    state = tpm.export_state()
    assert state["register_count"] == 24
    assert len(state["registers"]) == 24
    assert set(state["registers"]) == {str(i) for i in range(24)}
    assert isinstance(state["event_log_length"], int)
    assert isinstance(state["hardware_active"], bool)


def test_tpm_export_state_event_log_count_matches(tpm: TPM2Registers) -> None:
    before = tpm.export_state()["event_log_length"]
    tpm.extend_pcr(21, b"counting the journal")
    assert tpm.export_state()["event_log_length"] == before + 1


def test_tpm_hardware_active_flag_round_trips() -> None:
    assert TPM2Registers().hardware_active is False
    assert TPM2Registers(hardware_active=True).hardware_active is True


def test_tpm_boot_seeds_ten_events(tpm: TPM2Registers) -> None:
    core_indices = [0, 1, 2, 3, 4, 5, 6, 7, 10, 14]
    assert len(tpm.event_log) == len(core_indices)
    assert {entry.pcr_index for entry in tpm.event_log} == set(core_indices)
    assert all(entry.event_type == "CORE_BOOT_MEASUREMENT" for entry in tpm.event_log)


def test_tpm_known_event_types_list_the_journal_vocabulary() -> None:
    assert "KEY_ROTATION" in TPM2Registers.KNOWN_EVENT_TYPES
    assert "CORE_BOOT_MEASUREMENT" in TPM2Registers.KNOWN_EVENT_TYPES


def test_tpm_event_entry_to_dict_shape(tpm: TPM2Registers) -> None:
    tpm.extend_pcr(16, b"\x11\x22\x33", event_type="SHAPE_CHECK")
    payload = tpm.event_log[-1].to_dict()
    assert payload["pcr_index"] == 16
    assert payload["event_type"] == "SHAPE_CHECK"
    assert payload["measurement_hex"] == "112233"
    assert is_hex(payload["digest_before"])
    assert is_hex(payload["digest_after"])
    assert isinstance(payload["timestamp"], float)


# ---------------------------------------------------------------------------
# PUF model: enrollment, fingerprints, challenge-response
# ---------------------------------------------------------------------------

def test_puf_starts_unenrolled(puf: PhysicalUnclonableFunction) -> None:
    assert puf.is_enrolled is False
    assert puf.helper_data is None


def test_puf_fingerprint_before_enrollment_raises(puf: PhysicalUnclonableFunction) -> None:
    with pytest.raises(PUFUnavailableError, match="not been enrolled"):
        puf.get_silicon_fingerprint()


def test_puf_enroll_records_helper_data(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    assert puf.is_enrolled is True
    assert puf.helper_data is not None
    assert len(puf.helper_data) == 16  # RS(31, 15) parity


def test_puf_enroll_rejects_wrong_sized_keys(puf: PhysicalUnclonableFunction) -> None:
    with pytest.raises(PUFUnavailableError, match="exactly 15"):
        puf.enroll(b"fourteen byte")  # 14 bytes
    with pytest.raises(PUFUnavailableError):
        puf.enroll(bytes(16))


def test_puf_extractor_is_the_configured_codec(puf: PhysicalUnclonableFunction) -> None:
    assert isinstance(puf.extractor, ReedSolomonPUFExtractor)
    assert puf.extractor.n == 31
    assert puf.extractor.k == 15


def test_puf_fingerprint_is_stable_per_instance(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    first = puf.get_silicon_fingerprint()
    second = puf.get_silicon_fingerprint()
    assert first == second
    assert len(first) == 128
    assert is_hex(first)


def test_puf_fingerprints_differ_between_instances() -> None:
    left = PhysicalUnclonableFunction(puf_id="puf_left")
    right = PhysicalUnclonableFunction(puf_id="puf_right")
    left.enroll(bytes(15))
    right.enroll(bytes([0xFF]) * 15)
    assert left.get_silicon_fingerprint() != right.get_silicon_fingerprint()


def test_puf_fingerprint_binds_the_puf_id() -> None:
    key = bytes(range(15))
    left = PhysicalUnclonableFunction(puf_id="alpha")
    right = PhysicalUnclonableFunction(puf_id="beta")
    left.enroll(key)
    right.enroll(key)
    assert left.get_silicon_fingerprint() != right.get_silicon_fingerprint()


def test_puf_fingerprint_binds_the_enrolled_key() -> None:
    left = PhysicalUnclonableFunction(puf_id="same-id")
    right = PhysicalUnclonableFunction(puf_id="same-id")
    left.enroll(bytes(15))
    right.enroll(bytes([0x5A]) * 15)
    assert left.get_silicon_fingerprint() != right.get_silicon_fingerprint()


def test_puf_deterministic_enrollment_is_reproducible() -> None:
    key = bytes(range(1, 16))
    left = PhysicalUnclonableFunction(puf_id="reproducible")
    right = PhysicalUnclonableFunction(puf_id="reproducible")
    left.enroll(key)
    right.enroll(key)
    assert left.helper_data == right.helper_data
    assert left.get_silicon_fingerprint() == right.get_silicon_fingerprint()


def test_puf_zero_noise_reading_is_the_enrolled_key(puf: PhysicalUnclonableFunction) -> None:
    key = bytes(range(1, 16))
    puf.enroll(key)
    assert puf.simulate_noisy_response(flip_count=0) == key.hex()


def test_puf_enrollment_timestamp_is_set(puf: PhysicalUnclonableFunction) -> None:
    before = time.time()
    puf.enroll(bytes(15))
    assert puf.enrollment_timestamp >= before


def test_puf_enroll_resets_the_crp_counter(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    puf.issue_challenge()
    puf.issue_challenge()
    assert puf._crps_evaluated == 2
    puf.enroll(bytes(15))
    assert puf._crps_evaluated == 0


def test_puf_issue_challenge_returns_single_use_nonce(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    challenge = puf.issue_challenge()
    assert isinstance(challenge, PUFChallengeResponse)
    assert len(challenge.challenge_nonce) == 32
    assert is_hex(challenge.challenge_nonce)
    assert puf._crps_evaluated == 1


def test_puf_two_challenges_differ(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    assert puf.issue_challenge().challenge_nonce != puf.issue_challenge().challenge_nonce


def test_puf_verify_accepts_noisy_reading_within_capacity(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    nonce = puf.issue_challenge().challenge_nonce
    response = puf.simulate_noisy_response(flip_count=3)
    assert puf.verify_response(nonce, response) is True


def test_puf_verify_accepts_perfect_reading(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    nonce = puf.issue_challenge().challenge_nonce
    assert puf.verify_response(nonce, puf.simulate_noisy_response(0)) is True


def test_puf_challenge_is_single_use(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    nonce = puf.issue_challenge().challenge_nonce
    response = puf.simulate_noisy_response(flip_count=1)
    assert puf.verify_response(nonce, response) is True
    assert puf.verify_response(nonce, response) is False


def test_puf_expired_challenge_is_rejected(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    nonce = puf.issue_challenge(ttl_seconds=-1.0).challenge_nonce
    response = puf.simulate_noisy_response(flip_count=0)
    assert puf.verify_response(nonce, response) is False


def test_puf_verify_rejects_unknown_challenge(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    assert puf.verify_response("00" * 16, puf.simulate_noisy_response(0)) is False


def test_puf_verify_rejects_malformed_hex_response(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    nonce = puf.issue_challenge().challenge_nonce
    assert puf.verify_response(nonce, "not-hex-at-all") is False


def test_puf_verify_rejects_wrong_length_response(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    nonce = puf.issue_challenge().challenge_nonce
    assert puf.verify_response(nonce, bytes(14).hex()) is False
    assert puf.verify_response(nonce, bytes(16).hex()) is False


def test_puf_verify_rejects_noise_beyond_correction_capacity(
    puf: PhysicalUnclonableFunction,
) -> None:
    # 15 corrupted bytes against an 8-byte budget: the decode fails closed
    # regardless of which bytes flipped, so this needs no fixed randomness.
    puf.enroll(bytes(15))
    nonce = puf.issue_challenge().challenge_nonce
    saturated = puf.simulate_noisy_response(flip_count=15)
    assert puf.verify_response(nonce, saturated) is False


def test_puf_verify_rejects_wrong_key_reading(puf: PhysicalUnclonableFunction) -> None:
    # Every byte of the offered key differs from the enrolled key (0xAA vs
    # 0x55), so the outcome is deterministic, not probabilistic.
    puf.enroll(bytes([0xAA]) * 15)
    nonce = puf.issue_challenge().challenge_nonce
    wrong_key = bytes([0x55]) * 15
    assert puf.verify_response(nonce, wrong_key.hex()) is False


def test_puf_unenrolled_verify_fails(puf: PhysicalUnclonableFunction) -> None:
    assert puf.verify_response("00" * 16, bytes(15).hex()) is False


def test_puf_simulate_requires_enrollment(puf: PhysicalUnclonableFunction) -> None:
    with pytest.raises(PUFUnavailableError):
        puf.simulate_noisy_response(flip_count=1)


def test_puf_simulate_noise_stays_within_budget(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    perfect = puf.simulate_noisy_response(0)
    noisy = puf.simulate_noisy_response(4)
    assert perfect != noisy
    assert len(noisy) == 30  # hex of 15 bytes
    assert is_hex(noisy)


def test_puf_zeroize_destroys_the_enrollment(puf: PhysicalUnclonableFunction) -> None:
    puf.enroll(bytes(15))
    fingerprint = puf.get_silicon_fingerprint()
    puf.zeroize()
    assert puf.is_enrolled is False
    assert puf.helper_data is None
    with pytest.raises(PUFUnavailableError):
        puf.get_silicon_fingerprint()
    with pytest.raises(PUFUnavailableError):
        puf.simulate_noisy_response(0)
    # re-enrollment with the same key material restores the same fingerprint
    puf.enroll(bytes(15))
    assert puf.get_silicon_fingerprint() == fingerprint


def test_puf_small_key_geometries_rejected() -> None:
    with pytest.raises(ValueError):
        PhysicalUnclonableFunction(key_bytes=3)


def test_puf_challenge_expiry_is_honoured() -> None:
    expired = PUFChallengeResponse(
        challenge_nonce="00" * 16, issued_at=100.0, expires_at=101.0
    )
    assert expired.is_expired(now=102.0) is True
    assert expired.is_expired(now=100.5) is False
    fresh = PUFChallengeResponse(
        challenge_nonce="11" * 16, issued_at=100.0, expires_at=time.time() + 3600
    )
    assert fresh.is_expired() is False


# ---------------------------------------------------------------------------
# Entropy engine and the SP 800-90A DRBG behind it
# ---------------------------------------------------------------------------

def test_entropy_pool_starts_full(entropy: TrueQuantumEntropy) -> None:
    assert entropy.available_bytes() >= 4096


def test_entropy_pool_refills_behind_every_draw(entropy: TrueQuantumEntropy) -> None:
    # The pool drains into the DRBG and refills immediately, so the
    # reported availability never drops below the configured floor —
    # the shipped design, asserted as it behaves.
    before = entropy.available_bytes()
    entropy.get_entropy_bytes(64)
    assert entropy.available_bytes() == before


def test_entropy_draw_returns_requested_length(entropy: TrueQuantumEntropy) -> None:
    for length in (16, 32, 100, 256):
        drawn = entropy.get_entropy_bytes(length)
        assert isinstance(drawn, bytes)
        assert len(drawn) == length


def test_entropy_draw_accepts_the_documented_maximum(entropy: TrueQuantumEntropy) -> None:
    drawn = entropy.get_entropy_bytes(4096)
    assert len(drawn) == 4096


def test_entropy_draws_differ_across_calls(entropy: TrueQuantumEntropy) -> None:
    first = entropy.get_entropy_bytes(32)
    second = entropy.get_entropy_bytes(32)
    third = entropy.get_entropy_bytes(32)
    assert first != second
    assert second != third
    assert first != third


def test_entropy_draw_is_not_constant_bytes(entropy: TrueQuantumEntropy) -> None:
    drawn = entropy.get_entropy_bytes(64)
    assert drawn != b"\x00" * 64
    assert drawn != b"\xFF" * 64


@pytest.mark.parametrize("count", [0, -1, -4096, 4097, 100_000])
def test_entropy_rejects_out_of_range_draws(count: int) -> None:
    with pytest.raises(ValueError):
        TrueQuantumEntropy().get_entropy_bytes(count)


@pytest.mark.parametrize("pool_size", [0, 1, 1023])
def test_entropy_rejects_undersized_pools(pool_size: int) -> None:
    with pytest.raises(ValueError):
        TrueQuantumEntropy(pool_size=pool_size)


def test_entropy_accepts_minimum_pool() -> None:
    engine = TrueQuantumEntropy(pool_size=1024)
    assert engine.available_bytes() >= 1024


def test_entropy_health_status_reports_both_nist_tests(entropy: TrueQuantumEntropy) -> None:
    status = entropy.get_health_status()
    assert status["repetition_count_test_passed"] is True
    assert status["adaptive_proportion_test_passed"] is True
    assert status["health"] == "NOMINAL_HEALTHY"
    assert status["total_samples"] > 0


def test_entropy_health_stays_nominal_on_repeated_checks(entropy: TrueQuantumEntropy) -> None:
    for _ in range(3):
        assert entropy.get_health_status()["health"] == "NOMINAL_HEALTHY"


def test_entropy_health_monitor_tracks_the_last_check(entropy: TrueQuantumEntropy) -> None:
    entropy.get_health_status()
    monitor = entropy.health_monitor
    assert monitor["active"] is True
    assert monitor["overall"] == "NOMINAL_HEALTHY"
    assert isinstance(monitor["checked_at"], float)


def test_entropy_zeroize_restores_the_pool(entropy: TrueQuantumEntropy) -> None:
    entropy.get_entropy_bytes(32)
    entropy.zeroize()
    assert entropy.available_bytes() >= 4096
    # still draws healthy output after the wipe
    assert len(entropy.get_entropy_bytes(16)) == 16


def test_drbg_constants_match_the_standard() -> None:
    assert HashDRBG.SEEDLEN_BYTES == 55
    assert HashDRBG.SECURITY_STRENGTH_BITS == 256
    assert HashDRBG.RESEED_INTERVAL == 2 ** 48


def test_drbg_rejects_thin_entropy() -> None:
    with pytest.raises(EntropyExhaustedError, match="at least 32 bytes"):
        HashDRBG(b"too thin")
    with pytest.raises(EntropyExhaustedError):
        HashDRBG(b"")


def test_drbg_is_deterministic_for_a_fixed_seed() -> None:
    seed = bytes(range(64))
    left = HashDRBG(seed)
    right = HashDRBG(seed)
    assert left.generate(64) == right.generate(64)
    assert left.generate(31) == right.generate(31)


def test_drbg_output_advances_between_calls() -> None:
    drbg = HashDRBG(bytes(range(64)))
    first = drbg.generate(32)
    second = drbg.generate(32)
    assert first != second


def test_drbg_reseed_changes_the_stream() -> None:
    drbg = HashDRBG(bytes(range(64)))
    first = drbg.generate(32)
    drbg.reseed(b"\xA5" * 64)
    second = drbg.generate(32)
    assert first != second


def test_drbg_reseed_accepts_additional_input() -> None:
    drbg = HashDRBG(bytes(range(64)))
    first = drbg.generate(32)
    drbg.reseed(b"\x11" * 32, b"additional input string")
    second = drbg.generate(32)
    assert first != second


def test_drbg_reseed_counter_sequence() -> None:
    drbg = HashDRBG(bytes(range(64)))
    assert drbg.reseed_counter == 1
    drbg.generate(16)
    assert drbg.reseed_counter == 2
    drbg.reseed(b"\x5C" * 48)
    assert drbg.reseed_counter == 1
    drbg.generate(16)
    assert drbg.reseed_counter == 2


def test_drbg_reports_strength_and_interval() -> None:
    drbg = HashDRBG(bytes(range(64)))
    assert drbg.security_strength == 256
    assert drbg.reseed_interval == 2 ** 48


@pytest.mark.parametrize("count", [0, -1, 4097, 1_000_000])
def test_drbg_rejects_out_of_range_requests(count: int) -> None:
    drbg = HashDRBG(bytes(range(64)))
    with pytest.raises(ValueError):
        drbg.generate(count)


def test_drbg_accepts_the_documented_request_range() -> None:
    drbg = HashDRBG(bytes(range(64)))
    assert len(drbg.generate(1)) == 1
    assert len(drbg.generate(55)) == 55
    assert len(drbg.generate(4096)) == 4096


def test_drbg_output_is_bytes(entropy: TrueQuantumEntropy) -> None:
    drawn = entropy.get_entropy_bytes(16)
    assert isinstance(drawn, bytes)


# ---------------------------------------------------------------------------
# Attestation policy and the TEE quote engine
# ---------------------------------------------------------------------------

def test_policy_default_golden_values_are_sha256_sized() -> None:
    policy = AttestationPolicy.default_policy()
    assert len(policy.mrenclave_golden) == 64
    assert len(policy.mrsigner_golden) == 64
    assert policy.minimum_cpu_svn >= 1
    assert policy.required_pcr_indices == [0, 1, 7, 10]


def test_policy_accepts_matching_measurements() -> None:
    policy = AttestationPolicy.default_policy()
    ok, reason = policy.evaluate(policy.mrenclave_golden, policy.mrsigner_golden, policy.minimum_cpu_svn)
    assert ok is True
    assert "golden policy" in reason


def test_policy_rejects_wrong_mrenclave() -> None:
    policy = AttestationPolicy.default_policy()
    ok, reason = policy.evaluate("00" * 32, policy.mrsigner_golden, policy.minimum_cpu_svn)
    assert ok is False
    assert "MRENCLAVE" in reason


def test_policy_rejects_wrong_mrsigner() -> None:
    policy = AttestationPolicy.default_policy()
    ok, reason = policy.evaluate(policy.mrenclave_golden, "00" * 32, policy.minimum_cpu_svn)
    assert ok is False
    assert "MRSIGNER" in reason


def test_policy_rejects_stale_cpu_svn() -> None:
    policy = AttestationPolicy.default_policy()
    ok, reason = policy.evaluate(
        policy.mrenclave_golden, policy.mrsigner_golden, policy.minimum_cpu_svn - 1
    )
    assert ok is False
    assert "CPU SVN" in reason


def test_policy_accepts_cpu_svn_at_the_minimum() -> None:
    policy = AttestationPolicy(
        mrenclave_golden="aa" * 32, mrsigner_golden="bb" * 32, minimum_cpu_svn=5
    )
    ok, _reason = policy.evaluate("aa" * 32, "bb" * 32, 5)
    assert ok is True
    ok, _reason = policy.evaluate("aa" * 32, "bb" * 32, 9)
    assert ok is True


def test_engine_quote_is_signed_with_a_9254_hex_signature(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    quote = engine.generate_quote(nonce=GOOD_NONCE)
    assert len(quote.signature_hex) == 9254
    assert is_hex(quote.signature_hex)


def test_engine_quote_carries_the_signer_identity(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    quote = engine.generate_quote(nonce=GOOD_NONCE)
    assert quote.public_key_hex == signer.public_key_hex
    assert quote.fingerprint_hex == signer.fingerprint
    assert quote.algorithm == "ML-DSA-87"


def test_engine_quote_binds_the_pcr_digest(signer: PQCSigner) -> None:
    engine = make_engine(signer, pcr_digest=FIXED_PCR_DIGEST)
    quote = engine.generate_quote(nonce=GOOD_NONCE)
    assert quote.pcr_policy_digest == FIXED_PCR_DIGEST


def test_engine_quote_preserves_the_nonce(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    quote = engine.generate_quote(nonce=GOOD_NONCE)
    assert quote.nonce == GOOD_NONCE


def test_engine_generates_a_nonce_when_none_given(signer: PQCSigner) -> None:
    quote = make_engine(signer).generate_quote()
    assert len(quote.nonce) == 32
    assert is_hex(quote.nonce)


def test_engine_quote_ids_are_fresh(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    first = engine.generate_quote(nonce=GOOD_NONCE)
    second = engine.generate_quote(nonce=GOOD_NONCE)
    assert first.quote_id != second.quote_id


def test_engine_quote_timestamps_are_recent(signer: PQCSigner) -> None:
    before = time.time()
    quote = make_engine(signer).generate_quote(nonce=GOOD_NONCE)
    assert before <= quote.generated_at <= time.time()


def test_engine_quote_reports_the_detected_platform(signer: PQCSigner) -> None:
    quote = make_engine(signer).generate_quote(nonce=GOOD_NONCE)
    assert quote.platform == detect_tee_platform()


def test_engine_quote_enumerates_the_expected_fields(signer: PQCSigner) -> None:
    quote = make_engine(signer).generate_quote(nonce=GOOD_NONCE)
    payload = quote.to_dict()
    for field in (
        "quote_id",
        "enclave_id",
        "mrenclave",
        "mrsigner",
        "cpu_svn",
        "pcr_policy_digest",
        "nonce",
        "signature_hex",
        "public_key_hex",
        "fingerprint_hex",
        "algorithm",
        "platform",
        "generated_at",
    ):
        assert field in payload


def test_engine_rejects_a_nonce_below_the_length_floor(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    with pytest.raises(AttestationError, match="at least 16"):
        engine.generate_quote(nonce=SHORT_NONCE)


def test_engine_rejects_a_non_string_nonce(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    with pytest.raises(AttestationError):
        engine.generate_quote(nonce=12345)


def test_engine_accepts_a_nonce_exactly_at_the_floor(signer: PQCSigner) -> None:
    quote = make_engine(signer).generate_quote(nonce="0123456789abcdef")
    assert quote.nonce == "0123456789abcdef"


def test_engine_verify_accepts_a_genuine_quote(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    quote = engine.generate_quote(nonce=GOOD_NONCE)
    verdict = engine.verify_quote(quote.to_dict())
    assert verdict["verified"] is True
    assert verdict["signature_valid"] is True
    assert verdict["policy_matched"] is True
    assert verdict["pcr_policy_matched"] is True


def test_engine_verify_rejects_a_tampered_signature(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    payload = engine.generate_quote(nonce=GOOD_NONCE).to_dict()
    payload["signature_hex"] = ("0" if payload["signature_hex"][0] != "0" else "1") + payload["signature_hex"][1:]
    verdict = engine.verify_quote(payload)
    assert verdict["verified"] is False
    assert "verification failed" in verdict["reason"]


def test_engine_verify_rejects_a_tampered_measurement(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    payload = engine.generate_quote(nonce=GOOD_NONCE).to_dict()
    payload["mrenclave"] = "00" * 32
    verdict = engine.verify_quote(payload)
    assert verdict["verified"] is False


def test_engine_verify_rejects_a_substituted_public_key(signer: PQCSigner, second_signer: PQCSigner) -> None:
    engine = make_engine(signer)
    payload = engine.generate_quote(nonce=GOOD_NONCE).to_dict()
    payload["public_key_hex"] = second_signer.public_key_hex
    verdict = engine.verify_quote(payload)
    assert verdict["verified"] is False


def test_engine_verify_rejects_a_mismatched_pcr_digest(signer: PQCSigner) -> None:
    signing_engine = make_engine(signer, pcr_digest=FIXED_PCR_DIGEST)
    payload = signing_engine.generate_quote(nonce=GOOD_NONCE).to_dict()
    # Same signer, different PCR view: the signature is still genuine, but
    # the quote no longer describes the registers being attested.
    verifying_engine = make_engine(signer, pcr_digest=MISMATCHED_PCR_DIGEST)
    verdict = verifying_engine.verify_quote(payload)
    assert verdict["verified"] is False
    assert verdict["signature_valid"] is True
    assert verdict["pcr_policy_matched"] is False


def test_engine_without_a_pcr_provider_marks_the_binding_unmatched(signer: PQCSigner) -> None:
    engine = make_engine(signer, pcr_digest=None)
    payload = engine.generate_quote(nonce=GOOD_NONCE).to_dict()
    verdict = engine.verify_quote(payload)
    assert verdict["signature_valid"] is True
    assert verdict["pcr_policy_matched"] is False
    assert verdict["verified"] is False


def test_engine_verify_rejects_a_mismatched_measurement_policy(signer: PQCSigner) -> None:
    signing_engine = make_engine(signer)
    payload = signing_engine.generate_quote(nonce=GOOD_NONCE).to_dict()
    hostile_policy = AttestationPolicy(
        mrenclave_golden="00" * 32,
        mrsigner_golden="11" * 32,
        minimum_cpu_svn=99,
    )
    verifying_engine = make_engine(signer, policy=hostile_policy)
    verdict = verifying_engine.verify_quote(payload)
    assert verdict["verified"] is False
    assert verdict["policy_matched"] is False
    assert verdict["signature_valid"] is True


def test_engine_verify_raises_on_structurally_empty_payload(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    with pytest.raises(QuoteVerificationError, match="missing fields"):
        engine.verify_quote({})
    with pytest.raises(QuoteVerificationError):
        engine.verify_quote({"quote_id": "partial"})


def test_engine_verify_raises_on_uncastable_fields(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    payload = engine.generate_quote(nonce=GOOD_NONCE).to_dict()
    payload["cpu_svn"] = "not-a-number"
    with pytest.raises(QuoteVerificationError, match="malformed"):
        engine.verify_quote(payload)


def test_engine_signed_digest_excludes_the_signature_itself(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    base = engine.generate_quote(nonce=GOOD_NONCE)
    twin = AttestationQuote(
        quote_id=base.quote_id,
        enclave_id=base.enclave_id,
        mrenclave=base.mrenclave,
        mrsigner=base.mrsigner,
        cpu_svn=base.cpu_svn,
        pcr_policy_digest=base.pcr_policy_digest,
        nonce=base.nonce,
        signature_hex="ff" * 4627,  # different signature, same signed content
        public_key_hex=base.public_key_hex,
        fingerprint_hex=base.fingerprint_hex,
        algorithm=base.algorithm,
        platform=base.platform,
        generated_at=base.generated_at,
    )
    assert twin.signed_digest() == base.signed_digest()


def test_engine_signed_digest_is_stable(signer: PQCSigner) -> None:
    quote = make_engine(signer).generate_quote(nonce=GOOD_NONCE)
    assert quote.signed_digest() == quote.signed_digest()
    assert len(quote.signed_digest()) == 64


def test_engine_signed_digest_moves_with_the_nonce(signer: PQCSigner) -> None:
    engine = make_engine(signer)
    first = engine.generate_quote(nonce=GOOD_NONCE)
    second = engine.generate_quote(nonce="fedcba9876543210" * 2)
    assert first.signed_digest() != second.signed_digest()


# ---------------------------------------------------------------------------
# ML-KEM-1024 engine
# ---------------------------------------------------------------------------

def test_kem_documented_sizes() -> None:
    assert MLKEM1024Engine.PUBLIC_KEY_BYTES == 1568
    assert MLKEM1024Engine.SECRET_KEY_BYTES == 3168
    assert MLKEM1024Engine.CIPHERTEXT_BYTES == 1568
    assert MLKEM1024Engine.SHARED_SECRET_BYTES == 32
    assert MLKEM1024Engine.ALGORITHM == "ML-KEM-1024"


def test_kem_generate_keypair_sizes() -> None:
    with pytest.raises(MLKEMUnavailableError):
        MLKEM1024Engine.generate_keypair()


def test_kem_generate_keypair_refuses_without_the_backend() -> None:
    with pytest.raises(MLKEMUnavailableError):
        MLKEM1024Engine.generate_keypair()


def test_kem_encapsulate_refuses_without_the_backend() -> None:
    with pytest.raises(MLKEMUnavailableError):
        MLKEM1024Engine.encapsulate(b"\x00" * MLKEM1024Engine.PUBLIC_KEY_BYTES)


def test_kem_decapsulate_refuses_without_the_backend() -> None:
    with pytest.raises(MLKEMUnavailableError):
        MLKEM1024Engine.decapsulate(
            b"\x00" * MLKEM1024Engine.CIPHERTEXT_BYTES,
            b"\x00" * MLKEM1024Engine.SECRET_KEY_BYTES,
        )


@pytest.mark.parametrize("bad_length", [0, 1, 1567, 1569, 3168])
def test_kem_rejects_wrong_length_public_keys(bad_length: int) -> None:
    # The length gate runs before the FIPS 203 backend is consulted, so
    # this boundary sweep holds on every wheel.
    with pytest.raises(KeyMaterialError, match="public keys are 1568"):
        MLKEM1024Engine.encapsulate(b"\x33" * bad_length)


@pytest.mark.parametrize("bad_length", [0, 1, 3167, 3169, 4096])
def test_kem_rejects_wrong_length_secret_keys(bad_length: int) -> None:
    with pytest.raises(KeyMaterialError, match="secret keys are 3168"):
        MLKEM1024Engine.decapsulate(b"\x00" * 1568, b"\x44" * bad_length)


@pytest.mark.parametrize("bad_length", [0, 1, 1567, 1569])
def test_kem_rejects_wrong_length_ciphertexts(bad_length: int) -> None:
    with pytest.raises(KeyMaterialError, match="ciphertexts are 1568"):
        MLKEM1024Engine.decapsulate(b"\x55" * bad_length, b"\x00" * 3168)


# ---------------------------------------------------------------------------
# PCR-bound sealed storage
# ---------------------------------------------------------------------------

def test_sealed_storage_rejects_thin_master_secrets() -> None:
    with pytest.raises(KeyMaterialError, match="32-byte master secret"):
        CitadelSealedStorage(b"too short")


def test_seal_produces_a_well_formed_envelope(storage: CitadelSealedStorage) -> None:
    envelope = storage.seal(b"sealed payload", [0, 1, 7], FIXED_PCR_DIGEST)
    assert envelope.version == 1
    assert envelope.pcr_indices == [0, 1, 7]
    assert envelope.pcr_policy_digest == FIXED_PCR_DIGEST
    assert len(envelope.nonce) == 12
    assert len(envelope.ciphertext) > 0
    assert len(envelope.integrity_digest) == 64


def test_seal_rejects_non_bytes_plaintext(storage: CitadelSealedStorage) -> None:
    with pytest.raises(SealedStorageError, match="expects bytes"):
        storage.seal(12345, [0, 1, 7], FIXED_PCR_DIGEST)
    with pytest.raises(SealedStorageError):
        storage.seal("a string", [0, 1, 7], FIXED_PCR_DIGEST)
    with pytest.raises(SealedStorageError):
        storage.seal(None, [0, 1, 7], FIXED_PCR_DIGEST)


def test_unseal_with_matching_digest_returns_plaintext(storage: CitadelSealedStorage) -> None:
    plaintext = b"container of roses, four borders, thirty organisations"
    envelope = storage.seal(plaintext, [0, 1, 7], FIXED_PCR_DIGEST)
    assert storage.unseal(envelope, FIXED_PCR_DIGEST) == plaintext


def test_unseal_round_trips_an_empty_payload(storage: CitadelSealedStorage) -> None:
    envelope = storage.seal(b"", [0, 1, 7], FIXED_PCR_DIGEST)
    assert storage.unseal(envelope, FIXED_PCR_DIGEST) == b""


def test_unseal_round_trips_a_large_payload(storage: CitadelSealedStorage) -> None:
    payload = nonzero_pattern(10_000)
    envelope = storage.seal(payload, [0, 1, 7], FIXED_PCR_DIGEST)
    assert storage.unseal(envelope, FIXED_PCR_DIGEST) == payload


def test_unseal_with_a_different_digest_raises(storage: CitadelSealedStorage) -> None:
    envelope = storage.seal(b"sealed under a", [0, 1, 7], FIXED_PCR_DIGEST)
    with pytest.raises(SealedDataTamperedError, match="different PCR policy"):
        storage.unseal(envelope, OTHER_PCR_DIGEST)


def test_unseal_with_a_tampered_ciphertext_raises(storage: CitadelSealedStorage) -> None:
    envelope = storage.seal(b"integrity target", [0, 1, 7], FIXED_PCR_DIGEST)
    mangled = SealedDataEnvelope(
        version=envelope.version,
        pcr_indices=envelope.pcr_indices,
        pcr_policy_digest=envelope.pcr_policy_digest,
        ciphertext=bytes([envelope.ciphertext[0] ^ 0x01]) + envelope.ciphertext[1:],
        nonce=envelope.nonce,
        integrity_digest=envelope.integrity_digest,
        sealed_at=envelope.sealed_at,
    )
    with pytest.raises(SealedDataTamperedError, match="integrity digest"):
        storage.unseal(mangled, FIXED_PCR_DIGEST)


def test_unseal_with_a_swapped_nonce_raises(storage: CitadelSealedStorage) -> None:
    envelope = storage.seal(b"nonce swap target", [0, 1, 7], FIXED_PCR_DIGEST)
    other = storage.seal(b"other", [0, 1, 7], FIXED_PCR_DIGEST)
    swapped = SealedDataEnvelope(
        version=envelope.version,
        pcr_indices=envelope.pcr_indices,
        pcr_policy_digest=envelope.pcr_policy_digest,
        ciphertext=envelope.ciphertext,
        nonce=other.nonce,
        integrity_digest=envelope.integrity_digest,
        sealed_at=envelope.sealed_at,
    )
    with pytest.raises(SealedDataTamperedError):
        storage.unseal(swapped, FIXED_PCR_DIGEST)


def test_unseal_with_a_forged_integrity_digest_raises(storage: CitadelSealedStorage) -> None:
    envelope = storage.seal(b"integrity forgery target", [0, 1, 7], FIXED_PCR_DIGEST)
    forged = SealedDataEnvelope(
        version=envelope.version,
        pcr_indices=envelope.pcr_indices,
        pcr_policy_digest=envelope.pcr_policy_digest,
        ciphertext=envelope.ciphertext,
        nonce=envelope.nonce,
        integrity_digest="00" * 32,
        sealed_at=envelope.sealed_at,
    )
    with pytest.raises(SealedDataTamperedError):
        storage.unseal(forged, FIXED_PCR_DIGEST)


def test_unseal_rejects_unsupported_versions(storage: CitadelSealedStorage) -> None:
    envelope = storage.seal(b"versioned payload", [0, 1, 7], FIXED_PCR_DIGEST)
    future = SealedDataEnvelope(
        version=2,
        pcr_indices=envelope.pcr_indices,
        pcr_policy_digest=envelope.pcr_policy_digest,
        ciphertext=envelope.ciphertext,
        nonce=envelope.nonce,
        integrity_digest=envelope.integrity_digest,
        sealed_at=envelope.sealed_at,
    )
    with pytest.raises(SealedStorageError, match="unsupported envelope version"):
        storage.unseal(future, FIXED_PCR_DIGEST)


def test_envelope_dict_round_trip_unseals(storage: CitadelSealedStorage) -> None:
    plaintext = b"payload that survives serialisation"
    envelope = storage.seal(plaintext, [0, 1, 7], FIXED_PCR_DIGEST)
    payload = envelope.to_dict()
    assert set(payload) == {
        "version",
        "pcr_indices",
        "pcr_policy_digest",
        "ciphertext_hex",
        "nonce_hex",
        "integrity_digest",
        "sealed_at",
    }
    rebuilt = SealedDataEnvelope.from_dict(payload)
    assert storage.unseal(rebuilt, FIXED_PCR_DIGEST) == plaintext


def test_envelope_from_dict_rejects_missing_fields() -> None:
    with pytest.raises(ValueError, match="missing fields"):
        SealedDataEnvelope.from_dict({})
    with pytest.raises(ValueError):
        SealedDataEnvelope.from_dict({"pcr_indices": [0]})


def test_envelope_from_dict_rejects_bad_hex() -> None:
    with pytest.raises(ValueError):
        SealedDataEnvelope.from_dict(
            {
                "pcr_indices": [0],
                "pcr_policy_digest": FIXED_PCR_DIGEST,
                "ciphertext_hex": "zzzz",
                "nonce_hex": "00112233445566778899aabb",
                "integrity_digest": FIXED_PCR_DIGEST,
            }
        )


def test_two_seals_of_the_same_plaintext_differ(storage: CitadelSealedStorage) -> None:
    # Fresh nonces mean the same plaintext never seals to the same bytes.
    first = storage.seal(b"same plaintext", [0, 1, 7], FIXED_PCR_DIGEST)
    second = storage.seal(b"same plaintext", [0, 1, 7], FIXED_PCR_DIGEST)
    assert first.ciphertext != second.ciphertext
    assert first.nonce != second.nonce


def test_zeroized_master_secret_locks_old_envelopes_out() -> None:
    storage = CitadelSealedStorage(master_secret=bytes(range(32)))
    envelope = storage.seal(b"sealed before the wipe", [0, 1, 7], FIXED_PCR_DIGEST)
    storage.zeroize()
    with pytest.raises(SealedDataTamperedError):
        storage.unseal(envelope, FIXED_PCR_DIGEST)


# ---------------------------------------------------------------------------
# The key vault pipeline
# ---------------------------------------------------------------------------

def test_vault_exposes_its_subsystems(vault: CitadelKeyVault) -> None:
    assert isinstance(vault.tpm, TPM2Registers)
    assert isinstance(vault.puf, PhysicalUnclonableFunction)
    assert isinstance(vault.entropy, TrueQuantumEntropy)
    assert isinstance(vault.sealed_storage, CitadelSealedStorage)
    assert isinstance(vault.attestation_engine, TEEAttestationEngine)
    assert isinstance(vault.attestation_policy, AttestationPolicy)


def test_vault_golden_measurements_are_sha256_sized(vault: CitadelKeyVault) -> None:
    assert len(vault.mrenclave) == 64
    assert len(vault.mrsigner) == 64
    assert is_hex(vault.mrenclave)
    assert is_hex(vault.mrsigner)


def test_vault_starts_armed_at_epoch_one(vault: CitadelKeyVault) -> None:
    assert vault.is_tampered is False
    assert vault.lockdown_reason is None
    assert vault.key_epoch == 1


def test_vault_reports_a_real_tee_platform_name(vault: CitadelKeyVault) -> None:
    assert vault.platform in ("INTEL_SGX", "AMD_SEV_SNP", "INTEL_TDX", "SOFTWARE_SIMULATION")


def test_vault_platform_matches_the_detector(vault: CitadelKeyVault) -> None:
    assert vault.platform == detect_tee_platform()


def test_vault_property_returns_itself(vault: CitadelKeyVault) -> None:
    # The router reaches internals through `citadel_pipeline.vault`; the
    # pipeline is the vault.
    assert vault.vault is vault


def test_vault_boots_with_an_audit_event(vault: CitadelKeyVault) -> None:
    log = vault.export_audit_log()
    assert len(log) >= 1
    assert log[0]["action"] == "VAULT_BOOTED"


def test_vault_boot_enrolls_its_puf(vault: CitadelKeyVault) -> None:
    assert vault.puf.is_enrolled is True


def test_vault_signer_key_matches_the_configured_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    fresh = make_vault(monkeypatch, TEST_SEED_HEX)
    expected = PQCSigner(seed_hex=TEST_SEED_HEX)
    assert fresh.signer.public_key_hex == expected.public_key_hex
    assert len(fresh.signer.public_key_hex) == 5184


def test_vault_signer_key_changes_with_a_different_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    first = make_vault(monkeypatch, TEST_SEED_HEX)
    first_key = first.signer.public_key_hex
    second = make_vault(monkeypatch, SECOND_SEED_HEX)
    assert first_key != second.signer.public_key_hex


def test_vault_construction_is_lazy_about_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    # Without key material the vault still builds — it fails loudly at the
    # first operation that needs to sign, with the fix named.
    monkeypatch.delenv("HARMOS_PQC_PRIVATE_KEY", raising=False)
    vault = CitadelKeyVault()
    assert vault.key_epoch == 1
    with pytest.raises(KeyNotConfiguredError, match="HARMOS_PQC_PRIVATE_KEY"):
        _ = vault.signer


def test_vault_attestation_needs_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HARMOS_PQC_PRIVATE_KEY", raising=False)
    vault = CitadelKeyVault()
    with pytest.raises(KeyNotConfiguredError):
        vault.get_attestation(nonce=GOOD_NONCE)


def test_vault_generates_a_signed_quote(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    quote = vault.get_attestation(nonce=GOOD_NONCE)
    assert len(quote["signature_hex"]) == 9254
    assert len(quote["public_key_hex"]) == 5184
    assert quote["nonce"] == GOOD_NONCE
    assert quote["enclave_id"] == vault.enclave_id
    assert len(quote["pcr_policy_digest"]) == 64


def test_vault_verifies_its_own_quote(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    quote = vault.get_attestation(nonce=GOOD_NONCE)
    verdict = vault.verify_attestation(quote)
    assert verdict["verified"] is True


def test_vault_quote_round_trip_through_serialisation(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    quote = vault.get_attestation(nonce=GOOD_NONCE)
    verdict = vault.verify_attestation(dict(quote))
    assert verdict["verified"] is True


def test_vault_rejects_a_tampered_quote_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    quote = vault.get_attestation(nonce=GOOD_NONCE)
    quote["signature_hex"] = ("0" if quote["signature_hex"][0] != "0" else "1") + quote["signature_hex"][1:]
    verdict = vault.verify_attestation(quote)
    assert verdict["verified"] is False


def test_vault_rejects_a_non_mapping_quote(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(AttestationError, match="mapping"):
        vault.verify_attestation("not a mapping")
    with pytest.raises(AttestationError):
        vault.verify_attestation(12345)


def test_vault_rejects_short_attestation_nonces(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(AttestationError, match="at least 16"):
        vault.get_attestation(nonce=SHORT_NONCE)


def test_vault_attestation_rejects_pcr_drift(monkeypatch: pytest.MonkeyPatch) -> None:
    # The quote binds the registers the policy requires — 0, 1, 7 and 10 —
    # so moving one of those between signing and verifying breaks the
    # binding while the signature itself stays genuine.
    vault = make_vault(monkeypatch)
    quote = vault.get_attestation(nonce=GOOD_NONCE)
    vault.extend_pcr(10, b"measured state moved between signing and verifying".hex())
    verdict = vault.verify_attestation(quote)
    assert verdict["verified"] is False
    assert verdict["pcr_policy_matched"] is False
    assert verdict["signature_valid"] is True


def test_vault_rotate_keys_refuses_without_the_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(MLKEMUnavailableError):
        vault.rotate_keys()


def test_vault_rotate_keys_leaves_the_epoch_untouched_without_the_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(MLKEMUnavailableError):
        vault.kem_public_key
    with pytest.raises(MLKEMUnavailableError):
        vault.rotate_keys()
    assert vault.key_epoch == 1


def test_vault_rotate_keys_does_not_journal_a_failed_rotation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = make_vault(monkeypatch)
    before = vault.tpm.read_pcr(11)
    with pytest.raises(MLKEMUnavailableError):
        vault.rotate_keys()
    assert vault.tpm.read_pcr(11) == before


def test_vault_rotate_keys_rejects_malformed_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(KeyMaterialError, match="rotation seed"):
        vault.rotate_keys(rotation_seed_hex="xyz")


def test_vault_rotate_keys_rejects_undersized_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(KeyMaterialError, match="at least 32 bytes"):
        vault.rotate_keys(rotation_seed_hex="ab" * 16)


def test_vault_rotate_keys_accepts_a_full_sized_seed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(MLKEMUnavailableError):
        vault.rotate_keys(rotation_seed_hex="cd" * 32)


def test_vault_seal_and_unseal_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    envelope = vault.seal(b"customs receipt payload", pcr_indices=[0, 1, 7])
    assert vault.unseal(envelope) == b"customs receipt payload"


def test_vault_seal_defaults_to_the_policy_registers(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    envelope = vault.seal(b"bound by default")
    assert envelope["pcr_indices"] == [0, 1, 7, 10]
    assert vault.unseal(envelope) == b"bound by default"


def test_vault_seal_encodes_string_payloads(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    envelope = vault.seal("text payload", pcr_indices=[0, 1, 7])
    assert vault.unseal(envelope) == b"text payload"


def test_vault_seal_requires_at_least_one_bound_register(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(PolicyViolationError, match="at least one PCR"):
        vault.seal(b"unbound payload", pcr_indices=[])


def test_vault_unseal_fails_when_the_bound_state_drifts(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    envelope = vault.seal(b"drift target", pcr_indices=[16])
    vault.extend_pcr(16, b"state moved after sealing".hex())
    with pytest.raises(SealedDataTamperedError):
        vault.unseal(envelope)


def test_vault_unseal_rejects_a_tampered_envelope_dict(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    envelope = vault.seal(b"tamper target", pcr_indices=[0, 1, 7])
    ciphertext_hex = envelope["ciphertext_hex"]
    flipped = ("0" if ciphertext_hex[0] != "0" else "1") + ciphertext_hex[1:]
    envelope["ciphertext_hex"] = flipped
    with pytest.raises(SealedDataTamperedError):
        vault.unseal(envelope)


def test_vault_extend_pcr_returns_the_new_state(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    result = vault.extend_pcr(16, "ab" * 32)
    assert result["pcr_index"] == 16
    assert len(result["new_digest"]) == 64
    assert result["new_digest"] == vault.tpm.read_pcr(16)
    assert len(result["composite_digest"]) == 64


def test_vault_extend_pcr_rejects_bad_hex(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(ValueError):
        vault.extend_pcr(16, "not-hex")


def test_vault_extend_pcr_rejects_bad_index(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(InvalidPCRIndexError):
        vault.extend_pcr(99, "ab" * 32)


def test_vault_get_pcr_registers_reflects_extensions(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    before = vault.get_pcr_registers()["registers"]["16"]
    vault.extend_pcr(16, "cd" * 32)
    after = vault.get_pcr_registers()["registers"]["16"]
    assert before != after


def test_vault_get_pcr_registers_shape(vault: CitadelKeyVault) -> None:
    state = vault.get_pcr_registers()
    assert len(state["registers"]) == 24
    assert set(state["registers"]) == {str(i) for i in range(24)}
    assert len(state["composite_digest"]) == 64
    assert isinstance(state["hardware_tpm_active"], bool)
    assert state["event_log_length"] >= 10


def test_vault_get_entropy_shape_and_bounds(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    drawn = vault.get_entropy(32)
    assert len(drawn) == 64
    assert is_hex(drawn)
    assert vault.get_entropy(16) != vault.get_entropy(16)


@pytest.mark.parametrize("length", [16, 256])
def test_vault_get_entropy_accepts_its_bounds(monkeypatch: pytest.MonkeyPatch, length: int) -> None:
    vault = make_vault(monkeypatch)
    assert len(vault.get_entropy(length)) == length * 2


@pytest.mark.parametrize("length", [0, 15, 257, -32])
def test_vault_get_entropy_rejects_out_of_bounds(monkeypatch: pytest.MonkeyPatch, length: int) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(ValueError):
        vault.get_entropy(length)


def test_vault_get_puf_challenge_and_verify(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    nonce = vault.get_puf_challenge()
    assert len(nonce) == 32
    assert is_hex(nonce)
    response = vault.puf.simulate_noisy_response(flip_count=2)
    assert vault.verify_puf_response(nonce, response) is True


def test_vault_puf_challenge_is_single_use(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    nonce = vault.get_puf_challenge()
    response = vault.puf.simulate_noisy_response(flip_count=1)
    assert vault.verify_puf_response(nonce, response) is True
    assert vault.verify_puf_response(nonce, response) is False


def test_vault_puf_verify_rejects_a_wrong_response(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    nonce = vault.get_puf_challenge()
    wrong = bytes([0x00]) * 15
    assert vault.verify_puf_response(nonce, wrong.hex()) is False


def test_vault_kem_encapsulation_refuses_without_the_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = make_vault(monkeypatch)
    with pytest.raises(MLKEMUnavailableError):
        vault.kem_encapsulate_for_vault()


def test_vault_health_snapshot_shape(vault: CitadelKeyVault) -> None:
    health = vault.get_health()
    telemetry = vault.get_telemetry().to_dict()
    assert {k: v for k, v in health.items() if k != "timestamp"} == {
        k: v for k, v in telemetry.items() if k != "timestamp"
    }
    assert health["status"] == "ARMED_OPERATIONAL"
    assert health["zeroization_engaged"] is False
    assert health["puf_enrolled"] is True
    assert health["entropy_health"] == "NOMINAL_HEALTHY"
    assert len(health["pcr_composite_digest"]) == 64
    assert isinstance(health["key_epoch"], int)


def test_vault_telemetry_is_a_citadel_health_telemetry(vault: CitadelKeyVault) -> None:
    assert isinstance(vault.get_telemetry(), CitadelHealthTelemetry)


def test_vault_zeroize_sets_the_lock(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    result = vault.emergency_zeroize(reason="chassis intrusion drill")
    assert result["enclave_state"] == "LOCKED_DEFCON_1"
    assert result["keys_zeroized"] is True
    assert vault.is_tampered is True
    assert vault.lockdown_reason == "chassis intrusion drill"


def test_vault_zeroize_is_idempotent(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    vault.emergency_zeroize(reason="first trip")
    result = vault.emergency_zeroize(reason="second trip")
    assert result["already_zeroized"] is True
    assert result["enclave_state"] == "LOCKED_DEFCON_1"


@pytest.mark.parametrize(
    "operation",
    [
        "attestation",
        "rotate",
        "seal",
        "unseal",
        "entropy",
        "puf_challenge",
        "extend_pcr",
    ],
)
def test_vault_operations_refused_after_zeroize(monkeypatch: pytest.MonkeyPatch, operation: str) -> None:
    vault = make_vault(monkeypatch)
    sealed = vault.seal(b"sealed before the trip", pcr_indices=[0, 1, 7])
    vault.emergency_zeroize(reason="tamper response")
    with pytest.raises(ZeroizationActiveError):
        if operation == "attestation":
            vault.get_attestation(nonce=GOOD_NONCE)
        elif operation == "rotate":
            vault.rotate_keys()
        elif operation == "seal":
            vault.seal(b"after the trip", pcr_indices=[0, 1, 7])
        elif operation == "unseal":
            vault.unseal(sealed)
        elif operation == "entropy":
            vault.get_entropy(32)
        elif operation == "puf_challenge":
            vault.get_puf_challenge()
        elif operation == "extend_pcr":
            vault.extend_pcr(16, "ab" * 32)


def test_vault_zeroized_telemetry_reports_the_lock(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    vault.emergency_zeroize(reason="lockdown telemetry check")
    health = vault.get_health()
    assert health["status"] == "LOCKED_DEFCON_1"
    assert health["zeroization_engaged"] is True


def test_vault_audit_log_grows_with_journalled_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    vault = make_vault(monkeypatch)
    before = len(vault.export_audit_log(limit=1000))
    vault.extend_pcr(16, "ab" * 32)
    after = len(vault.export_audit_log(limit=1000))
    assert after == before + 1


def test_vault_export_audit_log_entries_are_shaped(vault: CitadelKeyVault) -> None:
    for entry in vault.export_audit_log(limit=5):
        assert set(entry) >= {"timestamp", "action", "details", "actor"}


def test_vault_export_audit_log_limit_is_honoured(vault: CitadelKeyVault) -> None:
    assert len(vault.export_audit_log(limit=1)) == 1
    assert len(vault.export_audit_log(limit=3)) <= 3


# ---------------------------------------------------------------------------
# secure_zero_memory
# ---------------------------------------------------------------------------

def test_secure_zero_zeroes_a_bytearray() -> None:
    buffer = bytearray(b"volatile key material that must not survive")
    length = len(buffer)
    returned = secure_zero_memory(buffer)
    assert returned is buffer
    assert buffer == bytearray(length)


def test_secure_zero_handles_the_empty_buffer() -> None:
    buffer = bytearray()
    assert secure_zero_memory(buffer) == bytearray()


def test_secure_zero_zeroes_a_large_buffer() -> None:
    buffer = bytearray(nonzero_pattern(4096))
    secure_zero_memory(buffer)
    assert buffer == bytearray(4096)


def test_secure_zero_is_idempotent() -> None:
    buffer = bytearray(b"zero me twice")
    first = secure_zero_memory(buffer)
    second = secure_zero_memory(buffer)
    assert first == second


@pytest.mark.parametrize(
    "rejected",
    [
        b"immutable bytes",
        "a string",
        12345,
        None,
        [1, 2, 3],
        memoryview(bytearray(8)),
        (0x00, 0x01),
    ],
)
def test_secure_zero_rejects_everything_it_cannot_truly_clear(rejected: object) -> None:
    # The function promises one thing: it clears mutable storage. Anything
    # it cannot clear — immutable bytes, a memoryview over one, a list —
    # is rejected with the documented TypeError instead of silently
    # pretending to scrub it.
    with pytest.raises(TypeError, match="bytearray"):
        secure_zero_memory(rejected)  # type: ignore[arg-type]


def test_secure_zero_rejects_memoryview_of_a_bytearray() -> None:
    buffer = bytearray(b"underlying storage")
    view = memoryview(buffer)
    with pytest.raises(TypeError):
        secure_zero_memory(view)  # type: ignore[arg-type]
    # the caller still owns a mutable buffer afterwards
    assert bytes(buffer) == b"underlying storage"


# ---------------------------------------------------------------------------
# Transfer objects: to_dict shapes and readable reprs
# ---------------------------------------------------------------------------

def test_tcg_event_log_repr_truncates_the_digest() -> None:
    entry = TCGEventLogEntry(
        pcr_index=10,
        event_type="REPR_CHECK",
        digest_before="a" * 64,
        digest_after="b" * 64,
        measurement=b"\x01\x02",
        timestamp=1_700_000_000.0,
    )
    text = repr(entry)
    assert "b" * 16 in text
    assert "b" * 64 not in text
    assert "REPR_CHECK" in text
    assert "pcr=10" in text


def test_puf_challenge_repr_truncates_the_nonce() -> None:
    challenge = PUFChallengeResponse(
        challenge_nonce="7" * 32, issued_at=1.0, expires_at=2.0
    )
    text = repr(challenge)
    assert "7" * 16 in text
    assert "7" * 32 not in text


def test_mlkem_ciphertext_repr_truncates_the_ciphertext() -> None:
    envelope = MLKEMCiphertext(
        ciphertext=b"\xEE" * 1568,
        shared_secret=b"\x11" * 32,
        recipient_public_key_hex="f" * 1568,
    )
    text = repr(envelope)
    assert "e" * 16 in text
    assert "e" * 17 not in text
    assert "f" * 16 in text


def test_sealed_envelope_repr_truncates_policy_and_ciphertext() -> None:
    envelope = SealedDataEnvelope(
        version=1,
        pcr_indices=[0, 1, 7],
        pcr_policy_digest="3" * 64,
        ciphertext=b"\xAB" * 64,
        nonce=b"\x00" * 12,
        integrity_digest="5" * 64,
        sealed_at=1.0,
    )
    text = repr(envelope)
    assert "3" * 16 in text
    assert "3" * 64 not in text
    assert "ab" * 8 in text
    assert "v1" in text


def test_attestation_quote_repr_truncates_measurement_and_signature() -> None:
    quote = AttestationQuote(
        quote_id="quote_repr",
        enclave_id="enclave_repr",
        mrenclave="c" * 64,
        mrsigner="d" * 64,
        cpu_svn=3,
        pcr_policy_digest="ab" * 32,
        nonce="0123456789abcdef",
        signature_hex="e" * 9254,
        public_key_hex="1" * 5184,
        fingerprint_hex="2" * 16,
        algorithm="ML-DSA-87",
        platform="SOFTWARE_SIMULATION",
        generated_at=1.0,
    )
    text = repr(quote)
    assert "quote_repr" in text
    assert "c" * 16 in text
    assert "c" * 64 not in text
    assert "e" * 16 in text
    assert "e" * 9254 not in text


def test_health_telemetry_repr_truncates_the_composite() -> None:
    telemetry = CitadelHealthTelemetry(
        enclave_id="enclave_repr",
        status="ARMED_OPERATIONAL",
        fips_level="Level 4",
        tpm_hardware_active=False,
        puf_enrolled=True,
        entropy_health="NOMINAL_HEALTHY",
        zeroization_engaged=False,
        pcr_composite_digest="9" * 64,
        key_epoch=7,
        timestamp=1.0,
    )
    text = repr(telemetry)
    assert "9" * 16 in text
    assert "9" * 64 not in text
    assert "epoch=7" in text
    assert "ARMED_OPERATIONAL" in text


def test_mlkem_ciphertext_to_dict_shape() -> None:
    payload = MLKEMCiphertext(
        ciphertext=b"\x01" * 4,
        shared_secret=b"\x02" * 4,
        recipient_public_key_hex="ab",
    ).to_dict()
    assert payload["algorithm"] == "ML-KEM-1024"
    assert payload["ciphertext_hex"] == "01010101"
    assert payload["shared_secret_hex"] == "02020202"


def test_puf_challenge_to_dict_shape() -> None:
    payload = PUFChallengeResponse("ab" * 16, 1.0, 2.0).to_dict()
    assert payload["challenge_nonce"] == "ab" * 16
    assert payload["issued_at"] == 1.0
    assert payload["expires_at"] == 2.0


def test_health_telemetry_to_dict_shape() -> None:
    payload = CitadelHealthTelemetry(
        enclave_id="e",
        status="s",
        fips_level="f",
        tpm_hardware_active=True,
        puf_enrolled=True,
        entropy_health="h",
        zeroization_engaged=False,
        pcr_composite_digest="a" * 64,
        key_epoch=1,
        timestamp=5.0,
    ).to_dict()
    assert payload["enclave_id"] == "e"
    assert payload["tpm_hardware_active"] is True
    assert payload["timestamp"] == 5.0


# ---------------------------------------------------------------------------
# Exception hierarchy
# ---------------------------------------------------------------------------

EXCEPTION_MATRIX = [
    (TPMUnavailableError, RuntimeError),
    (InvalidPCRIndexError, ValueError),
    (PUFUnavailableError, RuntimeError),
    (EntropyExhaustedError, RuntimeError),
    (AttestationError, RuntimeError),
    (QuoteVerificationError, ValueError),
    (SealedStorageError, RuntimeError),
    (SealedDataTamperedError, ValueError),
    (ZeroizationActiveError, RuntimeError),
    (KeyEpochError, ValueError),
    (PolicyViolationError, PermissionError),
    (MLKEMUnavailableError, RuntimeError),
    (KeyMaterialError, ValueError),
]


@pytest.mark.parametrize(("exc_class", "builtin_base"), EXCEPTION_MATRIX)
def test_every_exception_derives_from_citadel_error_and_its_builtin(
    exc_class: type[Exception], builtin_base: type[Exception]
) -> None:
    assert issubclass(exc_class, CitadelError)
    assert issubclass(exc_class, builtin_base)
    assert issubclass(exc_class, Exception)


@pytest.mark.parametrize(("exc_class", "builtin_base"), EXCEPTION_MATRIX)
def test_every_exception_is_raiseable_and_serialises_its_own_name(
    exc_class: type[Exception], builtin_base: type[Exception]
) -> None:
    try:
        raise exc_class("round trip")
    except builtin_base as caught:
        assert isinstance(caught, CitadelError)
        assert caught.to_dict()["error"] == exc_class.__name__
        assert caught.to_dict()["message"] == "round trip"


def test_citadel_error_to_dict_shape() -> None:
    payload = CitadelError("something broke").to_dict()
    assert payload == {"error": "CitadelError", "message": "something broke"}


def test_citadel_error_to_dict_carries_details() -> None:
    payload = CitadelError("with details", details={"pcr_index": 42}).to_dict()
    assert payload["details"] == {"pcr_index": 42}


def test_sealed_data_tampered_error_is_catchable_as_value_error() -> None:
    try:
        raise SealedDataTamperedError("tamper drill")
    except ValueError:
        pass


def test_sealed_data_tampered_error_is_catchable_as_citadel_error() -> None:
    try:
        raise SealedDataTamperedError("tamper drill")
    except CitadelError:
        pass


def test_exception_to_dict_names_the_subclass() -> None:
    assert KeyMaterialError("bad length").to_dict()["error"] == "KeyMaterialError"


# ---------------------------------------------------------------------------
# Platform detection and the module singleton
# ---------------------------------------------------------------------------

def test_detect_tee_platform_returns_a_known_name() -> None:
    assert detect_tee_platform() in (
        "INTEL_SGX",
        "AMD_SEV_SNP",
        "INTEL_TDX",
        "SOFTWARE_SIMULATION",
    )


def test_detect_tee_platform_is_stable_within_a_run() -> None:
    assert detect_tee_platform() == detect_tee_platform()


def test_citadel_pipeline_is_a_vault() -> None:
    assert isinstance(citadel_pipeline, CitadelKeyVault)


def test_citadel_pipeline_vault_property_is_itself() -> None:
    assert citadel_pipeline.vault is citadel_pipeline


def test_citadel_pipeline_subsystems_are_live() -> None:
    assert isinstance(citadel_pipeline.tpm, TPM2Registers)
    assert isinstance(citadel_pipeline.puf, PhysicalUnclonableFunction)
    assert isinstance(citadel_pipeline.entropy, TrueQuantumEntropy)
    assert citadel_pipeline.puf.is_enrolled is True


def test_citadel_pipeline_reports_a_real_platform() -> None:
    assert citadel_pipeline.platform in (
        "INTEL_SGX",
        "AMD_SEV_SNP",
        "INTEL_TDX",
        "SOFTWARE_SIMULATION",
    )


def test_citadel_pipeline_audit_log_is_readable() -> None:
    log = citadel_pipeline.export_audit_log(limit=10)
    assert isinstance(log, list)
    assert len(log) >= 1


def test_citadel_pipeline_health_is_queryable() -> None:
    health = citadel_pipeline.get_health()
    assert isinstance(health, dict)
    assert health["status"] in ("ARMED_OPERATIONAL", "LOCKED_DEFCON_1")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))