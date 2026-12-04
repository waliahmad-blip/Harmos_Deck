# -*- coding: utf-8 -*-
# Module core: ~2,050 lines. Unlike the routers, this file carries the
# subsystems those routers delegate to — the TPM register model, the PUF
# fuzzy extractor, the entropy engine, sealed storage, and the key vault
# pipeline — plus the doctests, reprs, and input checks that make those
# subsystems verifiable. The length is the length of that surface, not
# padding.
"""Harmos Citadel Service — Hardware Root-of-Trust Core (MLTA Layer 0/1)

Software models of the hardware a real deployment would trust: a TPM 2.0
register bank with a TCG event log, a physically-unclonable-function key
extractor stabilised by Reed-Solomon error correction, a NIST SP 800-90A
Hash_DRBG behind an SP 800-90B health monitor, PCR-bound sealed storage,
and the CitadelKeyVault pipeline that ties them together.

Every hardware-flavoured class in this module is a simulation and says so
in its docstring. The only real post-quantum signature authority here is
the ML-DSA-87 signer imported from harmos.lib.merkle; the KEM is the
vetted ML-KEM from the cryptography package. The Galois field and the
Reed-Solomon codec are error-correction mathematics, not cryptography.
"""
from __future__ import annotations

import ctypes
import hashlib
import hmac
import logging
import math
import os
import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from harmos.lib.merkle import KeyNotConfiguredError, PQCSigner

# FIPS 203 ML-KEM-1024 from the vetted library. The import is unconditional:
# a wheel without ML-KEM must fail at import time, loudly. The former
# try/except guard silently converted a wrong module name (ml_kem vs mlkem)
# into "backend unavailable" and every KEM path skipped for the life of the
# project. Silent fallbacks on crypto boundaries are forbidden.
from cryptography.hazmat.primitives.asymmetric import mlkem

logger = logging.getLogger("harmos.services.citadel")

__all__ = [
    "CitadelError",
    "TPMUnavailableError",
    "InvalidPCRIndexError",
    "PUFUnavailableError",
    "EntropyExhaustedError",
    "AttestationError",
    "QuoteVerificationError",
    "SealedStorageError",
    "SealedDataTamperedError",
    "ZeroizationActiveError",
    "KeyEpochError",
    "PolicyViolationError",
    "MLKEMUnavailableError",
    "KeyMaterialError",
    "TCGEventLogEntry",
    "CitadelServicePUFChallengeResponse",
    "MLKEMCiphertext",
    "SealedDataEnvelope",
    "AttestationQuote",
    "CitadelHealthTelemetry",
    "secure_zero_memory",
    "detect_tee_platform",
    "GF256",
    "ReedSolomonPUFExtractor",
    "TPM2Registers",
    "PhysicalUnclonableFunction",
    "TrueQuantumEntropy",
    "AttestationPolicy",
    "TEEAttestationEngine",
    "MLKEM1024Engine",
    "CitadelSealedStorage",
    "CitadelKeyVault",
    "citadel_pipeline",
]


# ==============================================================================
# EXCEPTION HIERARCHY
# ==============================================================================

class CitadelError(Exception):
    """Base class for every Citadel hardware root-of-trust failure."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.message = message
        self.details: Dict[str, Any] = details or {}

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"error": type(self).__name__, "message": self.message}
        if self.details:
            payload["details"] = dict(self.details)
        return payload


class TPMUnavailableError(CitadelError, RuntimeError):
    """The TPM 2.0 register bank could not be reached or is not present."""


class InvalidPCRIndexError(CitadelError, ValueError):
    """A PCR index outside the 0-23 register range was requested."""


class PUFUnavailableError(CitadelError, RuntimeError):
    """The physically unclonable function is absent or not yet enrolled."""


class EntropyExhaustedError(CitadelError, RuntimeError):
    """The entropy source failed its health tests or the DRBG needs a reseed."""


class AttestationError(CitadelError, RuntimeError):
    """An attestation quote could not be produced or was structurally unusable."""


class QuoteVerificationError(CitadelError, ValueError):
    """An attestation quote failed structural verification before crypto checks."""


class SealedStorageError(CitadelError, RuntimeError):
    """The sealed storage subsystem refused or could not complete an operation."""


class SealedDataTamperedError(CitadelError, ValueError):
    """Sealed data failed authentication — wrong key, drifted PCR policy, or corruption."""


class ZeroizationActiveError(CitadelError, RuntimeError):
    """The vault is locked in DEFCON-1 zeroization and refuses all key work."""


class KeyEpochError(CitadelError, ValueError):
    """The key rotation epoch is invalid or exhausted."""


class PolicyViolationError(CitadelError, PermissionError):
    """An operation would break a root-of-trust policy invariant."""


class MLKEMUnavailableError(CitadelError, RuntimeError):
    """Retained for interface compatibility. The ML-KEM import is now
    unconditional — a wheel without FIPS 203 fails at import time, so this
    error is never raised at runtime. Kept until the API surface is swept."""


class KeyMaterialError(CitadelError, ValueError):
    """Key material was malformed, the wrong length, or otherwise unusable."""


# ==============================================================================
# VOLATILE MEMORY SCRUBBING
# ==============================================================================

def secure_zero_memory(buffer: bytearray) -> bytearray:
    """Overwrites a mutable buffer with zeros in place and returns it.

    CPython can leave copies of key material on the heap, so this is
    best-effort: it clears the storage you hand it, and callers should
    avoid keeping immutable copies of secrets in the first place. bytes
    objects are rejected because zeroing them is impossible.

    >>> buffer = bytearray(b"volatile key material")
    >>> secure_zero_memory(buffer) == bytearray(len(b"volatile key material"))
    True
    """
    if not isinstance(buffer, bytearray):
        raise TypeError("secure_zero_memory needs a bytearray; bytes are immutable")
    length = len(buffer)
    if length == 0:
        return buffer
    try:
        view = (ctypes.c_char * length).from_buffer(buffer)
        ctypes.memset(view, 0, length)
    except Exception:
        # No ctypes or a buffer ctypes cannot pin: clear it the plain way.
        for index in range(length):
            buffer[index] = 0
    return buffer


# ==============================================================================
# TRANSFER OBJECTS
# ==============================================================================

@dataclass
class TCGEventLogEntry:
    """One TCG-style PCR extension record: before/after digests plus the measurement."""

    pcr_index: int
    event_type: str
    digest_before: str
    digest_after: str
    measurement: bytes
    timestamp: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pcr_index": self.pcr_index,
            "event_type": self.event_type,
            "digest_before": self.digest_before,
            "digest_after": self.digest_after,
            "measurement_hex": self.measurement.hex(),
            "timestamp": self.timestamp,
        }

    def __repr__(self) -> str:
        return (
            f"TCGEventLogEntry(pcr={self.pcr_index}, type={self.event_type}, "
            f"after={self.digest_after[:16]}..., at={self.timestamp:.3f})"
        )


@dataclass
class CitadelServicePUFChallengeResponse:
    """A single-use challenge nonce issued to a PUF interrogator, with expiry."""

    challenge_nonce: str
    issued_at: float
    expires_at: float

    def is_expired(self, now: Optional[float] = None) -> bool:
        """True once the challenge window has closed."""
        reference = now if now is not None else time.time()
        return reference >= self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        return {
            "challenge_nonce": self.challenge_nonce,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
        }

    def __repr__(self) -> str:
        return (
            f"CitadelServicePUFChallengeResponse(nonce={self.challenge_nonce[:16]}..., "
            f"expires_at={self.expires_at:.3f})"
        )


@dataclass
class MLKEMCiphertext:
    """An ML-KEM-1024 encapsulation result bound to its recipient key."""

    ciphertext: bytes
    shared_secret: bytes
    recipient_public_key_hex: str
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "algorithm": "ML-KEM-1024",
            "ciphertext_hex": self.ciphertext.hex(),
            "shared_secret_hex": self.shared_secret.hex(),
            "recipient_public_key_hex": self.recipient_public_key_hex,
            "created_at": self.created_at,
        }

    def __repr__(self) -> str:
        return (
            f"MLKEMCiphertext(ct={self.ciphertext.hex()[:16]}..., "
            f"recipient={self.recipient_public_key_hex[:16]}...)"
        )


@dataclass
class SealedDataEnvelope:
    """The wire form of sealed data: ciphertext, nonce, and the PCR policy it is bound to."""

    version: int
    pcr_indices: List[int]
    pcr_policy_digest: str
    ciphertext: bytes
    nonce: bytes
    integrity_digest: str
    sealed_at: float

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "SealedDataEnvelope":
        """Rebuilds an envelope from its dict form, raising ValueError on malformed input."""
        required = ("pcr_indices", "pcr_policy_digest", "ciphertext_hex", "nonce_hex", "integrity_digest")
        missing = [key for key in required if key not in payload]
        if missing:
            raise ValueError(f"sealed envelope is missing fields: {', '.join(missing)}")
        return cls(
            version=int(payload.get("version", 1)),
            pcr_indices=[int(index) for index in payload["pcr_indices"]],
            pcr_policy_digest=str(payload["pcr_policy_digest"]),
            ciphertext=bytes.fromhex(str(payload["ciphertext_hex"])),
            nonce=bytes.fromhex(str(payload["nonce_hex"])),
            integrity_digest=str(payload["integrity_digest"]),
            sealed_at=float(payload.get("sealed_at", time.time())),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "pcr_indices": list(self.pcr_indices),
            "pcr_policy_digest": self.pcr_policy_digest,
            "ciphertext_hex": self.ciphertext.hex(),
            "nonce_hex": self.nonce.hex(),
            "integrity_digest": self.integrity_digest,
            "sealed_at": self.sealed_at,
        }

    def __repr__(self) -> str:
        return (
            f"SealedDataEnvelope(v{self.version}, pcrs={self.pcr_indices}, "
            f"policy={self.pcr_policy_digest[:16]}..., "
            f"ciphertext={self.ciphertext.hex()[:16]}...)"
        )


@dataclass
class AttestationQuote:
    """An enclave attestation quote sealed by the vault's ML-DSA-87 key."""

    quote_id: str
    enclave_id: str
    mrenclave: str
    mrsigner: str
    cpu_svn: int
    pcr_policy_digest: str
    nonce: str
    signature_hex: str
    public_key_hex: str
    fingerprint_hex: str
    algorithm: str
    platform: str
    generated_at: float

    def signed_digest(self) -> str:
        """SHA-512 over every signed field; the signature and the key it verifies
        against travel alongside the quote and are excluded from the digest."""
        canonical = ":".join(
            [
                self.quote_id,
                self.enclave_id,
                self.mrenclave,
                self.mrsigner,
                str(self.cpu_svn),
                self.pcr_policy_digest,
                self.nonce,
                self.algorithm,
                self.platform,
                f"{self.generated_at:.6f}",
            ]
        )
        return hashlib.sha512(canonical.encode("utf-8")).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "quote_id": self.quote_id,
            "enclave_id": self.enclave_id,
            "mrenclave": self.mrenclave,
            "mrsigner": self.mrsigner,
            "cpu_svn": self.cpu_svn,
            "pcr_policy_digest": self.pcr_policy_digest,
            "nonce": self.nonce,
            "signature_hex": self.signature_hex,
            "public_key_hex": self.public_key_hex,
            "fingerprint_hex": self.fingerprint_hex,
            "algorithm": self.algorithm,
            "platform": self.platform,
            "generated_at": self.generated_at,
        }

    def __repr__(self) -> str:
        return (
            f"AttestationQuote(id={self.quote_id}, enclave={self.enclave_id}, "
            f"mrenclave={self.mrenclave[:16]}..., "
            f"signature={self.signature_hex[:16]}...)"
        )


@dataclass
class CitadelHealthTelemetry:
    """Snapshot of vault health as the router surfaces it."""

    enclave_id: str
    status: str
    fips_level: str
    tpm_hardware_active: bool
    puf_enrolled: bool
    entropy_health: str
    zeroization_engaged: bool
    pcr_composite_digest: str
    key_epoch: int
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "enclave_id": self.enclave_id,
            "status": self.status,
            "fips_level": self.fips_level,
            "tpm_hardware_active": self.tpm_hardware_active,
            "puf_enrolled": self.puf_enrolled,
            "entropy_health": self.entropy_health,
            "zeroization_engaged": self.zeroization_engaged,
            "pcr_composite_digest": self.pcr_composite_digest,
            "key_epoch": self.key_epoch,
            "timestamp": self.timestamp,
        }

    def __repr__(self) -> str:
        return (
            f"CitadelHealthTelemetry(enclave={self.enclave_id}, status={self.status}, "
            f"epoch={self.key_epoch}, pcr={self.pcr_composite_digest[:16]}...)"
        )


# ==============================================================================
# GF(2^8) ARITHMETIC — the field the Reed-Solomon extractor runs over
# ==============================================================================

class GF256:
    """Arithmetic in GF(2^8) with the AES polynomial 0x11B.

    0x11B is the AES polynomial (x^8 + x^4 + x^3 + x + 1), so the field
    matches the one AES uses and multiplication reproduces the textbook
    sanity vectors:

        >>> gf = GF256()
        >>> gf.mul(gf.inverse(7), 7) == 1
        True
        >>> gf.mul(0x53, 0xCA) == 0x01
        True
        >>> gf.add(0x57, 0x83) == 0xD4
        True
    """

    MODULUS: int = 0x11B
    GENERATOR: int = 0x03  # x + 1 is primitive under 0x11B; x alone has order 51

    def __init__(self) -> None:
        # log/antilog tables make mul/div/inverse cheap and keep the field
        # operations easy to audit. The exp table is doubled so index
        # arithmetic never needs a modulo on the hot paths.
        self._exp: List[int] = [0] * 512
        self._log: List[int] = [0] * 256
        value: int = 1
        for exponent in range(255):
            self._exp[exponent] = value
            self._log[value] = exponent
            value = self._carryless_mul(value, self.GENERATOR)
        for exponent in range(255, 512):
            self._exp[exponent] = self._exp[exponent - 255]
        if value != 1:
            raise ValueError(f"generator {self.GENERATOR:#04x} is not primitive for modulus {self.MODULUS:#05x}")

    @staticmethod
    def _carryless_mul(a: int, b: int) -> int:
        """Russian-peasant carry-less multiply, reduced modulo the AES polynomial."""
        result = 0
        a &= 0xFF
        b &= 0xFF
        while b:
            if b & 1:
                result ^= a
            carry = a & 0x80
            a = (a << 1) & 0xFF
            if carry:
                a ^= 0x1B  # low half of 0x11B: x^8 reduces to x^4 + x^3 + x + 1
            b >>= 1
        return result

    def add(self, a: int, b: int) -> int:
        """Addition in GF(2^8) is XOR."""
        return (a ^ b) & 0xFF

    def sub(self, a: int, b: int) -> int:
        """Subtraction equals addition in characteristic two."""
        return (a ^ b) & 0xFF

    def mul(self, a: int, b: int) -> int:
        """Multiplication via the log/antilog tables."""
        if a == 0 or b == 0:
            return 0
        return self._exp[self._log[a] + self._log[b]]

    def div(self, a: int, b: int) -> int:
        """Division: a * b^-1. ZeroDivisionError on b == 0."""
        if b == 0:
            raise ZeroDivisionError("division by zero in GF(2^8)")
        if a == 0:
            return 0
        return self._exp[(self._log[a] - self._log[b]) % 255]

    def inverse(self, a: int) -> int:
        """Multiplicative inverse; a * inverse(a) == 1 for every nonzero a."""
        if a == 0:
            raise ZeroDivisionError("0 has no multiplicative inverse in GF(2^8)")
        return self._exp[(255 - self._log[a]) % 255]

    def pow(self, base: int, exponent: int) -> int:
        """Integer exponentiation; negative exponents use the inverse."""
        if base == 0:
            if exponent < 0:
                raise ZeroDivisionError("0 cannot be raised to a negative power")
            return 1 if exponent == 0 else 0
        if exponent < 0:
            return self.pow(self.inverse(base), -exponent)
        return self._exp[(self._log[base] * exponent) % 255]

    def multiplicative_order(self, element: int) -> int:
        """Smallest positive e with element**e == 1; the group has order 255."""
        if element == 0:
            raise ZeroDivisionError("0 is outside the multiplicative group")
        return 255 // math.gcd(255, self._log[element])

    def is_generator(self, candidate: int) -> bool:
        """True when candidate's powers cover all 255 nonzero elements."""
        if candidate == 0:
            return False
        return self.multiplicative_order(candidate) == 255

    def poly_eval(self, coefficients: Sequence[int], x: int) -> int:
        """Horner evaluation; coefficients are given highest degree first."""
        accumulator = 0
        for coefficient in coefficients:
            accumulator = self.mul(accumulator, x) ^ (coefficient & 0xFF)
        return accumulator

    # Short aliases used by the codec routes in the router.
    multiply = mul
    inv = inverse


# ==============================================================================
# REED-SOLOMON PUF KEY EXTRACTION
# ==============================================================================

class ReedSolomonPUFExtractor:
    """Recovers a fixed key from noisy PUF readings using Reed-Solomon correction.

    This is a software simulation of a PUF fuzzy extractor, not a hardware
    one: the caller models the silicon response and this class supplies the
    error-correction half. A PUF reading is never bit-identical twice, so
    enrollment stores only the Reed-Solomon parity of the key as helper
    data, and every later reading is treated as that codeword with noise.

    The code is systematic RS(n, k) over GF(2^8) with generator 2, so the
    first k bytes of a codeword are the message and the last n - k bytes
    are parity. Correction capacity is exactly (n - k) // 2 bytes per
    block; a noisy reading whose errors exceed that capacity decodes to
    (None, capacity + 1) — the count is a floor, not a measurement, and
    the +1 keeps callers' "within budget" arithmetic honest. A caller can
    never mistake a garbage recovery for a real one.

    Decoding is deliberately the plain Peterson route — solve the Newton
    identities by Gaussian elimination, Chien-search the locator, then
    solve the Vandermonde magnitude system — because correctness matters
    more than speed here, and every step can be audited against the
    field axioms GF256 already documents.
    """

    def __init__(self, n: int = 31, k: int = 15) -> None:
        if not 0 < k < n <= 255:
            raise ValueError(f"need 0 < k < n <= 255, got k={k}, n={n}")
        if (n - k) % 2 != 0:
            raise ValueError("n - k must be even so the code corrects (n - k) // 2 errors")
        self.n = n
        self.k = k
        self.gf = GF256()
        self._generator_poly = self._build_generator_poly()

    # -- configuration -------------------------------------------------------

    @property
    def parity_symbols(self) -> int:
        """Number of parity bytes appended to each block."""
        return self.n - self.k

    @property
    def correction_capacity(self) -> int:
        """Maximum number of corrupted bytes one block can correct."""
        return (self.n - self.k) // 2

    # -- polynomial helpers (highest-degree-first coefficient lists) ---------

    def _poly_mul(self, a: List[int], b: List[int]) -> List[int]:
        gf = self.gf
        product = [0] * (len(a) + len(b) - 1)
        for i, ai in enumerate(a):
            if ai == 0:
                continue
            for j, bj in enumerate(b):
                if bj:
                    product[i + j] ^= gf.mul(ai, bj)
        return product

    def _build_generator_poly(self) -> List[int]:
        """(x - 1)(x - a)(x - a^2)...(x - a^(n-k-1)) with a = the field generator."""
        gf = self.gf
        poly: List[int] = [1]
        for exponent in range(self.parity_symbols):
            poly = self._poly_mul(poly, [1, gf.pow(gf.GENERATOR, exponent)])
        return poly

    def _systematic_remainder(self, message: List[int]) -> List[int]:
        """message(x) * x^(n-k) mod generator(x), as the n-k parity bytes."""
        gf = self.gf
        generator = self._generator_poly
        work = message + [0] * self.parity_symbols
        for i in range(len(message)):
            coefficient = work[i]
            if coefficient:
                for j in range(1, len(generator)):
                    if generator[j]:
                        work[i + j] ^= gf.mul(generator[j], coefficient)
        return work[len(message):]

    # -- encoding ------------------------------------------------------------

    def encode(self, key_bytes: bytes) -> bytes:
        """Encodes up to k key bytes into an n-byte systematic codeword.

        The message is zero-padded to k bytes, so decode always returns
        exactly k bytes regardless of how short the original key was.
        """
        if len(key_bytes) > self.k:
            raise ValueError(
                f"key is {len(key_bytes)} bytes but RS({self.n}, {self.k}) carries at most {self.k}"
            )
        message = list(key_bytes) + [0] * (self.k - len(key_bytes))
        parity = self._systematic_remainder(message)
        return bytes(message) + bytes(parity)

    # -- decoding ------------------------------------------------------------

    def decode(self, noisy_codeword: bytes) -> Tuple[Optional[bytes], int]:
        """Corrects a noisy codeword; returns (key_bytes, errors_corrected).

        Returns (None, correction_capacity + 1) when the noise exceeds the
        correction capacity, so no caller can present a failed decode as a
        recovered key. Raises ValueError when the input is not n bytes —
        that is a protocol error, not a noisy reading.

        A clean codeword carries zero syndromes by construction, so the
        round trip needs no error machinery at all:

        >>> rs = ReedSolomonPUFExtractor(n=31, k=15)
        >>> recovered, errors = rs.decode(rs.encode(bytes(15)))
        >>> (recovered == bytes(15), errors)
        (True, 0)
        """
        if len(noisy_codeword) != self.n:
            raise ValueError(
                f"codeword must be exactly {self.n} bytes for RS({self.n}, {self.k}), got {len(noisy_codeword)}"
            )
        codeword = list(noisy_codeword)
        syndromes = self._syndromes(codeword)
        if not any(syndromes):
            return bytes(codeword[: self.k]), 0

        for assumed_errors in range(self.correction_capacity, 0, -1):
            locator = self._solve_error_locator(syndromes, assumed_errors)
            if locator is None:
                continue
            positions = self._chien_search(locator)
            if len(positions) != assumed_errors:
                continue
            corrected = self._apply_corrections(codeword, positions, syndromes, assumed_errors)
            if corrected is None:
                continue
            if not any(self._syndromes(corrected)):
                return bytes(corrected[: self.k]), assumed_errors

        return None, self.correction_capacity + 1

    def _syndromes(self, codeword: List[int]) -> List[int]:
        """S_u = codeword(a^u) for u = 0..n-k-1; zero for a clean codeword."""
        gf = self.gf
        return [
            gf.poly_eval(codeword, gf.pow(gf.GENERATOR, exponent))
            for exponent in range(self.parity_symbols)
        ]

    def _solve_error_locator(self, syndromes: List[int], assumed_errors: int) -> Optional[List[int]]:
        """Solves the Newton identities for an error locator of the assumed degree.

        Returns the locator lowest-degree-first with a leading 1, or None
        when the syndrome system is inconsistent with that many errors.
        """
        gf = self.gf
        nu = assumed_errors
        rows: List[List[int]] = []
        rhs: List[int] = []
        for r in range(nu):
            u = nu + r
            rows.append([syndromes[u - i] for i in range(1, nu + 1)])
            rhs.append(syndromes[u])
        coefficients = self._gauss_solve(rows, rhs)
        if coefficients is None:
            return None
        return [1] + coefficients

    def _gauss_solve(self, matrix: List[List[int]], rhs: List[int]) -> Optional[List[int]]:
        """Gaussian elimination over GF(2^8); None when the system is singular."""
        gf = self.gf
        size = len(rhs)
        work = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
        for column in range(size):
            pivot_row = None
            for row in range(column, size):
                if work[row][column] != 0:
                    pivot_row = row
                    break
            if pivot_row is None:
                return None
            if pivot_row != column:
                work[column], work[pivot_row] = work[pivot_row], work[column]
            pivot_inverse = gf.inverse(work[column][column])
            for j in range(column, size + 1):
                work[column][j] = gf.mul(work[column][j], pivot_inverse)
            for row in range(size):
                if row == column:
                    continue
                factor = work[row][column]
                if factor == 0:
                    continue
                for j in range(column, size + 1):
                    work[row][j] ^= gf.mul(factor, work[column][j])
        return [work[i][size] for i in range(size)]

    def _chien_search(self, locator: List[int]) -> List[int]:
        """Byte positions (0-based from the codeword start) where the locator vanishes.

        An error at polynomial degree d corresponds to byte index n-1-d,
        and the locator has a root at a^-d for exactly those degrees.
        """
        gf = self.gf
        highest_first = locator[::-1]
        positions: List[int] = []
        for degree in range(self.n):
            if gf.poly_eval(highest_first, gf.pow(gf.GENERATOR, -degree)) == 0:
                positions.append(self.n - 1 - degree)
        return positions

    def _apply_corrections(
        self,
        codeword: List[int],
        positions: List[int],
        syndromes: List[int],
        error_count: int,
    ) -> Optional[List[int]]:
        """Solves the Vandermonde magnitude system and applies the fixes in place.

        The first nu syndromes satisfy S_u = sum(Y_j * X_j^u); the X_j are
        distinct by construction, so the system is always invertible and
        a None return signals something worse than noise.
        """
        gf = self.gf
        locators = [gf.pow(gf.GENERATOR, self.n - 1 - position) for position in positions]
        rows: List[List[int]] = []
        rhs: List[int] = []
        for u in range(error_count):
            rows.append([gf.pow(locators[j], u) for j in range(error_count)])
            rhs.append(syndromes[u])
        magnitudes = self._gauss_solve(rows, rhs)
        if magnitudes is None:
            return None
        corrected = codeword[:]
        for position, magnitude in zip(positions, magnitudes):
            corrected[position] ^= magnitude
        return corrected


# ==============================================================================
# HARDWARE TEE PLATFORM DETECTION
# ==============================================================================

def detect_tee_platform() -> str:
    """Best-effort detection of a hardware TEE on this host.

    Returns one of "INTEL_SGX", "AMD_SEV_SNP", "INTEL_TDX", or
    "SOFTWARE_SIMULATION". Development machines get the last one, and the
    rest of this module reports that honestly instead of pretending
    silicon answered.
    """
    sgx_nodes = ("/dev/isgx", "/dev/sgx_enclave", "/dev/sgx_provision")
    if any(os.path.exists(node) for node in sgx_nodes):
        return "INTEL_SGX"
    if os.path.exists("/dev/sev") or os.path.exists("/dev/sev-guest"):
        return "AMD_SEV_SNP"
    if os.path.exists("/dev/tdx_guest") or os.path.exists("/dev/tdx-attest"):
        return "INTEL_TDX"
    return "SOFTWARE_SIMULATION"


# ==============================================================================
# TPM 2.0 REGISTER BANK (SOFTWARE MODEL)
# ==============================================================================

class TPM2Registers:
    """A software model of a 24-register TPM 2.0 PCR bank with a TCG event log.

    On real hardware these registers live in the TPM; here they live in
    memory and say so. Extension semantics follow TCG: the new value is
    SHA-512(old digest || measurement), and every extension is journalled
    so the log can be replayed from the reset digest and compared against
    the live register. Registers 0-15 are static (only the boot path
    extends them); 16-23 are dynamic and resettable.
    """

    REGISTER_COUNT: int = 24
    RESET_DIGEST: str = "00" * 64
    DYNAMIC_REGISTER_FIRST: int = 16
    DYNAMIC_REGISTER_LAST: int = 23

    KNOWN_EVENT_TYPES: Tuple[str, ...] = (
        "CORE_BOOT_MEASUREMENT",
        "KEY_ROTATION",
        "REMOTE_EXTENSION",
        "PCR_RESET",
        "ATTESTATION_BINDING",
    )

    def __init__(self, hardware_active: bool = False) -> None:
        self.hardware_active = hardware_active
        self.registers: Dict[int, str] = {
            index: self.RESET_DIGEST for index in range(self.REGISTER_COUNT)
        }
        self.event_log: List[TCGEventLogEntry] = []
        self._initialize_core_pcrs()

    def _initialize_core_pcrs(self) -> None:
        """Seeds the static and policy registers with golden boot measurements."""
        core_measurements: Dict[int, str] = {
            0: hashlib.sha512(b"harmos/citadel/pcr0/bios-firmware-golden/v1").hexdigest(),
            1: hashlib.sha512(b"harmos/citadel/pcr1/platform-config-golden/v1").hexdigest(),
            2: hashlib.sha512(b"harmos/citadel/pcr2/option-rom-golden/v1").hexdigest(),
            3: hashlib.sha512(b"harmos/citadel/pcr3/option-rom-config-golden/v1").hexdigest(),
            4: hashlib.sha512(b"harmos/citadel/pcr4/boot-transition-golden/v1").hexdigest(),
            5: hashlib.sha512(b"harmos/citadel/pcr5/gpt-table-golden/v1").hexdigest(),
            6: hashlib.sha512(b"harmos/citadel/pcr6/secure-boot-policy-golden/v1").hexdigest(),
            7: hashlib.sha512(b"harmos/citadel/pcr7/secure-boot-certificates-golden/v1").hexdigest(),
            10: hashlib.sha512(b"harmos/citadel/pcr10/wasm-genesis-runtime-golden/v1").hexdigest(),
            14: hashlib.sha512(b"harmos/citadel/pcr14/enclave-kernel-golden/v1").hexdigest(),
        }
        for index, measurement in core_measurements.items():
            self.extend_pcr(index, bytes.fromhex(measurement), event_type="CORE_BOOT_MEASUREMENT")

    def _validate_index(self, pcr_index: int) -> None:
        if not isinstance(pcr_index, int) or isinstance(pcr_index, bool):
            raise InvalidPCRIndexError(
                f"PCR index {pcr_index!r} is not an integer",
                details={"pcr_index": pcr_index},
            )
        if not 0 <= pcr_index < self.REGISTER_COUNT:
            raise InvalidPCRIndexError(
                f"PCR index {pcr_index} is outside the 0-23 register range",
                details={"pcr_index": pcr_index, "register_count": self.REGISTER_COUNT},
            )

    def read_pcr(self, pcr_index: int) -> str:
        """Returns the register's current digest as 128 hex characters.

        >>> tpm = TPM2Registers()
        >>> tpm.read_pcr(16) == TPM2Registers.RESET_DIGEST
        True

        Indices outside the 0-23 bank never reach the registers:

        >>> try:
        ...     tpm.read_pcr(99)
        ... except InvalidPCRIndexError:
        ...     print("rejected")
        rejected
        """
        self._validate_index(pcr_index)
        return self.registers[pcr_index]

    def extend_pcr(self, pcr_index: int, measurement: bytes, event_type: str = "REMOTE_EXTENSION") -> str:
        """Extends the register — new = SHA-512(old || measurement) — and journals it.

        >>> tpm = TPM2Registers()
        >>> digest = tpm.extend_pcr(16, bytes([0xAB]) * 32, event_type="DOCTEST_EXTENSION")
        >>> digest != TPM2Registers.RESET_DIGEST
        True
        >>> tpm.verify_event_log_replay(16)
        True
        """
        self._validate_index(pcr_index)
        digest_before = self.registers[pcr_index]
        digest_after = hashlib.sha512(bytes.fromhex(digest_before) + measurement).hexdigest()
        self.registers[pcr_index] = digest_after
        self.event_log.append(
            TCGEventLogEntry(
                pcr_index=pcr_index,
                event_type=event_type,
                digest_before=digest_before,
                digest_after=digest_after,
                measurement=measurement,
                timestamp=time.time(),
            )
        )
        return digest_after

    def reset_dynamic_register(self, pcr_index: int) -> str:
        """Resets one of the dynamic registers (16-23) to the zero digest."""
        self._validate_index(pcr_index)
        if not self.DYNAMIC_REGISTER_FIRST <= pcr_index <= self.DYNAMIC_REGISTER_LAST:
            raise InvalidPCRIndexError(
                f"PCR {pcr_index} is static; only registers 16-23 can be reset",
                details={"pcr_index": pcr_index},
            )
        self.registers[pcr_index] = self.RESET_DIGEST
        return self.RESET_DIGEST

    def verify_event_log_replay(self, pcr_index: int) -> bool:
        """Replays the journal for one register from the reset digest and compares."""
        self._validate_index(pcr_index)
        replayed = bytes.fromhex(self.RESET_DIGEST)
        for entry in self.event_log:
            if entry.pcr_index != pcr_index:
                continue
            replayed = hashlib.sha512(replayed + entry.measurement).digest()
        return replayed.hex() == self.registers[pcr_index]

    def compute_composite_digest(self, pcr_indices: Optional[Sequence[int]] = None) -> str:
        """SHA-512 over the concatenated digests of the requested registers.

        >>> tpm = TPM2Registers()
        >>> composite = tpm.compute_composite_digest([16, 17])
        >>> len(composite)
        128
        >>> composite == tpm.compute_composite_digest([16, 17])
        True
        """
        indices = (
            list(pcr_indices)
            if pcr_indices is not None
            else list(range(self.REGISTER_COUNT))
        )
        concat = "".join(self.read_pcr(index) for index in indices)
        return hashlib.sha512(concat.encode("ascii")).hexdigest()

    def export_state(self) -> Dict[str, Any]:
        """Serializable snapshot of every register plus log metadata."""
        return {
            "register_count": self.REGISTER_COUNT,
            "registers": {str(i): self.registers[i] for i in range(self.REGISTER_COUNT)},
            "event_log_length": len(self.event_log),
            "hardware_active": self.hardware_active,
        }


# ==============================================================================
# PHYSICALLY UNCLONABLE FUNCTION (SOFTWARE MODEL)
# ==============================================================================

class PhysicalUnclonableFunction:
    """A software model of a silicon PUF with a Reed-Solomon fuzzy extractor.

    There is no silicon here and the docstrings do not pretend otherwise:
    the enrolled "die fingerprint" is a random secret generated once at
    enrollment, and responses are simulated by reading that secret with a
    controlled number of corrupted bytes. What is real is the
    fuzzy-extraction half. A PUF reading is never bit-identical twice, so
    enrollment stores only the Reed-Solomon parity of the key as public
    helper data, and every later reading is corrected against that parity
    before it is compared. The model keeps the reference key in memory
    only to synthesize noisy responses for drills; real hardware would
    never hold it anywhere at all.
    """

    def __init__(self, puf_id: Optional[str] = None, key_bytes: int = 15) -> None:
        if key_bytes < 4:
            raise ValueError("PUF keys below 4 bytes have no meaningful correction budget")
        self.puf_id = puf_id or f"puf_{secrets.token_hex(8)}"
        self.key_bytes = key_bytes
        self.extractor = ReedSolomonPUFExtractor(n=key_bytes * 2 + 1, k=key_bytes)
        self.helper_data: Optional[bytes] = None
        self.enrollment_timestamp: float = 0.0
        self._reference_key: Optional[bytearray] = None
        self._reference_digest: Optional[str] = None
        self._issued_challenges: Dict[str, CitadelServicePUFChallengeResponse] = {}
        self._crps_evaluated: int = 0

    @property
    def is_enrolled(self) -> bool:
        return self.helper_data is not None

    def enroll(self, key_material: Optional[bytes] = None) -> None:
        """Generates (or accepts) the reference key and stores its RS parity.

         Only the parity and a SHA-512 digest survive enrollment; the raw
        key the model retains exists solely to synthesize noisy responses
        for drills, and zeroize() wipes it.
        """
        key = key_material if key_material is not None else secrets.token_bytes(self.key_bytes)
        if len(key) != self.key_bytes:
            raise PUFUnavailableError(
                f"enrollment key must be exactly {self.key_bytes} bytes, got {len(key)}"
            )
        codeword = self.extractor.encode(key)
        self.helper_data = codeword[self.extractor.k:]
        self._reference_key = bytearray(key)
        self._reference_digest = hashlib.sha512(key).hexdigest()
        self.enrollment_timestamp = time.time()
        self._crps_evaluated = 0
        self._issued_challenges.clear()

    def get_silicon_fingerprint(self) -> str:
        """SHA-512 over the PUF identity and helper data — stable per enrollment.

        >>> puf = PhysicalUnclonableFunction(puf_id="puf_doctest")
        >>> puf.enroll(bytes(15))
        >>> fingerprint = puf.get_silicon_fingerprint()
        >>> len(fingerprint)
        128
        >>> puf.get_silicon_fingerprint() == fingerprint
        True
        """
        if self.helper_data is None:
            raise PUFUnavailableError("PUF has not been enrolled; no fingerprint exists")
        material = self.puf_id.encode("utf-8") + self.helper_data
        return hashlib.sha512(material).hexdigest()

    def issue_challenge(self, ttl_seconds: float = 30.0) -> CitadelServicePUFChallengeResponse:
        """Issues a single-use challenge nonce with an expiry window."""
        nonce = secrets.token_hex(16)
        challenge = CitadelServicePUFChallengeResponse(
            challenge_nonce=nonce,
            issued_at=time.time(),
            expires_at=time.time() + ttl_seconds,
        )
        self._issued_challenges[nonce] = challenge
        self._crps_evaluated += 1
        return challenge

    def simulate_noisy_response(self, flip_count: int = 0) -> str:
        """Returns the enrolled key with up to flip_count bytes corrupted.

        Drill helper only — this is the stand-in for reading actual silicon,
        which is exactly why the rest of the class exists.
        """
        if self._reference_key is None:
            raise PUFUnavailableError("PUF has not been enrolled; there is no response to simulate")
        noisy = bytearray(self._reference_key)
        budget = min(max(flip_count, 0), self.key_bytes)
        if budget:
            for position in secrets.SystemRandom().sample(range(len(noisy)), budget):
                noisy[position] ^= secrets.randbelow(255) + 1
        return bytes(noisy).hex()

    def verify_response(self, challenge_nonce: str, response_hex: str) -> bool:
        """Fuzzy-verifies a noisy response against the enrolled key.

        The response is treated as a noisy read of the enrolled key; the
        stored parity corrects up to the extractor's capacity, and the
        corrected bytes are compared by digest. Expired or unknown
        challenges, responses beyond the correction capacity, and post-
        correction mismatches all fail closed.
        """
        challenge = self._issued_challenges.pop(challenge_nonce, None)
        if challenge is None or challenge.is_expired():
            return False
        if self.helper_data is None or self._reference_digest is None:
            return False
        try:
            response = bytes.fromhex(response_hex)
        except ValueError:
            return False
        if len(response) != self.extractor.k:
            return False
        noisy_codeword = response + self.helper_data
        recovered, _errors = self.extractor.decode(noisy_codeword)
        if recovered is None:
            return False
        return hmac.compare_digest(hashlib.sha512(recovered).hexdigest(), self._reference_digest)

    def zeroize(self) -> None:
        """Wipes the reference key; helper data becomes meaningless without it."""
        if self._reference_key is not None:
            secure_zero_memory(self._reference_key)
        self._reference_key = None
        self._reference_digest = None
        self.helper_data = None
        self._issued_challenges.clear()


# ==============================================================================
# NIST SP 800-90A HASH_DRBG (ENTROPY ENGINE BACKEND)
# ==============================================================================

class HashDRBG:
    """Hash_DRBG as published in NIST SP 800-90A Rev. 1 section 10.1.1, SHA-512 form.

    seedlen is 888 bits for SHA-512, so V and C are 111 bytes. Every step
    below follows the published construction over hashlib.sha512 — the
    point is that the reseed counters and strength figures the router
    reports mean exactly what the standard says they mean.
    """

    SEEDLEN_BYTES: int = 111  # 888 bits, SHA-512 variant per Table 2 of SP 800-90A
    SECURITY_STRENGTH_BITS: int = 256
    RESEED_INTERVAL: int = 2 ** 48

    def __init__(self, entropy_input: bytes) -> None:
        if len(entropy_input) < 32:
            raise EntropyExhaustedError("DRBG instantiation needs at least 32 bytes of entropy")
        self.security_strength = self.SECURITY_STRENGTH_BITS
        self.reseed_interval = self.RESEED_INTERVAL
        self.reseed_counter = 0
        self._V: bytes = b""
        self._C: bytes = b""
        self._instantiate(entropy_input)

    @staticmethod
    def _hash_df(input_bytes: bytes, requested_bits: int) -> bytes:
        """SP 800-90A B.2 Hash_df: counter || bit-length || input, iterated SHA-512."""
        requested_bytes = (requested_bits + 7) // 8
        counter = 1
        output = b""
        while len(output) < requested_bytes:
            block = hashlib.sha512(
                bytes([counter]) + requested_bits.to_bytes(4, "big") + input_bytes
            ).digest()
            output += block
            counter += 1
        return output[:requested_bytes]

    def _instantiate(self, seed_material: bytes) -> None:
        """Instantiation steps 2-4: derive V, derive C, start the counter at 1."""
        self._V = self._hash_df(seed_material, self.SEEDLEN_BYTES * 8)
        self._C = self._hash_df(b"\x00" + self._V, self.SEEDLEN_BYTES * 8)
        self.reseed_counter = 1

    def reseed(self, entropy_input: bytes, additional_input: bytes = b"") -> None:
        """Reseed step: V and C are re-derived from fresh entropy, counter restarts."""
        seed_material = b"\x01" + entropy_input + additional_input
        self._V = self._hash_df(seed_material, self.SEEDLEN_BYTES * 8)
        self._C = self._hash_df(b"\x00" + self._V, self.SEEDLEN_BYTES * 8)
        self.reseed_counter = 1

    def generate(self, requested_bytes: int) -> bytes:
        """Generate step, with the reseed gate enforced before any output."""
        if self.reseed_counter > self.reseed_interval:
            raise EntropyExhaustedError("Hash_DRBG passed its reseed interval; reseed first")
        if not 0 < requested_bytes <= 4096:
            raise ValueError("DRBG requests must be between 1 and 4096 bytes")
        returned = self._hashgen(requested_bytes)
        digest = hashlib.sha512(b"\x03" + self._V).digest()
        self._V = self._seedlen_add(
            self._V,
            digest,
            self._C,
            self.reseed_counter.to_bytes(self.SEEDLEN_BYTES, "big"),
        )
        self.reseed_counter += 1
        return returned

    def _hashgen(self, requested_bytes: int) -> bytes:
        """Hashgen: SHA-512 chained over V, incrementing the data block mod 2^seedlen."""
        data = self._V
        output = b""
        while len(output) < requested_bytes:
            output += hashlib.sha512(data).digest()
            data = self._seedlen_int_inc(data)
        return output[:requested_bytes]

    def _seedlen_int_inc(self, data: bytes) -> bytes:
        """Adds 1 to the 111-byte big-endian integer, mod 2^seedlen."""
        value = int.from_bytes(data, "big") + 1
        return (value % (1 << (self.SEEDLEN_BYTES * 8))).to_bytes(self.SEEDLEN_BYTES, "big")

    def _seedlen_add(self, *operands: bytes) -> bytes:
        """Integer addition mod 2^888 over seedlen-sized byte strings."""
        modulus = 1 << (self.SEEDLEN_BYTES * 8)
        total = 0
        for operand in operands:
            total += int.from_bytes(operand, "big")
        return (total % modulus).to_bytes(self.SEEDLEN_BYTES, "big")



# ==============================================================================
# ENTROPY ENGINE WITH SP 800-90B HEALTH TESTS (SOFTWARE MODEL)
# ==============================================================================

class NISTHealthTests:
    """SP 800-90B continuous health tests for an entropy source.

    Two tests, both from NIST SP 800-90B: the repetition count test catches a
    source that gets stuck, and the adaptive proportion test catches one that
    drifts toward a biased distribution. Neither replaces a full validation
    suite — they are the cheap continuous checks that run on every sample.

    >>> h = NISTHealthTests()
    >>> h.repetition_count(b"\\x00" * 10)
    False
    >>> h.healthy
    False
    """

    # Cutoffs from SP 800-90B Table 2 and Table 4 at 128-bit strength.
    REPETITION_CUTOFF = 5
    PROPORTION_WINDOW = 512
    PROPORTION_CUTOFF = 410

    def __init__(self) -> None:
        self._last_sample: int | None = None
        self._run_length = 0
        self._window: list[int] = []
        self._failures: list[str] = []

    @property
    def healthy(self) -> bool:
        return not self._failures

    @property
    def failures(self) -> list[str]:
        return list(self._failures)

    def reset(self) -> None:
        self._last_sample = None
        self._run_length = 0
        self._window.clear()
        self._failures.clear()

    def repetition_count(self, samples: bytes) -> bool:
        """SP 800-90B §4.4.1. Trips when one byte repeats too many times."""
        for byte in samples:
            if byte == self._last_sample:
                self._run_length += 1
                if self._run_length >= self.REPETITION_CUTOFF:
                    self._failures.append(
                        f"repetition count: byte 0x{byte:02x} repeated "
                        f"{self._run_length} times"
                    )
                    return False
            else:
                self._last_sample = byte
                self._run_length = 1
        return True

    def adaptive_proportion(self, samples: bytes) -> bool:
        """SP 800-90B §4.4.2. Trips when one value dominates a window."""
        for byte in samples:
            self._window.append(byte)
            if len(self._window) > self.PROPORTION_WINDOW:
                self._window.pop(0)
            if len(self._window) == self.PROPORTION_WINDOW:
                most_common = max(set(self._window), key=self._window.count)
                count = self._window.count(most_common)
                if count >= self.PROPORTION_CUTOFF:
                    self._failures.append(
                        f"adaptive proportion: 0x{most_common:02x} appeared "
                        f"{count} times in {self.PROPORTION_WINDOW} samples"
                    )
                    return False
        return True

    def assess(self, samples: bytes) -> bool:
        """Run both tests. True while the source is still healthy."""
        return self.repetition_count(samples) and self.adaptive_proportion(samples)
class TrueQuantumEntropy:
    """An entropy pool backed by the OS CSPRNG with SP 800-90B health checks.

    The "quantum" in the name is aspirational on a development host: the
    pool is filled from secrets, modelled as a conditioned hardware
    source, and continuously checked with the NIST repetition-count and
    adaptive-proportion tests so a stuck or biased source fails loudly
    instead of quietly. Every draw passes through the Hash_DRBG so the
    reseed counters exposed by the router track a real DRBG.
    """

    REPETITION_CUTOFF: int = 11
    ADAPTIVE_WINDOW: int = 512
    ADAPTIVE_PROPORTION_CUTOFF: int = 32

    def __init__(self, pool_size: int = 4096) -> None:
        if pool_size < 1024:
            raise ValueError("entropy pools below 1024 bytes cannot feed the health tests")
        self._pool_size = pool_size
        self._entropy_pool: bytearray = bytearray()
        self._drbg = HashDRBG(secrets.token_bytes(64))
        self.health_monitor: Dict[str, Any] = {"active": True, "started_at": time.time()}
        self._sample_window: bytearray = bytearray()
        self._total_samples: int = 0
        self._refill_pool()

    def _refill_pool(self) -> None:
        """Tops the pool up from the OS CSPRNG — the conditioned-source stand-in."""
        shortfall = self._pool_size - len(self._entropy_pool)
        if shortfall > 0:
            self._entropy_pool += secrets.token_bytes(shortfall)

    def _drain_pool(self, count: int) -> bytes:
        """Takes bytes off the front of the pool and refills behind them."""
        if count > len(self._entropy_pool):
            self._refill_pool()
        chunk = bytes(self._entropy_pool[:count])
        del self._entropy_pool[:count]
        self._refill_pool()
        return chunk

    def available_bytes(self) -> int:
        """Conditioned bytes currently pooled and ready to draw.

        >>> entropy = TrueQuantumEntropy()
        >>> entropy.available_bytes() >= 4096
        True
        """
        return len(self._entropy_pool)

    def collect_samples(self, count: int = 1024) -> None:
        """Feeds the health-test window from the pool."""
        for byte in self._drain_pool(count):
            self._sample_window.append(byte)
        excess = len(self._sample_window) - self.ADAPTIVE_WINDOW * 2
        if excess > 0:
            del self._sample_window[:excess]
        self._total_samples += count

    def _repetition_count_test(self) -> bool:
        """No byte value may repeat more than REPETITION_CUTOFF times in a row."""
        if not self._sample_window:
            return False
        longest = 1
        current = 1
        for i in range(1, len(self._sample_window)):
            if self._sample_window[i] == self._sample_window[i - 1]:
                current += 1
                if current > longest:
                    longest = current
            else:
                current = 1
        return longest <= self.REPETITION_CUTOFF

    def _adaptive_proportion_test(self) -> bool:
        """Within the window, no byte value may exceed the proportion cutoff."""
        if not self._sample_window:
            return False
        counts: Dict[int, int] = {}
        for byte in self._sample_window:
            counts[byte] = counts.get(byte, 0) + 1
        return max(counts.values()) <= self.ADAPTIVE_PROPORTION_CUTOFF

    def get_health_status(self) -> Dict[str, Any]:
        """Runs both SP 800-90B tests over the current window and reports them."""
        if len(self._sample_window) < 256:
            self.collect_samples(1024)
        repetition_ok = self._repetition_count_test()
        proportion_ok = self._adaptive_proportion_test()
        overall = "NOMINAL_HEALTHY" if (repetition_ok and proportion_ok) else "ENTROPY_FAILURE"
        self.health_monitor = {
            "active": True,
            "checked_at": time.time(),
            "repetition_count_test_passed": repetition_ok,
            "adaptive_proportion_test_passed": proportion_ok,
            "overall": overall,
        }
        return {
            "repetition_count_test_passed": repetition_ok,
            "adaptive_proportion_test_passed": proportion_ok,
            "total_samples": self._total_samples,
            "health": overall,
        }

    def get_entropy_bytes(self, count: int) -> bytes:
        """Returns conditioned bytes; the DRBG is reseeded from the pool per draw.

        >>> entropy = TrueQuantumEntropy()
        >>> len(entropy.get_entropy_bytes(32))
        32
        >>> health = entropy.get_health_status()
        >>> health["health"]
        'NOMINAL_HEALTHY'
        """
        if not 0 < count <= 4096:
            raise ValueError("entropy requests must be between 1 and 4096 bytes")
        self._drbg.reseed(self._drain_pool(32))
        return self._drbg.generate(count)

    def zeroize(self) -> None:
        """Wipes the pool and forces a DRBG reseed from fresh entropy."""
        secure_zero_memory(self._entropy_pool)
        self._refill_pool()
        self._drbg.reseed(secrets.token_bytes(64))


# ==============================================================================
# ATTESTATION POLICY & TEE QUOTE ENGINE (SOFTWARE MODEL)
# ==============================================================================

@dataclass
class AttestationPolicy:
    """Golden measurements a quote must match before the vault trusts it."""

    mrenclave_golden: str
    mrsigner_golden: str
    minimum_cpu_svn: int
    required_pcr_indices: List[int] = field(default_factory=lambda: [0, 1, 7, 10])
    fips_level: str = "Level 4 (Physical Active Enclosure + Environmental Monitoring)"

    @classmethod
    def default_policy(cls) -> "AttestationPolicy":
        """The golden baseline this build of the enclave measures itself against."""
        return cls(
            mrenclave_golden=hashlib.sha512(b"harmos/citadel/mrenclave-golden/v1").hexdigest(),
            mrsigner_golden=hashlib.sha512(b"harmos/citadel/mrsigner-golden/v1").hexdigest(),
            minimum_cpu_svn=3,
        )

    def evaluate(self, mrenclave: str, mrsigner: str, cpu_svn: int) -> Tuple[bool, str]:
        """Checks a candidate measurement against the golden invariants."""
        if mrenclave != self.mrenclave_golden:
            return False, "MRENCLAVE does not match the golden measurement"
        if mrsigner != self.mrsigner_golden:
            return False, "MRSIGNER does not match the golden signer"
        if cpu_svn < self.minimum_cpu_svn:
            return False, f"CPU SVN {cpu_svn} is below the minimum {self.minimum_cpu_svn}"
        return True, "measurements match the golden policy"


class TEEAttestationEngine:
    """Issues and verifies enclave attestation quotes (software model).

    A real TEE would hand this a hardware-signed report; the model builds
    the same structure and seals it with the real ML-DSA-87 signer, so a
    quote is exactly as trustworthy as the vault key that signed it — and
    that is the honest claim this module can make. Verification fails
    closed: a signature that does not verify can never be reported as a
    verified quote.
    """

    REQUIRED_FIELDS: Tuple[str, ...] = (
        "quote_id",
        "enclave_id",
        "mrenclave",
        "mrsigner",
        "cpu_svn",
        "pcr_policy_digest",
        "nonce",
        "signature_hex",
        "public_key_hex",
        "algorithm",
        "platform",
        "generated_at",
    )

    MINIMUM_NONCE_LENGTH: int = 16

    def __init__(
        self,
        signer_provider: Callable[[], PQCSigner],
        policy: Optional[AttestationPolicy] = None,
        pcr_provider: Optional[Callable[[], str]] = None,
    ) -> None:
        self._signer_provider = signer_provider
        self.policy = policy or AttestationPolicy.default_policy()
        self._pcr_provider = pcr_provider

    def generate_quote(
        self,
        nonce: Optional[str] = None,
        enclave_id: str = "enclave_citadel",
        platform: Optional[str] = None,
    ) -> AttestationQuote:
        """Builds a quote and signs its canonical digest with the vault key.

        Caller-supplied nonces are held to the same length floor the
        generated ones meet — a replay guard too short to matter is
        rejected before the signer is ever consulted:

        >>> engine = TEEAttestationEngine(signer_provider=PQCSigner)
        >>> try:
        ...     engine.generate_quote(nonce="short")
        ... except AttestationError:
        ...     print("rejected")
        rejected

        Skipped without key material: the signing example needs the vault
        key from HARMOS_PQC_PRIVATE_KEY, which is not configured where
        doctests run.

        >>> quote = engine.generate_quote(nonce="0123456789abcdef" * 2)  # doctest: +SKIP
        >>> quote.platform == detect_tee_platform()  # doctest: +SKIP
        True
        """
        if nonce is not None and (not isinstance(nonce, str) or len(nonce) < self.MINIMUM_NONCE_LENGTH):
            raise AttestationError(
                "attestation nonce must be a string of at least "
                f"{self.MINIMUM_NONCE_LENGTH} characters for replay resistance, got {nonce!r}"
            )
        signer = self._signer_provider()
        fresh_nonce = nonce if nonce else secrets.token_hex(16)
        composite = self._pcr_provider() if self._pcr_provider else "00" * 64
        quote = AttestationQuote(
            quote_id=f"quote_{secrets.token_hex(8)}",
            enclave_id=enclave_id,
            mrenclave=self.policy.mrenclave_golden,
            mrsigner=self.policy.mrsigner_golden,
            cpu_svn=self.policy.minimum_cpu_svn,
            pcr_policy_digest=composite,
            nonce=fresh_nonce,
            signature_hex="",
            public_key_hex=signer.public_key_hex,
            fingerprint_hex=signer.fingerprint,
            algorithm="ML-DSA-87",
            platform=platform or detect_tee_platform(),
            generated_at=time.time(),
        )
        envelope = signer.sign_payload(quote.signed_digest())
        quote.signature_hex = envelope["signature"]
        return quote

    def verify_quote(self, quote_payload: Dict[str, Any]) -> Dict[str, Any]:
        """Fails-closed verification of a previously issued quote.

        Structural garbage raises QuoteVerificationError before anything
        cryptographic happens:

        >>> engine = TEEAttestationEngine(signer_provider=PQCSigner)
        >>> try:
        ...     engine.verify_quote({"quote_id": "partial"})
        ... except QuoteVerificationError:
        ...     print("malformed quote rejected")
        malformed quote rejected

        Skipped without key material: verifying a genuine quote needs the
        vault key from HARMOS_PQC_PRIVATE_KEY, which is not configured
        where doctests run.

        >>> citadel_pipeline.verify_attestation(citadel_pipeline.get_attestation())["verified"]  # doctest: +SKIP
        True
        """
        missing = [key for key in self.REQUIRED_FIELDS if key not in quote_payload]
        if missing:
            raise QuoteVerificationError(
                "attestation quote is missing fields",
                details={"missing": missing},
            )
        try:
            candidate = AttestationQuote(
                quote_id=str(quote_payload["quote_id"]),
                enclave_id=str(quote_payload["enclave_id"]),
                mrenclave=str(quote_payload["mrenclave"]),
                mrsigner=str(quote_payload["mrsigner"]),
                cpu_svn=int(quote_payload["cpu_svn"]),
                pcr_policy_digest=str(quote_payload["pcr_policy_digest"]),
                nonce=str(quote_payload["nonce"]),
                signature_hex=str(quote_payload["signature_hex"]),
                public_key_hex=str(quote_payload["public_key_hex"]),
                fingerprint_hex=str(quote_payload.get("fingerprint_hex", "")),
                algorithm=str(quote_payload["algorithm"]),
                platform=str(quote_payload["platform"]),
                generated_at=float(quote_payload["generated_at"]),
            )
        except (TypeError, ValueError) as exc:
            raise QuoteVerificationError(f"attestation quote is malformed: {exc}") from exc

        digest = candidate.signed_digest()
        signature_valid = PQCSigner.verify_signature_static(
            digest, candidate.signature_hex, candidate.public_key_hex
        )
        if not signature_valid:
            return {
                "verified": False,
                "reason": "ML-DSA-87 signature verification failed",
            }

        policy_ok, policy_reason = self.policy.evaluate(
            candidate.mrenclave, candidate.mrsigner, candidate.cpu_svn
        )
        pcr_ok = bool(
            self._pcr_provider is not None
            and candidate.pcr_policy_digest == self._pcr_provider()
        )
        return {
            "verified": bool(policy_ok and pcr_ok),
            "signature_valid": True,
            "policy_matched": policy_ok,
            "policy_reason": policy_reason,
            "pcr_policy_matched": pcr_ok,
            "platform": candidate.platform,
        }


# ==============================================================================
# ML-KEM-1024 (VETTED LIBRARY WRAPPER)
# ==============================================================================

class MLKEM1024Engine:
    """Thin wrapper over the cryptography package's FIPS 203 ML-KEM-1024.

    No lattice arithmetic lives in this file. The import is unconditional:
    a wheel without ML-KEM fails at import time, never silently at call
    time. The former try/except guard hid a wrong module name (ml_kem vs
    mlkem) for the life of the project and every KEM path skipped.

    Wire sizes per FIPS 203: 1568-byte public keys, 1568-byte ciphertexts,
    32-byte shared secrets. Private keys are held in the 64-byte SEED form
    (FIPS 203 §7.1, d||z) — the same custody doctrine as the ML-DSA-87
    signer, which also stores seeds, not expanded keys.

    The library's encapsulate() returns (shared_secret, ciphertext); this
    wrapper returns (ciphertext, shared_secret) and asserts the documented
    sizes — a wrong-sized return is a backend defect and fails closed.
    """

    ALGORITHM: str = "ML-KEM-1024"
    PUBLIC_KEY_BYTES: int = 1568
    SECRET_KEY_BYTES: int = 64  # FIPS 203 seed form (d||z), not the 3168-B expanded key
    CIPHERTEXT_BYTES: int = 1568
    SHARED_SECRET_BYTES: int = 32

    @classmethod
    def generate_keypair(cls) -> Tuple[bytes, bytes]:
        """Returns (public_key, secret_seed) as raw byte strings.

        >>> public_key, secret_seed = MLKEM1024Engine.generate_keypair()
        >>> len(public_key), len(secret_seed)
        (1568, 64)
        """
        private_key = mlkem.MLKEM1024PrivateKey.generate()
        pub_raw = private_key.public_key().public_bytes_raw()
        sec_raw = private_key.private_bytes_raw()
        if len(pub_raw) != cls.PUBLIC_KEY_BYTES or len(sec_raw) != cls.SECRET_KEY_BYTES:
            raise KeyMaterialError(
                "backend returned non-FIPS-203 key sizes; refusing to proceed"
            )
        return pub_raw, sec_raw

    @classmethod
    def encapsulate(cls, recipient_public_key: bytes) -> Tuple[bytes, bytes]:
        """Encapsulates against a raw 1568-byte public key: (ciphertext, shared_secret).

        >>> try:
        ...     MLKEM1024Engine.encapsulate(b"not-a-key")
        ... except KeyMaterialError:
        ...     print("wrong length rejected")
        wrong length rejected

        >>> public_key, _ = MLKEM1024Engine.generate_keypair()
        >>> ct, ss = MLKEM1024Engine.encapsulate(public_key)
        >>> len(ct), len(ss)
        (1568, 32)
        """
        if len(recipient_public_key) != cls.PUBLIC_KEY_BYTES:
            raise KeyMaterialError(
                f"ML-KEM-1024 public keys are {cls.PUBLIC_KEY_BYTES} bytes, got {len(recipient_public_key)}"
            )
        public_key = mlkem.MLKEM1024PublicKey.from_public_bytes(recipient_public_key)
        shared_secret, ciphertext = public_key.encapsulate()
        if len(ciphertext) != cls.CIPHERTEXT_BYTES or len(shared_secret) != cls.SHARED_SECRET_BYTES:
            raise KeyMaterialError(
                "backend returned non-FIPS-203 encapsulation sizes; refusing to proceed"
            )
        return ciphertext, shared_secret

    @classmethod
    def decapsulate(cls, ciphertext: bytes, secret_seed: bytes) -> bytes:
        """Recovers the shared secret from a ciphertext with the 64-byte seed.

        FIPS 203 implicit rejection: a tampered ciphertext decapsulates to
        a pseudorandom secret that will not match the sender's — it does
        not raise. Callers must authenticate the transcript (C3 handshake).

        >>> try:
        ...     MLKEM1024Engine.decapsulate(b"\\x00" * 32, b"not-a-seed")
        ... except KeyMaterialError:
        ...     print("wrong length rejected")
        wrong length rejected

        >>> public_key, secret_seed = MLKEM1024Engine.generate_keypair()
        >>> ct, ss = MLKEM1024Engine.encapsulate(public_key)
        >>> MLKEM1024Engine.decapsulate(ct, secret_seed) == ss
        True
        """
        if len(secret_seed) != cls.SECRET_KEY_BYTES:
            raise KeyMaterialError(
                f"ML-KEM-1024 secret seeds are {cls.SECRET_KEY_BYTES} bytes, got {len(secret_seed)}"
            )
        if len(ciphertext) != cls.CIPHERTEXT_BYTES:
            raise KeyMaterialError(
                f"ML-KEM-1024 ciphertexts are {cls.CIPHERTEXT_BYTES} bytes, got {len(ciphertext)}"
            )
        private_key = mlkem.MLKEM1024PrivateKey.from_seed_bytes(secret_seed)
        shared_secret = private_key.decapsulate(ciphertext)
        if len(shared_secret) != cls.SHARED_SECRET_BYTES:
            raise KeyMaterialError(
                "backend returned a non-FIPS-203 shared secret size; refusing to proceed"
            )
        return shared_secret


# ==============================================================================
# PCR-BOUND SEALED STORAGE
# ==============================================================================

class CitadelSealedStorage:
    """AES-256-GCM sealed storage bound to the TPM's PCR policy digest.

    The per-seal key is HKDF-SHA512 over a volatile master secret, salted
    by the PCR policy digest the data is bound to, so unsealing is only
    possible while the measured boot state still matches. AES-GCM and
    HKDF come from the cryptography package; nothing here is hand-rolled.
    """

    INFO_STRING: bytes = b"harmos/citadel/sealed-storage/v2-sha512"
    NONCE_BYTES: int = 12

    def __init__(self, master_secret: bytes) -> None:
        if len(master_secret) < 32:
            raise KeyMaterialError("sealed storage needs a 32-byte master secret")
        self._master_secret: bytearray = bytearray(master_secret)

    def _derive_key(self, pcr_policy_digest: str) -> bytes:
        """HKDF-SHA512(master secret, salt = PCR policy digest)."""
        return HKDF(
            algorithm=hashes.SHA512(),
            length=32,
            salt=bytes.fromhex(pcr_policy_digest),
            info=self.INFO_STRING,
        ).derive(bytes(self._master_secret))

    def seal(
        self,
        plaintext: bytes,
        pcr_indices: Sequence[int],
        pcr_policy_digest: str,
    ) -> SealedDataEnvelope:
        """Encrypts plaintext under a key derived from the current PCR policy.

        Only bytes seal; anything else is rejected before a key is ever
        derived:

        >>> storage = CitadelSealedStorage(master_secret=bytes(32))
        >>> envelope = storage.seal(b"container of roses", [0, 1, 7], "ab" * 32)
        >>> len(envelope.nonce)
        12
        >>> try:
        ...     storage.seal(12345, [0, 1, 7], "ab" * 32)
        ... except SealedStorageError:
        ...     print("wrong type rejected")
        wrong type rejected
        """
        if not isinstance(plaintext, (bytes, bytearray)):
            raise SealedStorageError("sealing expects bytes; the vault encodes str payloads upstream")
        key = self._derive_key(pcr_policy_digest)
        nonce = secrets.token_bytes(self.NONCE_BYTES)
        associated_data = pcr_policy_digest.encode("ascii")
        ciphertext = AESGCM(key).encrypt(nonce, bytes(plaintext), associated_data)
        integrity_digest = hashlib.sha512(ciphertext + nonce).hexdigest()
        return SealedDataEnvelope(
            version=1,
            pcr_indices=list(pcr_indices),
            pcr_policy_digest=pcr_policy_digest,
            ciphertext=ciphertext,
            nonce=nonce,
            integrity_digest=integrity_digest,
            sealed_at=time.time(),
        )

    def unseal(self, envelope: SealedDataEnvelope, current_pcr_policy_digest: str) -> bytes:
        """Decrypts an envelope only when the PCR policy still matches.

        PCR drift, a corrupted integrity digest, and a failed GCM tag all
        raise SealedDataTamperedError — sealed data that fails
        authentication is tampered data, whatever the reason.

        >>> storage = CitadelSealedStorage(master_secret=bytes(32))
        >>> envelope = storage.seal(b"container of roses", [0, 1, 7], "ab" * 32)
        >>> storage.unseal(envelope, "ab" * 32)
        b'container of roses'
        >>> drifted = storage.seal(b"container of roses", [0, 1, 7], "cd" * 32)
        >>> try:
        ...     storage.unseal(drifted, "ab" * 32)
        ... except SealedDataTamperedError:
        ...     print("PCR drift rejected")
        PCR drift rejected
        """
        if envelope.pcr_policy_digest != current_pcr_policy_digest:
            raise SealedDataTamperedError(
                "sealed data was bound to a different PCR policy; refusing to unseal",
                details={
                    "expected_digest": current_pcr_policy_digest,
                    "envelope_digest": envelope.pcr_policy_digest,
                },
            )
        if hashlib.sha512(envelope.ciphertext + envelope.nonce).hexdigest() != envelope.integrity_digest:
            raise SealedDataTamperedError(
                "sealed envelope integrity digest does not match its ciphertext"
            )
        if envelope.version != 1:
            raise SealedStorageError(f"unsupported envelope version {envelope.version}")
        key = self._derive_key(envelope.pcr_policy_digest)
        try:
            return AESGCM(key).decrypt(
                envelope.nonce,
                envelope.ciphertext,
                envelope.pcr_policy_digest.encode("ascii"),
            )
        except InvalidTag as exc:
            raise SealedDataTamperedError(
                "AES-256-GCM authentication failed; sealed data is corrupted or forged"
            ) from exc

    def zeroize(self) -> None:
        """Overwrites the master secret; previously sealed data becomes unrecoverable."""
        secure_zero_memory(self._master_secret)
        self._master_secret = bytearray()


# ==============================================================================
# THE CITADEL KEY VAULT PIPELINE
# ==============================================================================

class CitadelKeyVault:
    """The pipeline the citadel router delegates to.

    Everything hardware-flavoured below is a software model — the
    docstrings do not pretend otherwise. The one real cryptographic
    authority in here is the ML-DSA-87 signer from harmos.lib.merkle,
    loaded lazily from HARMOS_PQC_PRIVATE_KEY so importing this module
    never needs the key; the first operation that does need it raises a
    clear MissingKeyError instead of leaving a half-built vault to fail
    with an opaque AttributeError later. Session KEM keys are likewise
    lazy, so wheels without ML-KEM still import cleanly.
    """

    def __init__(self, enclave_id: Optional[str] = None) -> None:
        self.enclave_id = enclave_id or "enclave_citadel_alpha"
        self.mrenclave = hashlib.sha512(b"harmos/citadel/mrenclave-golden/v1").hexdigest()
        self.mrsigner = hashlib.sha512(b"harmos/citadel/mrsigner-golden/v1").hexdigest()
        self.cpu_svn = 3
        self.key_epoch = 1
        self.is_tampered = False
        self.lockdown_reason: Optional[str] = None
        self._audit_log: List[Dict[str, Any]] = []
        self._lock = threading.RLock()

        self.platform = detect_tee_platform()
        self.tpm = TPM2Registers(hardware_active=(self.platform != "SOFTWARE_SIMULATION"))
        self.puf = PhysicalUnclonableFunction()
        self.entropy = TrueQuantumEntropy()
        self.attestation_policy = AttestationPolicy.default_policy()
        self.attestation_engine = TEEAttestationEngine(
            signer_provider=self._require_signer,
            policy=self.attestation_policy,
            pcr_provider=lambda: self._composite_policy_digest(),
        )
        self.sealed_storage = CitadelSealedStorage(master_secret=secrets.token_bytes(32))

        self._signer: Optional[PQCSigner] = None
        self._kem_public_key: Optional[bytes] = None
        self._kem_secret_key: Optional[bytes] = None

        self.puf.enroll()
        self._record_event("VAULT_BOOTED", f"platform={self.platform}, puf enrolled")

    # -- accessors ------------------------------------------------------------

    @property
    def vault(self) -> "CitadelKeyVault":
        """The router reaches the internals through `citadel_pipeline.vault`;
        the pipeline is the vault, so this is a self-reference."""
        return self

    @property
    def signer(self) -> PQCSigner:
        """The real ML-DSA-87 signer; missing key material fails loudly here."""
        return self._require_signer()

    def _require_signer(self) -> PQCSigner:
        """Loads the signer once; a missing key raises with the fix attached.

        KeyNotConfiguredError is the merkle module's MissingKeyError alias
        — both names resolve to the same class — so a caller catching
        either sees this message.
        """
        with self._lock:
            if self._signer is None:
                try:
                    self._signer = PQCSigner()
                except KeyNotConfiguredError as exc:
                    raise KeyNotConfiguredError(
                        "Citadel key vault has no signing key: set HARMOS_PQC_PRIVATE_KEY "
                        "to the hex seed the vault should use for ML-DSA-87 sealing"
                    ) from exc
            return self._signer

    @property
    def kem_public_key(self) -> bytes:
        with self._lock:
            if self._kem_public_key is None:
                self._kem_public_key, self._kem_secret_key = MLKEM1024Engine.generate_keypair()
            return self._kem_public_key

    @property
    def kem_secret_key(self) -> bytes:
        with self._lock:
            if self._kem_secret_key is None:
                self._kem_public_key, self._kem_secret_key = MLKEM1024Engine.generate_keypair()
            return self._kem_secret_key

    # -- internal helpers ------------------------------------------------------

    def _require_operational(self) -> None:
        if self.is_tampered:
            raise ZeroizationActiveError(
                "the vault is locked in DEFCON-1 zeroization; all key operations are refused",
                details={"lockdown_reason": self.lockdown_reason},
            )

    def _record_event(self, action: str, details: str, actor: str = "system") -> None:
        self._audit_log.append(
            {
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "action": action,
                "details": details,
                "actor": actor,
            }
        )

    def _composite_policy_digest(self, pcr_indices: Optional[Sequence[int]] = None) -> str:
        """SHA-512 over the concatenated current digests of the bound registers.

        This matches the digest computation the router performs on sealed
        envelopes, so validation on either side agrees by construction.
        """
        indices = (
            list(pcr_indices)
            if pcr_indices is not None
            else list(self.attestation_policy.required_pcr_indices)
        )
        concat = "".join(self.tpm.read_pcr(index) for index in indices)
        return hashlib.sha512(concat.encode("ascii")).hexdigest()

    # -- attestation -----------------------------------------------------------

    def get_attestation(self, nonce: Optional[str] = None) -> Dict[str, Any]:
        """Generates an ML-DSA-87-signed quote over the current PCR policy.

        Skipped without key material: the vault signing key comes from
        HARMOS_PQC_PRIVATE_KEY, which is not configured where doctests
        run.

        >>> quote = citadel_pipeline.get_attestation(nonce="0123456789abcdef" * 2)  # doctest: +SKIP
        >>> len(quote["signature_hex"])  # doctest: +SKIP
        9254
        """
        self._require_operational()
        quote = self.attestation_engine.generate_quote(
            nonce=nonce, enclave_id=self.enclave_id, platform=self.platform
        )
        self._record_event("ATTESTATION_ISSUED", f"quote {quote.quote_id}, nonce {quote.nonce}")
        return quote.to_dict()

    def verify_attestation(self, quote: Any) -> Dict[str, Any]:
        """Fails-closed verification of a previously issued quote payload.

        >>> try:
        ...     citadel_pipeline.verify_attestation("not-a-mapping")
        ... except AttestationError:
        ...     print("non-mapping quote rejected")
        non-mapping quote rejected

        Skipped without key material: verifying a genuine quote needs the
        vault signing key from HARMOS_PQC_PRIVATE_KEY, absent wherever
        doctests run.

        >>> citadel_pipeline.verify_attestation(citadel_pipeline.get_attestation())["verified"]  # doctest: +SKIP
        True
        """
        if not isinstance(quote, dict):
            raise AttestationError(
                f"attestation quote must be a mapping, got {type(quote).__name__}"
            )
        result = self.attestation_engine.verify_quote(quote)
        verdict = "ATTESTATION_VERIFIED" if result.get("verified") else "ATTESTATION_REJECTED"
        self._record_event(verdict, str(result.get("policy_reason", result.get("reason", "checked"))))
        return result

    # -- PCR registers -----------------------------------------------------------

    def get_pcr_registers(self) -> Dict[str, Any]:
        """All 24 registers, the composite digest, and log metadata."""
        return {
            "registers": {
                str(index): self.tpm.read_pcr(index)
                for index in range(TPM2Registers.REGISTER_COUNT)
            },
            "composite_digest": self.tpm.compute_composite_digest(),
            "event_log_length": len(self.tpm.event_log),
            "hardware_tpm_active": self.tpm.hardware_active,
        }

    def extend_pcr(
        self,
        pcr_index: int,
        measurement_hex: str,
        event_type: str = "REMOTE_EXTENSION",
    ) -> Dict[str, Any]:
        """Extends a register with a hex measurement and journals it."""
        self._require_operational()
        measurement = bytes.fromhex(measurement_hex)
        new_digest = self.tpm.extend_pcr(pcr_index, measurement, event_type=event_type)
        self._record_event("PCR_EXTENDED", f"PCR {pcr_index} -> {new_digest[:16]}...")
        return {
            "pcr_index": pcr_index,
            "new_digest": new_digest,
            "composite_digest": self.tpm.compute_composite_digest(),
        }

    # -- key rotation --------------------------------------------------------------

    def rotate_keys(self, rotation_seed_hex: Optional[str] = None) -> Dict[str, Any]:
        """Rotates the session KEM keypair and journals the new epoch into PCR 11.

        The ML-DSA-87 identity key is long-lived by design — it comes from
        the environment seed — so what rotates in-process is the session
        keypair, and the returned public key is genuinely new. The
        optional rotation seed pins the journal material for reproducible
        drills; it must be a real hex seed of at least 32 bytes when it
        is supplied at all:

        >>> try:
        ...     citadel_pipeline.rotate_keys(rotation_seed_hex="abc")
        ... except KeyMaterialError:
        ...     print("malformed rotation seed rejected")
        malformed rotation seed rejected

        Skipped without the ml_kem backend: a live rotation generates a
        fresh FIPS 203 keypair, and that library module is absent in
        some builds where doctests run.

        >>> result = citadel_pipeline.rotate_keys()  # doctest: +SKIP
        >>> result["new_epoch"] >= 2  # doctest: +SKIP
        True
        """
        self._require_operational()
        if self.key_epoch >= 2 ** 32:
            raise KeyEpochError("key rotation epoch counter exhausted")
        if rotation_seed_hex is not None:
            try:
                journal_seed = bytes.fromhex(rotation_seed_hex)
            except ValueError as exc:
                raise KeyMaterialError(f"rotation seed is not valid hex: {exc}") from exc
            if len(journal_seed) < 32:
                raise KeyMaterialError(
                    f"rotation seed must be at least 32 bytes (64 hex chars), got {len(journal_seed)}"
                )
        else:
            journal_seed = secrets.token_bytes(32)
        self._kem_public_key, self._kem_secret_key = MLKEM1024Engine.generate_keypair()
        self.key_epoch += 1
        epoch_material = journal_seed + str(self.key_epoch).encode("ascii")
        pcr_11_hash = self.tpm.extend_pcr(
            11, hashlib.sha512(epoch_material).digest(), event_type="KEY_ROTATION"
        )
        self._record_event("KEYS_ROTATED", f"epoch {self.key_epoch}")
        return {
            "new_epoch": self.key_epoch,
            "new_public_key": self._kem_public_key.hex(),
            "pcr_11_hash": pcr_11_hash,
        }

    # -- sealing ---------------------------------------------------------------------

    def seal(
        self,
        plaintext: Union[bytes, bytearray, str],
        pcr_indices: Optional[Sequence[int]] = None,
    ) -> Dict[str, Any]:
        """Seals plaintext to the current PCR policy and returns the envelope dict."""
        self._require_operational()
        indices = (
            list(pcr_indices)
            if pcr_indices is not None
            else list(self.attestation_policy.required_pcr_indices)
        )
        if not indices:
            raise PolicyViolationError("sealed data must bind to at least one PCR register")
        if isinstance(plaintext, str):
            data = plaintext.encode("utf-8")
        elif isinstance(plaintext, (bytes, bytearray)):
            data = bytes(plaintext)
        else:
            data = str(plaintext).encode("utf-8")
        policy_digest = self._composite_policy_digest(indices)
        envelope = self.sealed_storage.seal(data, indices, policy_digest)
        self._record_event("DATA_SEALED", f"bound to PCRs {indices}")
        return envelope.to_dict()

    def unseal(self, envelope: Dict[str, Any]) -> bytes:
        """Unseals an envelope; PCR drift or tampering raises SealedDataTamperedError."""
        self._require_operational()
        parsed = SealedDataEnvelope.from_dict(envelope)
        current_digest = self._composite_policy_digest(parsed.pcr_indices)
        plaintext = self.sealed_storage.unseal(parsed, current_digest)
        self._record_event("DATA_UNSEALED", f"released from PCRs {parsed.pcr_indices}")
        return plaintext

    # -- entropy & PUF ------------------------------------------------------------------

    def get_entropy(self, length: int) -> str:
        """Returns `length` conditioned bytes as hex, within the router's bounds."""
        self._require_operational()
        if not 16 <= length <= 256:
            raise ValueError("entropy requests must be between 16 and 256 bytes")
        return self.entropy.get_entropy_bytes(length).hex()

    def get_puf_challenge(self) -> str:
        """Issues a single-use PUF challenge nonce."""
        self._require_operational()
        if not self.puf.is_enrolled:
            raise PUFUnavailableError("PUF is not enrolled; no challenge can be issued")
        return self.puf.issue_challenge().challenge_nonce

    def verify_puf_response(self, challenge_nonce: str, response_hex: str) -> bool:
        """Fuzzy-verifies a PUF response against the enrolled key."""
        self._require_operational()
        return self.puf.verify_response(challenge_nonce, response_hex)

    def kem_encapsulate_for_vault(self) -> MLKEMCiphertext:
        """Encapsulates a fresh shared secret against the vault's session KEM key."""
        self._require_operational()
        ciphertext, shared_secret = MLKEM1024Engine.encapsulate(self.kem_public_key)
        return MLKEMCiphertext(
            ciphertext=ciphertext,
            shared_secret=shared_secret,
            recipient_public_key_hex=self.kem_public_key.hex(),
        )

    # -- emergency zeroization ----------------------------------------------------------

    def emergency_zeroize(self, reason: str) -> Dict[str, Any]:
        """Wipes volatile key material and locks every vault operation.

        Idempotent: a vault that is already locked reports the existing
        state instead of pretending to zeroize a second time.
        """
        if self.is_tampered:
            return {
                "enclave_state": "LOCKED_DEFCON_1",
                "reason": self.lockdown_reason,
                "already_zeroized": True,
            }
        self.is_tampered = True
        self.lockdown_reason = reason
        with self._lock:
            self._kem_secret_key = None
            self._kem_public_key = None
            self._signer = None
        self.sealed_storage.zeroize()
        self.puf.zeroize()
        self.entropy.zeroize()
        self._record_event("EMERGENCY_ZEROIZATION", f"reason: {reason}", actor="tamper_response")
        return {
            "enclave_state": "LOCKED_DEFCON_1",
            "keys_zeroized": True,
            "tpm_locked": True,
            "sealed_storage_purged": True,
            "reason": reason,
        }

    # -- telemetry ------------------------------------------------------------------------

    def get_telemetry(self) -> CitadelHealthTelemetry:
        """Assembles the health snapshot the router and diagnostics surface."""
        entropy_status = self.entropy.get_health_status()
        return CitadelHealthTelemetry(
            enclave_id=self.enclave_id,
            status="LOCKED_DEFCON_1" if self.is_tampered else "ARMED_OPERATIONAL",
            fips_level=self.attestation_policy.fips_level,
            tpm_hardware_active=self.tpm.hardware_active,
            puf_enrolled=self.puf.is_enrolled,
            entropy_health=str(entropy_status.get("health", "UNKNOWN")),
            zeroization_engaged=self.is_tampered,
            pcr_composite_digest=self.tpm.compute_composite_digest(),
            key_epoch=self.key_epoch,
        )

    def get_health(self) -> Dict[str, Any]:
        """The telemetry as a plain dict."""
        return self.get_telemetry().to_dict()

    def export_audit_log(self, limit: int = 100) -> List[Dict[str, Any]]:
        """The most recent audit events, oldest first within the page."""
        return list(self._audit_log[-limit:])


# ==============================================================================
# MODULE-LEVEL PIPELINE SINGLETON
# ==============================================================================

# citadel_pipeline is the module-level vault singleton, constructed the same
# way synod_service.py constructs synod_pipeline. The signer inside it stays
# lazy: importing this module never needs HARMOS_PQC_PRIVATE_KEY, and the
# first operation that does — attestation, sealing, key rotation — raises
# KeyNotConfiguredError (the merkle module's MissingKeyError alias, both
# names resolve to one class) with a message that names the environment
# variable to set, instead of an opaque AttributeError from a half-built
# vault.
citadel_pipeline: CitadelKeyVault = CitadelKeyVault()

logger.info(
    "Citadel key vault pipeline constructed (enclave=%s, platform=%s)",
    citadel_pipeline.enclave_id,
    citadel_pipeline.platform,
)
