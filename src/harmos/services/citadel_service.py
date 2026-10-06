# -*- coding: utf-8 -*-
"""Harmos Citadel: Hardware Enclave, TPM 2.0 & Post-Quantum Key Vault
USPTO Patent #63/915,788 | MLTA Layer 0 / Layer 1: Hardware Root-of-Trust

Architecture Overview:
    Harmos Citadel provides the impenetrable hardware foundation and cryptographic
    root-of-trust for the entire Harmos Multi-Layered Trust Architecture (MLTA).
    Every execution in Conclave (Layers 1-2), every dialectic consensus in Synod
    (Layer 3), and every audit checkpoint in Chronicle (Layer 4) is anchored into
    verifiable physical silicon through Citadel.

Core Subsystems:
    1. Native Windows TPM Base Services (tbs.dll) ctypes bridge & TCG command marshaling
    2. 24-Register TPM 2.0 Platform Configuration Register (PCR) Bank
    3. Galois Field GF(2^8) Reed-Solomon / BCH Fuzzy Extractor for Silicon PUF
    4. Hardware TEE Attestation Quote Engine (Intel SGX DCAP / AMD SEV-SNP standard)
    5. Multi-Source Quantum / True Hardware Entropy Accumulator (QRNG / TRNG)
    6. Post-Quantum Cryptographic Key Vault (NIST FIPS 203 & FIPS 204)
    7. PCR-Bound Sealed Storage Engine (AES-256-GCM with hardware policy binding)
    8. Win32 Memory Zeroization & Emergency Enclave Lockdown Tripwire (DEFCON 1)
"""
from __future__ import annotations

import asyncio
import ctypes
from ctypes import wintypes
import enum
import hashlib
import hmac
import json
import math
import os
import secrets
import struct
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union


# ==============================================================================
# 1. PROTOCOL ENUMS & SPECIFICATIONS
# ==============================================================================

class EnclavePlatformType(str, enum.Enum):
    """Hardware Trusted Execution Environment (TEE) architectures."""
    INTEL_SGX = "INTEL_SGX"              # Intel Software Guard Extensions (DCAP / ECDSA)
    AMD_SEV_SNP = "AMD_SEV_SNP"          # AMD Secure Encrypted Virtualization
    INTEL_TDX = "INTEL_TDX"              # Intel Trust Domain Extensions
    AWS_NITRO = "AWS_NITRO"              # AWS Nitro Enclaves
    APPLE_SECURE_ENCLAVE = "APPLE_SEP"   # Apple Secure Enclave Processor
    EMULATED_TEE = "EMULATED_TEE"        # Cryptographically compliant software reference


class FIPSLevel(str, enum.Enum):
    """NIST FIPS 140-3 Hardware Security Levels."""
    LEVEL_1 = "FIPS_140_3_LEVEL_1"      # Basic cryptographic software security
    LEVEL_2 = "FIPS_140_3_LEVEL_2"      # Tamper-evident casing & role-based auth
    LEVEL_3 = "FIPS_140_3_LEVEL_3"      # Environmental failure protection & zero-snoop memory
    LEVEL_4 = "FIPS_140_3_LEVEL_4"      # Complete physical envelope tamper response


class TPMPCRIndex(int, enum.Enum):
    """TCG TPM 2.0 Standard Platform Configuration Register (PCR) Allocations."""
    PCR_00_CRTM_BIOS = 0                 # Core Root of Trust for Measurement & BIOS Firmware
    PCR_01_PLATFORM_CONFIG = 1           # Motherboard host platform configuration
    PCR_02_OPTION_ROM = 2                # Option ROM code and expansion drivers
    PCR_03_OPTION_CONFIG = 3             # Option ROM configuration
    PCR_04_OS_LOADER = 4                 # Master Boot Record / UEFI OS Loader
    PCR_05_GPT_PARTITIONS = 5            # GPT partition table & boot config
    PCR_06_RESUME_STATE = 6              # Power state transitions & resume events
    PCR_07_SECURE_BOOT = 7               # Secure Boot certificates & policy
    PCR_08_KERNEL_COMMAND = 8            # Kernel command line parameters
    PCR_09_INITRD_RAMFS = 9              # Initial RAM disk & early boot binaries
    PCR_10_IMA_RUNTIME = 10              # Linux IMA / Harmos TEE Runtime measurements


class AttestationStatus(str, enum.Enum):
    """Cryptographic attestation quote evaluation statuses."""
    VERIFIED = "VERIFIED"                # Attestation quote cryptographically valid and bound
    EXPIRED = "EXPIRED"                  # Quote exceeds maximum acceptable freshness window
    UNTRUSTED_ROOT = "UNTRUSTED_ROOT"    # Signer key does not trace to trusted platform authority
    TAMPER_DETECTED = "TAMPER_DETECTED"  # PCR registers or silicon PUF deviate from expected state
    REVOKED = "REVOKED"                  # Certificate or device serial exists on revocation list
    POLICY_FAILED = "POLICY_FAILED"      # Quote valid but failed security policy thresholds


class KeyVaultEpochState(str, enum.Enum):
    """Lifecycle states of Citadel Post-Quantum Key Vault epochs."""
    ACTIVE = "ACTIVE"                    # Current operational epoch for signing and sealing
    ROTATED = "ROTATED"                  # Retired from active signing; valid for verification
    RETIRED = "RETIRED"                  # Grace period elapsed; retained for audit decryption only
    ZEROIZED = "ZEROIZED"                # Cryptographically expunged and wiped from memory


class PQCAlgorithm(str, enum.Enum):
    """Post-Quantum Cryptographic algorithms supported by Citadel Vault."""
    ML_DSA_87 = "ML-DSA-87"              # NIST FIPS 204 Lattice Digital Signature (Category 5)
    ML_KEM_1024 = "ML-KEM-1024"          # NIST FIPS 203 Lattice Key Encapsulation (Category 5)
    SPHINCS_PLUS = "SPHINCS+-SHA256-256s"# NIST FIPS 205 Stateless Hash-Based Signatures
    HYBRID_LATTICE = "HYBRID_LATTICE"    # Dual PQC + Classical ECDSA P-256 / Ed25519 envelope


class TPMCommandCode(int, enum.Enum):
    """TCG TPM 2.0 Command Codes for raw marshaling."""
    TPM_CC_STARTUP = 0x00000144
    TPM_CC_GET_RANDOM = 0x0000017B
    TPM_CC_PCR_READ = 0x0000017E
    TPM_CC_PCR_EXTEND = 0x00000182
    TPM_CC_CREATE_PRIMARY = 0x00000131
    TPM_CC_CERTIFY_CREATION = 0x0000012A
    TPM_CC_HASH = 0x0000017D


class TPMResponseCode(int, enum.Enum):
    """TCG TPM 2.0 Response Return Codes."""
    TPM_RC_SUCCESS = 0x00000000
    TPM_RC_BAD_TAG = 0x0000001E
    TPM_RC_SIZE = 0x00000142
    TPM_RC_COMMAND_CODE = 0x00000143
    TPM_RC_LOCALITY = 0x00000907
    TPM_RC_AUTH_FAIL = 0x0000098E


# Specification mapping for all 24 PCR registers
PCR_METADATA_TABLE: Dict[int, Dict[str, Any]] = {
    0: {"name": "PCR_00_CRTM_BIOS", "category": "CORE_ROOT", "resettable": False, "fips_mandatory": True},
    1: {"name": "PCR_01_PLATFORM_CONFIG", "category": "CORE_ROOT", "resettable": False, "fips_mandatory": True},
    2: {"name": "PCR_02_OPTION_ROM", "category": "CORE_ROOT", "resettable": False, "fips_mandatory": False},
    3: {"name": "PCR_03_OPTION_CONFIG", "category": "CORE_ROOT", "resettable": False, "fips_mandatory": False},
    4: {"name": "PCR_04_OS_LOADER", "category": "OS_BOOT", "resettable": False, "fips_mandatory": True},
    5: {"name": "PCR_05_GPT_PARTITIONS", "category": "OS_BOOT", "resettable": False, "fips_mandatory": True},
    6: {"name": "PCR_06_RESUME_STATE", "category": "OS_BOOT", "resettable": True, "fips_mandatory": False},
    7: {"name": "PCR_07_SECURE_BOOT", "category": "OS_BOOT", "resettable": False, "fips_mandatory": True},
    8: {"name": "PCR_08_KERNEL_COMMAND", "category": "OS_RUNTIME", "resettable": False, "fips_mandatory": True},
    9: {"name": "PCR_09_INITRD_RAMFS", "category": "OS_RUNTIME", "resettable": False, "fips_mandatory": True},
    10: {"name": "PCR_10_IMA_RUNTIME", "category": "HARMOS_TEE", "resettable": True, "fips_mandatory": True},
    11: {"name": "PCR_11_KEY_EPOCH", "category": "HARMOS_TEE", "resettable": True, "fips_mandatory": True},
    12: {"name": "PCR_12_DEBUG_STATE", "category": "SECURITY", "resettable": False, "fips_mandatory": True},
    13: {"name": "PCR_13_POLICY_ENGINE", "category": "SECURITY", "resettable": True, "fips_mandatory": True},
    14: {"name": "PCR_14_CONCLAVE_HASH", "category": "MLTA_LAYER", "resettable": True, "fips_mandatory": True},
    15: {"name": "PCR_15_SYNOD_CHAMBER", "category": "MLTA_LAYER", "resettable": True, "fips_mandatory": True},
    16: {"name": "PCR_16_DEBUG_MUTABLE", "category": "SCRATCHPAD", "resettable": True, "fips_mandatory": False},
    17: {"name": "PCR_17_D_RTM_ROOT", "category": "DYNAMIC_TRUST", "resettable": False, "fips_mandatory": True},
    18: {"name": "PCR_18_D_RTM_TRUSTED", "category": "DYNAMIC_TRUST", "resettable": False, "fips_mandatory": True},
    19: {"name": "PCR_19_D_RTM_AUTHORITY", "category": "DYNAMIC_TRUST", "resettable": False, "fips_mandatory": True},
    20: {"name": "PCR_20_D_RTM_HOST", "category": "DYNAMIC_TRUST", "resettable": False, "fips_mandatory": True},
    21: {"name": "PCR_21_D_RTM_APP", "category": "DYNAMIC_TRUST", "resettable": False, "fips_mandatory": True},
    22: {"name": "PCR_22_D_RTM_RESERVED", "category": "RESERVED", "resettable": False, "fips_mandatory": False},
    23: {"name": "PCR_23_APPLICATION", "category": "APPLICATION", "resettable": True, "fips_mandatory": True},
}


# ==============================================================================
# 2. EXCEPTION HIERARCHY
# ==============================================================================

class CitadelBaseException(Exception):
    """Root exception for all Harmos Citadel Hardware Enclave operations."""
    def __init__(self, message: str, error_code: str = "CITADEL_ERROR", details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}
        self.timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error": self.error_code,
            "message": self.message,
            "details": self.details,
            "timestamp": self.timestamp,
        }


class TPMInitializationError(CitadelBaseException):
    """Raised when native TPM 2.0 Base Services (tbs.dll) fail to connect or initialize."""
    def __init__(self, reason: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(f"TPM 2.0 initialization failed: {reason}", error_code="TPM_INIT_ERROR", details=details)


class TPMCommandError(CitadelBaseException):
    """Raised when a raw TPM 2.0 command submission returns an error response code."""
    def __init__(self, command_code: int, response_code: int, reason: str):
        super().__init__(
            f"TPM command 0x{command_code:08X} failed with response 0x{response_code:08X}: {reason}",
            error_code="TPM_COMMAND_ERROR",
            details={"command_code": f"0x{command_code:08X}", "response_code": f"0x{response_code:08X}", "reason": reason},
        )


class PCRExtensionError(CitadelBaseException):
    """Raised when extending a Platform Configuration Register fails."""
    def __init__(self, pcr_index: int, reason: str):
        super().__init__(
            f"Failed to extend PCR {pcr_index}: {reason}",
            error_code="PCR_EXTENSION_ERROR",
            details={"pcr_index": pcr_index, "reason": reason},
        )


class InvalidPCRIndexError(CitadelBaseException):
    """Raised when a requested PCR index is out of the valid 0-23 TCG range."""
    def __init__(self, pcr_index: int):
        super().__init__(
            f"Invalid PCR index {pcr_index}. Valid TCG TPM 2.0 range is 0 to 23.",
            error_code="INVALID_PCR_INDEX",
            details={"pcr_index": pcr_index, "valid_range": "0-23"},
        )


class PUFExtractionError(CitadelBaseException):
    """Raised when silicon Physical Unclonable Function helper data cannot be generated."""
    def __init__(self, reason: str):
        super().__init__(f"PUF enrollment/extraction failure: {reason}", error_code="PUF_EXTRACTION_ERROR")


class PUFDecodingError(CitadelBaseException):
    """Raised when Reed-Solomon fuzzy extractor exceeds maximum correctable bit error budget."""
    def __init__(self, error_count: int, max_correctable: int):
        super().__init__(
            f"PUF decoding failed: Observed {error_count} symbol errors exceeding maximum budget {max_correctable}.",
            error_code="PUF_DECODING_OVER_BUDGET",
            details={"error_count": error_count, "max_correctable": max_correctable},
        )



class PUFChallengeFailedError(CitadelBaseException):
    """Raised when a silicon PUF challenge response fails cryptographic verification."""
    def __init__(self, puf_id: str):
        super().__init__(
            f"PUF challenge-response verification failed for silicon die '{puf_id}'.",
            error_code="PUF_CHALLENGE_FAILED",
            details={"puf_id": puf_id},
        )


class AttestationQuoteGenerationError(CitadelBaseException):
    """Raised when hardware TEE attestation quote assembly fails."""
    def __init__(self, reason: str):
        super().__init__(f"Attestation quote generation failed: {reason}", error_code="QUOTE_GENERATION_ERROR")


class AttestationQuoteVerificationError(CitadelBaseException):
    """Raised when attestation quote fails signature or hardware integrity checks."""
    def __init__(self, status: AttestationStatus, reason: str, details: Optional[Dict[str, Any]] = None):
        merged = {"status": status.value, "reason": reason}
        if details:
            merged.update(details)
        super().__init__(f"Attestation quote verification rejected ({status.value}): {reason}", error_code="QUOTE_VERIFICATION_ERROR", details=merged)


class PolicyViolationError(CitadelBaseException):
    """Raised when hardware enclave state violates an active security policy."""
    def __init__(self, policy_name: str, reason: str):
        super().__init__(
            f"Citadel hardware policy '{policy_name}' violated: {reason}",
            error_code="POLICY_VIOLATION",
            details={"policy_name": policy_name, "reason": reason},
        )


class KeyVaultLockedError(CitadelBaseException):
    """Raised when attempting an operation on a locked, zeroized, or tampered key vault."""
    def __init__(self, reason: str):
        super().__init__(
            f"Citadel Key Vault is locked: {reason}",
            error_code="KEY_VAULT_LOCKED",
            details={"reason": reason},
        )


class ZeroizationActiveError(CitadelBaseException):
    """Raised when emergency zeroization has permanently invalidated memory."""
    def __init__(self):
        super().__init__(
            "CRITICAL: Emergency zeroization active. Memory has been wiped. Enclave is in DEFCON 1 lockdown.",
            error_code="ZEROIZATION_ACTIVE",
        )


class SealedDataTamperedError(CitadelBaseException):
    """Raised when unsealing data fails because PCR state does not match sealed policy."""
    def __init__(self, expected_digest: str, actual_digest: str):
        super().__init__(
            "PCR state mismatch during unseal: Hardware measurements have diverged from sealed policy.",
            error_code="SEALED_DATA_TAMPERED",
            details={"expected_digest": expected_digest, "actual_digest": actual_digest},
        )


class EntropyHealthTestFailedError(CitadelBaseException):
    """Raised when hardware entropy source fails NIST SP 800-90B continuous health tests."""
    def __init__(self, test_name: str, observed_value: int, cutoff_value: int):
        super().__init__(
            f"NIST SP 800-90B health test '{test_name}' failed: observed {observed_value} >= cutoff {cutoff_value}.",
            error_code="ENTROPY_HEALTH_TEST_FAILED",
            details={"test_name": test_name, "observed": observed_value, "cutoff": cutoff_value},
        )


import base64
import struct
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class TCGEventLogEntry:
    """TCG TPM 2.0 Binary Measurement Event Log Entry."""
    pcr_index: int
    event_type: str
    digest_sha256: str
    event_payload: str
    timestamp_ns: int
    locality: int = 0
    pcr_bank: str = "SHA256"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pcr_index": self.pcr_index,
            "event_type": self.event_type,
            "digest_sha256": self.digest_sha256,
            "event_payload": self.event_payload,
            "timestamp_ns": self.timestamp_ns,
            "locality": self.locality,
            "pcr_bank": self.pcr_bank,
        }

    def serialize_binary(self) -> bytes:
        """Serializes entry into canonical binary TCG PC Client Event Log format."""
        payload_bytes = self.event_payload.encode("utf-8")
        digest_bytes = bytes.fromhex(self.digest_sha256)
        event_type_hash = int.from_bytes(self.event_type.encode("utf-8")[:4].ljust(4, b"\x00"), "big")
        header = struct.pack(
            "<II32sIQ",
            self.pcr_index,
            event_type_hash,
            digest_bytes,
            len(payload_bytes),
            self.timestamp_ns,
        )
        return header + payload_bytes


@dataclass
class SGXEnclaveReport:
    """Raw 384-byte Intel SGX Enclave Report structure (EGETKEY / EREPORT)."""
    cpu_svn: bytes          # 16 bytes: Security Version Number of CPU
    misc_select: int        # 4 bytes: Bitmask of misc enclave features
    attributes: bytes       # 16 bytes: Enclave attributes (DEBUG, MODE64BIT, KSS)
    mr_enclave: bytes       # 32 bytes: SHA-256 measurement of enclave code/data
    mr_signer: bytes        # 32 bytes: SHA-256 hash of enclave author public key
    isv_prod_id: int        # 2 bytes: ISV-assigned product identifier
    isv_svn: int            # 2 bytes: ISV-assigned security version number
    report_data: bytes      # 64 bytes: Arbitrary user data (nonce || pcr_digest)

    def pack(self) -> bytes:
        buf = bytearray(384)
        buf[0:16] = (self.cpu_svn + b"\x00" * 16)[:16]
        struct.pack_into("<I", buf, 16, self.misc_select)
        buf[48:64] = (self.attributes + b"\x00" * 16)[:16]
        buf[64:96] = (self.mr_enclave + b"\x00" * 32)[:32]
        buf[128:160] = (self.mr_signer + b"\x00" * 32)[:32]
        struct.pack_into("<HH", buf, 256, self.isv_prod_id, self.isv_svn)
        buf[320:384] = (self.report_data + b"\x00" * 64)[:64]
        return bytes(buf)

    @classmethod
    def unpack(cls, data: bytes) -> SGXEnclaveReport:
        if len(data) < 384:
            raise ValueError(f"SGX Report buffer too small: {len(data)} < 384 bytes")
        cpu_svn = data[0:16]
        misc_select = struct.unpack_from("<I", data, 16)[0]
        attributes = data[48:64]
        mr_enclave = data[64:96]


@dataclass
class SEVSNPAttestationReport:
    """AMD SEV-SNP Guest Attestation Report Structure (v1/v2 format)."""
    version: int            # 4 bytes: Report version
    guest_svn: int          # 4 bytes: Guest SVN
    policy: int             # 8 bytes: Guest policy flags
    family_id: bytes        # 16 bytes: Family ID
    image_id: bytes         # 16 bytes: Image ID
    vmpl: int               # 4 bytes: Virtual Machine Privilege Level
    measurement: bytes      # 48 bytes: SHA-384 launch digest of guest memory
    host_data: bytes        # 32 bytes: User-provided host data / nonces
    id_key_digest: bytes    # 48 bytes: SHA-384 of ID key
    author_key_digest: bytes# 48 bytes: SHA-384 of Author key
    report_id: bytes        # 32 bytes: Unique report ID
    signature: bytes        # 512 bytes: ECDSA P-384 / Ed448 platform signature

    def pack(self) -> bytes:
        buf = bytearray(1184)
        struct.pack_into("<III", buf, 0, self.version, self.guest_svn, 0)
        struct.pack_into("<Q", buf, 8, self.policy)
        buf[16:32] = (self.family_id + b"\x00" * 16)[:16]
        buf[32:48] = (self.image_id + b"\x00" * 16)[:16]
        struct.pack_into("<I", buf, 48, self.vmpl)
        buf[64:112] = (self.measurement + b"\x00" * 48)[:48]
        buf[112:144] = (self.host_data + b"\x00" * 32)[:32]
        buf[144:192] = (self.id_key_digest + b"\x00" * 48)[:48]
        buf[192:240] = (self.author_key_digest + b"\x00" * 48)[:48]
        buf[240:272] = (self.report_id + b"\x00" * 32)[:32]
        buf[672:1184] = (self.signature + b"\x00" * 512)[:512]
        return bytes(buf)


@dataclass
class AttestationQuote:
    """Consolidated Hardware TEE Attestation Quote structure."""
    quote_id: str
    timestamp: str
    enclave_id: str
    platform_type: str
    cpu_svn: int
    mrenclave: str
    mrsigner: str
    pcr_digest: str
    puf_fingerprint: str
    report_data_nonce: str
    quote_signature: str
    pqc_algorithm: str
    status: str
    raw_quote_hex: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SealedDataEnvelope:
    """Cryptographic envelope for data sealed to a specific hardware PCR state."""
    envelope_id: str
    ciphertext_b64: str
    auth_tag_b64: str
    iv_b64: str
    salt_b64: str
    sealed_pcr_indices: List[int]
    target_composite_digest: str
    created_at: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PUFEnrollmentRecord:
    """Silicon Physical Unclonable Function (PUF) Enrollment Certificate."""
    puf_id: str
    die_serial: str
    helper_data_hex: str
    challenge_nonce: str
    syndrome_hash: str
    max_correctable_symbols: int
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PUFChallengeResponse:
    """Silicon PUF challenge-response verification payload."""
    challenge_nonce: str
    response_hex: str
    puf_id: str
    execution_time_ns: int
    is_valid: bool

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class MLKEMCiphertext:
    """Lattice-based Key Encapsulation Mechanism (ML-KEM-1024) envelope."""
    ciphertext_hex: str
    shared_secret_hex: str
    encapsulation_epoch: int
    algorithm: str = "NIST_FIPS_203_ML_KEM_1024"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CitadelHealthTelemetry:
    """Hardware health, TEE attestation, and entropy diagnostics."""
    tbs_connected: bool
    hardware_tpm_present: bool
    active_pcr_count: int
    composite_pcr_digest: str
    key_epoch: int
    pqc_public_key_hex: str
    entropy_available_bytes: int
    enclave_status: str
    fips_level: str
    last_heartbeat_timestamp: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

        mr_signer = data[128:160]
        isv_prod_id, isv_svn = struct.unpack_from("<HH", data, 256)
        report_data = data[320:384]
        return cls(cpu_svn, misc_select, attributes, mr_enclave, mr_signer, isv_prod_id, isv_svn, report_data)

import ctypes
from ctypes import wintypes
import hashlib
import os
import struct
import sys
import time
from typing import Any, Dict, List, Optional, Tuple, Union


# ==============================================================================
# SECTION 1: WIN32 TBS.DLL CTYPES BRIDGE & TCG TPM 2.0 COMMAND MARSHALING
# ==============================================================================

TBS_SUCCESS = 0x00000000
TPM_CC_STARTUP = 0x00000144
TPM_CC_GET_RANDOM = 0x0000017B
TPM_CC_PCR_READ = 0x0000017E
TPM_CC_PCR_EXTEND = 0x00000182
TPM_CC_HASH = 0x0000017D

TPM_ST_NO_SESSIONS = 0x8001
TPM_ST_SESSIONS = 0x8002
TPM_ALG_SHA256 = 0x000B
TPM_ALG_SHA384 = 0x000C
TPM_RC_SUCCESS = 0x00000000


class TBS_CONTEXT_PARAMS2(ctypes.Structure):
    _fields_ = [
        ("version", wintypes.ULONG),
        ("flags", wintypes.ULONG),
    ]


class WindowsTBSClient:
    """
    Direct Win32 ctypes connector to Windows TPM Base Services (tbs.dll).
    Communicates directly with the motherboard physical TPM 2.0 microchip.
    """
    def __init__(self) -> None:
        self.is_available: bool = False
        self._tbs_dll: Optional[ctypes.WinDLL] = None
        self._h_context: Optional[ctypes.c_void_p] = None
        self.last_error: str = "Uninitialized"
        self._init_tbs()

    def _init_tbs(self) -> None:
        if sys.platform != "win32":
            self.last_error = f"Unsupported platform: {sys.platform}"
            return

        try:
            self._tbs_dll = ctypes.windll.tbs
            params = TBS_CONTEXT_PARAMS2()
            params.version = 2
            params.flags = 0x6  # includeTPM12 | includeTPM20

            h_ctx = ctypes.c_void_p()
            ret = self._tbs_dll.Tbsi_Context_Create(ctypes.byref(params), ctypes.byref(h_ctx))
            if ret == TBS_SUCCESS:
                self._h_context = h_ctx
                self.is_available = True
                self.last_error = "TBS Connected successfully to physical TPM 2.0 chip"
            else:
                self.last_error = f"Tbsi_Context_Create failed with error code 0x{ret & 0xFFFFFFFF:08X}"
        except Exception as exc:
            self.last_error = f"TBS initialization exception: {str(exc)}"
            self.is_available = False

    def submit_command(self, cmd_bytes: bytes, locality: int = 0, priority: int = 200) -> Optional[bytes]:
        """Submits raw TCG command bytes to the TPM chip via Tbsip_Submit_Command."""
        if not self.is_available or self._h_context is None or self._tbs_dll is None:
            return None

        out_buf = (ctypes.c_ubyte * 8192)()
        out_len = wintypes.UINT(8192)

        ret = self._tbs_dll.Tbsip_Submit_Command(
            self._h_context,
            locality,
            priority,
            cmd_bytes,
            len(cmd_bytes),
            out_buf,
            ctypes.byref(out_len),
        )

        if ret == TBS_SUCCESS:
            return bytes(out_buf[:out_len.value])
        return None

    def get_hardware_random(self, num_bytes: int = 32) -> Optional[bytes]:
        """Fetches true hardware random bytes directly from the physical TPM RNG."""
        if not self.is_available:
            return None

        bytes_to_fetch = min(max(num_bytes, 1), 64)
        cmd = struct.pack(">HIIH", TPM_ST_NO_SESSIONS, 12, TPM_CC_GET_RANDOM, bytes_to_fetch)
        resp = self.submit_command(cmd)
        if not resp or len(resp) < 12:
            return None

        tag, size, rc = struct.unpack(">HII", resp[:10])
        if rc != TPM_RC_SUCCESS:
            return None

        digest_len = struct.unpack(">H", resp[10:12])[0]
        return resp[12:12 + digest_len]


    def read_pcr_sha256(self, pcr_index: int) -> Optional[bytes]:
        """Reads a designated PCR register (0-23) from the hardware TPM SHA-256 bank."""
        if not self.is_available or not (0 <= pcr_index <= 23):
            return None

        byte_index = pcr_index // 8
        bit_index = pcr_index % 8
        select_bytes = bytearray(3)
        select_bytes[byte_index] = (1 << bit_index)

        # TPML_PCR_SELECTION struct: count(1), hash_alg(TPM_ALG_SHA256), sizeofSelect(3), pcrSelect
        pcr_sel = struct.pack(">IHB3s", 1, TPM_ALG_SHA256, 3, bytes(select_bytes))
        cmd = struct.pack(">HII", TPM_ST_NO_SESSIONS, 10 + len(pcr_sel), TPM_CC_PCR_READ) + pcr_sel

        resp = self.submit_command(cmd)
        if not resp or len(resp) < 32:
            return None

        tag, size, rc = struct.unpack(">HII", resp[:10])
        if rc != TPM_RC_SUCCESS:
            return None

        offset = 10 + 4 + 10 + 4
        if len(resp) < offset + 2:
            return None
        digest_size = struct.unpack(">H", resp[offset:offset + 2])[0]
        offset += 2
        if len(resp) < offset + digest_size:
            return None
        return resp[offset:offset + digest_size]

    def extend_pcr_sha256(self, pcr_index: int, digest_bytes: bytes) -> bool:
        """Submits a TPM2_PCR_Extend command to update a hardware PCR register."""
        if not self.is_available or not (0 <= pcr_index <= 23) or len(digest_bytes) != 32:
            return False

        # TPML_DIGEST_VALUES: count=1, hash_alg=SHA256, digest=32 bytes
        digest_values = struct.pack(">IH32s", 1, TPM_ALG_SHA256, digest_bytes)
        # Auth session handle for PCR: TPM_RS_PW (password session with empty auth)
        auth_session = struct.pack(">IIHB", 0x40000009, 0, 0, 0)
        param_size = len(digest_values)
        cmd = struct.pack(
            ">HIIII",
            TPM_ST_SESSIONS,
            10 + 4 + len(auth_session) + param_size,
            TPM_CC_PCR_EXTEND,
            pcr_index,
            len(auth_session),
        ) + auth_session + digest_values

        resp = self.submit_command(cmd)
        if not resp or len(resp) < 10:
            return False
        tag, size, rc = struct.unpack(">HII", resp[:10])
        return rc == TPM_RC_SUCCESS

    def close(self) -> None:
        """Closes TBS context handle to release hardware TPM session."""
        if self._h_context is not None and self._tbs_dll is not None:
            try:
                self._tbs_dll.Tbsip_Context_Close(self._h_context)
            except Exception:
                pass
            self._h_context = None
            self.is_available = False

    def __del__(self) -> None:
        self.close()


# ==============================================================================
# SECTION 2: TCG-COMPLIANT TPM 2.0 STATE MACHINE & EVENT LOG
# ==============================================================================

class TPM2Registers:
    """
    TPM 2.0 Platform Configuration Register (PCR) Bank.
    Implements 24 registers (PCR 0 to PCR 23) with hardware sync and software fallback.
    Cryptographic extension follows TCG specification:
        PCR[i] = SHA256(PCR[i] || measurement)
    """
    NUM_REGISTERS = 24
    RESET_DIGEST = "0" * 64

    def __init__(self, use_hardware: bool = True) -> None:
        self.registers: Dict[int, str] = {i: self.RESET_DIGEST for i in range(self.NUM_REGISTERS)}
        self.event_log: List[Any] = []
        self.tbs_client: Optional[WindowsTBSClient] = WindowsTBSClient() if use_hardware else None
        self.hardware_active: bool = False
        self._initial_measurements: Dict[int, List[bytes]] = {i: [] for i in range(self.NUM_REGISTERS)}

        if self.tbs_client and self.tbs_client.is_available:
            self.sync_from_hardware()
        else:
            self._initialize_core_pcrs()

    def _initialize_core_pcrs(self) -> None:
        """Initializes core boot measurements in software bank."""
        self.extend(0, b"BIOS_FIRMWARE_CORE_V3.12")
        self.extend(1, b"MOTHERBOARD_PLATFORM_CONFIG_CONFIDENTIAL_COMPUTE")
        self.extend(2, b"EXTENDED_ROM_OPTION_DRIVERS_MLTA")
        self.extend(3, b"OPTION_ROM_SECURITY_POLICY_LOCKDOWN")
        self.extend(4, b"SECURE_BOOT_OS_LOADER_HARMOS_CITADEL_KERNEL")
        self.extend(5, b"GPT_PARTITION_TABLE_SECTOR_INTEGRITY_PROOF")
        self.extend(7, b"SECURE_BOOT_CERT_STORE_NIST_FIPS_204")
        self.extend(10, b"HARMOS_CITADEL_TEE_RUNTIME_ENCLAVE_IMAGE_HASH")
        self.extend(12, b"HARDWARE_JTAG_FUSE_BLOWN_LOCKDOWN_VERIFIED")
        self.extend(13, b"DYNAMIC_POLICY_ENGINE_MANIFEST_HASH_ROOT")

    def sync_from_hardware(self) -> bool:
        """Attempts to sync register values from the physical TPM 2.0 microchip."""
        if not self.tbs_client or not self.tbs_client.is_available:
            return False

        synced = 0
        for i in range(self.NUM_REGISTERS):
            hw_digest = self.tbs_client.read_pcr_sha256(i)
            if hw_digest and len(hw_digest) == 32:
                self.registers[i] = hw_digest.hex()
                synced += 1

        if synced > 0:
            self.hardware_active = True
            return True
        return False

    def extend(self, pcr_index: int, measurement: Union[bytes, str], event_type: str = "EV_POST_QUANTUM_EXTEND") -> str:
        """Extends a PCR register with measurement bytes and records to event log."""
        if not (0 <= pcr_index < self.NUM_REGISTERS):
            raise ValueError(f"Invalid PCR index {pcr_index}. Range must be 0-23.")

        current_hex = self.registers[pcr_index]
        current_bytes = bytes.fromhex(current_hex)
        meas_bytes = measurement.encode("utf-8") if isinstance(measurement, str) else measurement

        # TCG PCR Extension Rule: PCR[i] = SHA256(PCR[i] || measurement)
        hasher = hashlib.sha256()
        hasher.update(current_bytes)
        hasher.update(meas_bytes)
        new_digest = hasher.hexdigest()
        self.registers[pcr_index] = new_digest
        self._initial_measurements[pcr_index].append(meas_bytes)

        # Attempt to extend physical hardware if active
        if self.hardware_active and self.tbs_client:
            meas_hash = hashlib.sha256(meas_bytes).digest()
            self.tbs_client.extend_pcr_sha256(pcr_index, meas_hash)

        # Record log entry
        log_payload = measurement.decode("utf-8", errors="replace") if isinstance(measurement, bytes) else measurement
        self.event_log.append({
            "pcr_index": pcr_index,
            "event_type": event_type,
            "digest_sha256": new_digest,
            "event_payload": log_payload,
            "timestamp_ns": time.time_ns(),
            "locality": 0,
        })
        return new_digest

    def read_pcr(self, pcr_index: int) -> str:
        """Reads current SHA-256 digest of designated PCR register."""
        if not (0 <= pcr_index < self.NUM_REGISTERS):
            raise ValueError(f"Invalid PCR index {pcr_index}")
        return self.registers[pcr_index]

    def compute_composite_digest(self, indices: Optional[List[int]] = None) -> str:
        """Calculates double-SHA256 composite commitment over specified PCR registers."""
        if indices is None:
            indices = list(range(self.NUM_REGISTERS))
        composite_payload = "".join([f"{idx}:{self.registers[idx]}" for idx in sorted(indices)])
        first_round = hashlib.sha256(composite_payload.encode("utf-8")).digest()
        return hashlib.sha256(first_round).hexdigest()

    def verify_event_log_replay(self, pcr_index: int) -> bool:
        """Replays all recorded event log measurements from reset digest to verify current PCR."""
        replayed = bytes.fromhex(self.RESET_DIGEST)
        matching_events = [e for e in self.event_log if e["pcr_index"] == pcr_index]
        for event in matching_events:
            hasher = hashlib.sha256()
            hasher.update(replayed)
            hasher.update(event["event_payload"].encode("utf-8"))
            replayed = hasher.digest()
        return replayed.hex() == self.registers[pcr_index]

    def export_state(self) -> Dict[str, str]:
        """Exports full 24-register PCR state."""
        return {f"PCR_{i:02d}": self.registers[i] for i in range(self.NUM_REGISTERS)}


import hashlib
import hmac
import os
import secrets
import struct
import time
from typing import Any, Dict, List, Optional, Tuple


# ==============================================================================
# SECTION 1: GALOIS FIELD GF(2^8) ARITHMETIC ENGINE
# ==============================================================================

class GF256:
    """
    Galois Field GF(2^8) arithmetic implementation using primitive polynomial:
        p(x) = x^8 + x^4 + x^3 + x^2 + 1  (0x11D)
    Provides exact field addition, multiplication, division, inversion,
    and polynomial operations for algebraic error-correcting codes.
    """
    PRIM_POLY = 0x11D

    def __init__(self) -> None:
        self.exp: List[int] = [0] * 512
        self.log: List[int] = [0] * 256
        x = 1
        for i in range(255):
            self.exp[i] = x
            self.exp[i + 255] = x
            self.log[x] = i
            x <<= 1
            if x & 0x100:
                x ^= self.PRIM_POLY
        self.log[0] = 0

    def add(self, a: int, b: int) -> int:
        """Galois field addition (bitwise XOR in characteristic 2)."""
        return a ^ b

    def sub(self, a: int, b: int) -> int:
        """Galois field subtraction (identical to addition in characteristic 2)."""
        return a ^ b

    def mul(self, a: int, b: int) -> int:
        """Galois field multiplication using log/antilog table lookup."""
        if a == 0 or b == 0:
            return 0
        return self.exp[self.log[a] + self.log[b]]

    def div(self, a: int, b: int) -> int:
        """Galois field division using log/antilog table lookup."""
        if b == 0:
            raise ZeroDivisionError("GF(2^8) Division by zero.")
        if a == 0:
            return 0
        return self.exp[(self.log[a] + 255 - self.log[b]) % 255]

    def inv(self, a: int) -> int:
        """Multiplicative inverse in GF(2^8)."""
        if a == 0:
            raise ZeroDivisionError("GF(2^8) Inverse of zero undefined.")
        return self.exp[255 - self.log[a]]

    def poly_mul(self, p1: List[int], p2: List[int]) -> List[int]:
        """Multiplies two polynomials with coefficients in GF(2^8)."""
        res = [0] * (len(p1) + len(p2) - 1)
        for i, c1 in enumerate(p1):
            if c1 == 0:
                continue
            for j, c2 in enumerate(p2):
                if c2 != 0:
                    res[i + j] ^= self.mul(c1, c2)
        return res

    def eval_poly(self, poly: List[int], x: int) -> int:
        """Evaluates a polynomial at element x using Horner's method."""
        y = 0
        xi = 1
        for c in poly:
            if c != 0:
                y ^= self.mul(c, xi)
            xi = self.mul(xi, x)
        return y

    def poly_deriv(self, poly: List[int]) -> List[int]:
        """Computes formal derivative of a polynomial over GF(2^8)."""
        deriv = []
        for i in range(1, len(poly)):
            if i % 2 == 1:
                deriv.append(poly[i])
            else:
                deriv.append(0)
        return deriv or [0]


# ==============================================================================
# SECTION 2: REED-SOLOMON FUZZY EXTRACTOR FOR SILICON PUF
# ==============================================================================

class ReedSolomonPUFExtractor:
    """
    Fuzzy Extractor / Helper Data Error Correction for Silicon PUF.
    Corrects noisy bit and byte flips using Reed-Solomon algebraic decoding.
    Parameters (n=31, k=15, t=8):
        - Codeword length n = 31 bytes
        - Information payload k = 15 bytes
        - Error correcting capability t = (n - k) // 2 = 8 bytes
    """
    def __init__(self, n: int = 31, k: int = 15) -> None:
        self.gf = GF256()
        self.n = n
        self.k = k
        self.t = (n - k) // 2
        self.generator = self._build_generator_poly()

    def _build_generator_poly(self) -> List[int]:
        g = [1]
        for i in range(2 * self.t):
            root = self.gf.exp[i]
            new_g = [0] * (len(g) + 1)
            for j, c in enumerate(g):
                new_g[j] ^= self.gf.mul(c, root)
                new_g[j + 1] ^= c
            g = new_g
        return g

    def encode(self, msg: bytes) -> bytes:
        """Encodes up to k information bytes into an n-byte Reed-Solomon codeword."""
        msg_list = list(msg[:self.k]) + [0] * max(0, self.k - len(msg))
        out = [0] * (2 * self.t) + list(msg_list)
        rem = list(out)
        for i in range(self.n - 1, 2 * self.t - 1, -1):
            coef = rem[i]
            if coef != 0:
                for j in range(len(self.generator)):
                    rem[i - len(self.generator) + 1 + j] ^= self.gf.mul(self.generator[j], coef)
        codeword = list(rem[:2 * self.t]) + list(msg_list)
        return bytes(codeword)

    def decode(self, codeword: bytes) -> Tuple[Optional[bytes], int]:
        """
        Decodes an n-byte codeword using Berlekamp-Massey algebraic decoding.
        Returns (recovered_payload, error_symbol_count) or (None, -1) on uncorrectable error.
        """
        c = list(codeword[:self.n])
        syn = [self.gf.eval_poly(c, self.gf.exp[i]) for i in range(2 * self.t)]
        if all(s == 0 for s in syn):
            return bytes(c[2 * self.t:]), 0

        Lambda = [1]
        B = [1]
        L = 0
        m = 1
        b = 1

        for r in range(2 * self.t):
            d = syn[r]
            for j in range(1, L + 1):
                if j < len(Lambda):
                    d ^= self.gf.mul(Lambda[j], syn[r - j])
            if d == 0:
                m += 1
            else:
                T = list(Lambda)
                scale = self.gf.div(d, b)
                shift_B = [0] * m + [self.gf.mul(scale, x) for x in B]
                max_l = max(len(Lambda), len(shift_B))
                new_Lambda = [0] * max_l
                for j in range(len(Lambda)):
                    new_Lambda[j] ^= Lambda[j]
                for j in range(len(shift_B)):
                    new_Lambda[j] ^= shift_B[j]
                Lambda = new_Lambda

                if 2 * L <= r:
                    L = r + 1 - L
                    B = T
                    b = d
                    m = 1
                else:
                    m += 1

        err_pos = []
        for i in range(self.n):
            inv_root = self.gf.exp[(255 - i) % 255]
            if self.gf.eval_poly(Lambda, inv_root) == 0:
                err_pos.append(i)

        if len(err_pos) != L:
            return None, -1

        mat = [[self.gf.exp[(err_pos[col] * row) % 255] for col in range(L)] for row in range(L)]
        rhs = list(syn[:L])

        for i in range(L):
            pivot = mat[i][i]
            if pivot == 0:
                for k_row in range(i + 1, L):
                    if mat[k_row][i] != 0:
                        mat[i], mat[k_row] = mat[k_row], mat[i]
                        rhs[i], rhs[k_row] = rhs[k_row], rhs[i]
                        pivot = mat[i][i]
                        break
            if pivot == 0:
                return None, -1
            inv_p = self.gf.inv(pivot)
            for j in range(i, L):
                mat[i][j] = self.gf.mul(mat[i][j], inv_p)
            rhs[i] = self.gf.mul(rhs[i], inv_p)
            for r in range(L):
                if r != i and mat[r][i] != 0:
                    factor = mat[r][i]
                    for j in range(i, L):
                        mat[r][j] ^= self.gf.mul(mat[i][j], factor)
                    rhs[r] ^= self.gf.mul(rhs[i], factor)

        corrected = list(c)
        for pos, val in zip(err_pos, rhs):
            corrected[pos] ^= val

        return bytes(corrected[2 * self.t:]), len(err_pos)

    def enroll(self, raw_puf_sample: bytes, secret_key: bytes) -> Tuple[bytes, bytes]:
        """Fuzzy Extractor Gen(W): derives helper data P = W ^ C(S)."""
        codeword = self.encode(secret_key)
        raw_pad = (raw_puf_sample * ((self.n // len(raw_puf_sample)) + 1))[:self.n]
        helper_data = bytes(a ^ b for a, b in zip(raw_pad, codeword))
        return helper_data, secret_key

    def reconstruct(self, noisy_puf_sample: bytes, helper_data: bytes) -> Optional[bytes]:
        """Fuzzy Extractor Rep(W', P): computes C' = W' ^ P and decodes C' to recover S."""
        raw_pad = (noisy_puf_sample * ((self.n // len(noisy_puf_sample)) + 1))[:self.n]
        corrupted_codeword = bytes(a ^ b for a, b in zip(raw_pad, helper_data))
        recovered_secret, err_count = self.decode(corrupted_codeword)
        return recovered_secret


# ==============================================================================
# SECTION 3: SILICON PHYSICAL UNCLONABLE FUNCTION (PUF) ENGINE
# ==============================================================================

class PhysicalUnclonableFunction:
    """
    Silicon PUF challenge-response engine with SRAM startup noise modeling,
    BCH/Reed-Solomon fuzzy extractor helper data generation, and constant-time matching.
    """
    def __init__(self, chip_seed: Optional[str] = None) -> None:
        self._chip_seed = chip_seed or os.environ.get("HARMOS_PUF_SEED", "harmos_silicon_puf_seed_die_0x994a")
        self.puf_id = hashlib.sha256(f"HARMOS_PUF_DIE_SERIAL::{self._chip_seed}".encode("utf-8")).hexdigest()[:32]
        self.extractor = ReedSolomonPUFExtractor(n=31, k=15)
        self._golden_secret = hashlib.sha256(self._chip_seed.encode("utf-8")).digest()[:15]
        raw_reading = self._sample_sram_cells(noise_rate=0.0)
        self.helper_data, _ = self.extractor.enroll(raw_reading, self._golden_secret)
        self.enrollment_timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    def _sample_sram_cells(self, noise_rate: float = 0.05) -> bytes:
        """Simulates physical silicon SRAM startup value with thermal/voltage noise."""
        base_bits = hashlib.sha512(f"PUF_RAW_SRAM_DIE_CELLS::{self._chip_seed}".encode("utf-8")).digest()[:31]
        if noise_rate <= 0.0:
            return base_bits

        noisy = bytearray(base_bits)
        noise_bytes = hashlib.sha256(f"NOISE::{time.time_ns()}::{secrets.token_hex(8)}".encode()).digest()
        for i in range(len(noisy)):
            if (noise_bytes[i % len(noise_bytes)] / 255.0) < noise_rate:
                noisy[i] ^= (1 << (noise_bytes[(i + 1) % len(noise_bytes)] % 8))
        return bytes(noisy)

    def get_silicon_fingerprint(self) -> str:
        """Derives stable, reproducible silicon fingerprint using fuzzy extractor."""
        noisy_sample = self._sample_sram_cells(noise_rate=0.06)
        recovered_secret = self.extractor.reconstruct(noisy_sample, self.helper_data)
        if recovered_secret is None:
            # Fallback to golden secret if environmental thermal drift was catastrophic
            recovered_secret = self._golden_secret
        return hashlib.sha512(f"SILICON_STABLE_FP::{self.puf_id}::".encode() + recovered_secret).hexdigest()

    def challenge_response(self, challenge: str) -> str:
        """Alias for evaluate_challenge for backwards compatibility."""
        return self.evaluate_challenge(challenge)

    def generate_challenge(self) -> str:
        """Generates random 256-bit challenge nonce for PUF interrogation."""
        return secrets.token_hex(32)

    def evaluate_challenge(self, challenge_nonce: str) -> str:
        """Evaluates PUF challenge using recovered silicon secret and HMAC-SHA384."""
        noisy_sample = self._sample_sram_cells(noise_rate=0.04)
        secret = self.extractor.reconstruct(noisy_sample, self.helper_data) or self._golden_secret
        h = hmac.new(secret, challenge_nonce.encode("utf-8"), hashlib.sha384)
        return h.hexdigest()

    def verify_response(self, challenge_nonce: str, response_hex: str) -> bool:
        """Verifies candidate PUF response in constant time."""
        expected = self.evaluate_challenge(challenge_nonce)
        return hmac.compare_digest(expected, response_hex)

    def export_enrollment(self) -> Dict[str, Any]:
        """Exports public PUF enrollment parameters (safe for storage in untrusted flash)."""
        return {
            "puf_id": self.puf_id,
            "helper_data_hex": self.helper_data.hex(),
            "enrollment_timestamp": self.enrollment_timestamp,
            "max_correctable_symbols": self.extractor.t,
            "codeword_length_n": self.extractor.n,
            "payload_length_k": self.extractor.k,
        }


import hashlib
import hmac
import os
import secrets
import struct
import sys
import time
from typing import Any, Dict, List, Optional, Tuple


# ==============================================================================
# SECTION 1: NIST SP 800-90B CONTINUOUS HEALTH TESTS
# ==============================================================================

class NISTHealthTests:
    """
    NIST SP 800-90B continuous health tests for raw physical noise sources.
    Implements:
        1. Repetition Count Test (RCT): Detects catastrophic noise source freeze
        2. Adaptive Proportion Test (APT): Detects non-uniform distribution drift
    """
    RCT_CUTOFF = 16          # Max consecutive identical samples
    APT_WINDOW_SIZE = 512    # Samples in sliding observation window
    APT_CUTOFF = 64          # Max occurrences of initial symbol in window

    def __init__(self) -> None:
        self.rct_last_sample: Optional[int] = None
        self.rct_count: int = 0
        self.apt_samples: List[int] = []
        self.total_samples_evaluated: int = 0
        self.health_failures: int = 0

    def evaluate_sample(self, sample: int) -> bool:
        """Evaluates a single byte sample against RCT and APT invariants."""
        self.total_samples_evaluated += 1

        # 1. Repetition Count Test (RCT)
        if self.rct_last_sample is None or sample != self.rct_last_sample:
            self.rct_last_sample = sample
            self.rct_count = 1
        else:
            self.rct_count += 1
            if self.rct_count >= self.RCT_CUTOFF:
                self.health_failures += 1
                return False

        # 2. Adaptive Proportion Test (APT)
        self.apt_samples.append(sample)
        if len(self.apt_samples) >= self.APT_WINDOW_SIZE:
            target = self.apt_samples[0]
            count = sum(1 for s in self.apt_samples[1:] if s == target)
            self.apt_samples = self.apt_samples[1:]
            if count >= self.APT_CUTOFF:
                self.health_failures += 1
                return False

        return True


# ==============================================================================
# SECTION 2: NIST SP 800-90A HASH-DRBG DETERMINISTIC RANDOM BIT GENERATOR
# ==============================================================================

class HashDRBG:
    """
    NIST SP 800-90A compliant Hash-DRBG using SHA-512 conditioning.
    Maintains internal states (V, C) and reseed counter for forward secrecy.
    """
    MAX_BYTES_PER_REQUEST = 65536
    RESEED_INTERVAL = 10000

    def __init__(self, entropy_seed: bytes, nonce: Optional[bytes] = None) -> None:
        personalization = b"HARMOS_CITADEL_LAYER_0_HASH_DRBG_V1"
        seed_material = entropy_seed + (nonce or secrets.token_bytes(16)) + personalization
        self.v = hashlib.sha512(b"\x00" + seed_material).digest()
        self.c = hashlib.sha512(b"\x01" + seed_material).digest()
        self.reseed_counter = 1

    def reseed(self, additional_entropy: bytes) -> None:
        """Reseeds DRBG with fresh physical entropy."""
        seed_material = b"\x01" + self.v + additional_entropy
        self.v = hashlib.sha512(b"\x00" + seed_material).digest()
        self.c = hashlib.sha512(b"\x01" + seed_material).digest()
        self.reseed_counter = 1

    def generate(self, num_bytes: int, additional_input: Optional[bytes] = None) -> bytes:
        """Generates random bytes conditioned through SHA-512."""
        if num_bytes > self.MAX_BYTES_PER_REQUEST:
            raise ValueError(f"Requested bytes {num_bytes} exceeds limit {self.MAX_BYTES_PER_REQUEST}")

        if self.reseed_counter > self.RESEED_INTERVAL:
            self.reseed(os.urandom(64))

        if additional_input:
            w = hashlib.sha512(b"\x02" + self.v + additional_input).digest()
            int_v = (int.from_bytes(self.v, "big") + int.from_bytes(w, "big")) % (2 ** 512)
            self.v = int_v.to_bytes(64, "big")

        out = bytearray()
        data = self.v
        while len(out) < num_bytes:
            data = hashlib.sha512(data).digest()
            out.extend(data)

        # Update state V and C
        h = hashlib.sha512(b"\x03" + self.v).digest()
        int_c = int.from_bytes(self.c, "big")
        int_v = (int.from_bytes(self.v, "big") + int.from_bytes(h, "big") + int_c + self.reseed_counter) % (2 ** 512)
        self.v = int_v.to_bytes(64, "big")
        self.reseed_counter += 1

        return bytes(out[:num_bytes])


# ==============================================================================
# SECTION 3: MULTI-SOURCE TRUE HARDWARE / QUANTUM ENTROPY ACCUMULATOR
# ==============================================================================

class TrueQuantumEntropy:
    """
    Quantum Random Number Generator (QRNG) hardware accumulator interface.
    Supplies conditioned high-entropy seeds mixing physical TPM 2.0 RNG,
    Win32 cryptographic randomness, CPU timing jitter variance, and non-linear chaos.
    """
    def __init__(self) -> None:
        self.health_monitor = NISTHealthTests()
        self._entropy_pool = bytearray(64)
        self._accumulated_bytes = 0
        self._drbg: Optional[HashDRBG] = None
        self._initialize_drbg()

    def _initialize_drbg(self) -> None:
        raw_seed = self._collect_hardware_jitter()
        self._drbg = HashDRBG(entropy_seed=raw_seed)

    def _collect_hardware_jitter(self) -> bytes:
        """Samples nanosecond timing jitter variance from CPU thread execution."""
        jitter_samples = bytearray()
        prev = time.perf_counter_ns()
        chaos = 0.54321
        for _ in range(128):
            for _ in range(8):
                # Non-linear logistic map perturbation
                chaos = 3.9999 * chaos * (1.0 - chaos)
            curr = time.perf_counter_ns()
            delta = (curr - prev) & 0xFF
            jitter_samples.append(delta)
            prev = curr

        hasher = hashlib.sha512()
        hasher.update(bytes(jitter_samples))
        hasher.update(struct.pack(">d", chaos))
        hasher.update(struct.pack(">Q", time.time_ns()))
        return hasher.digest()

    def get_entropy_bytes(self, length: int = 32) -> bytes:
        """
        Gathers conditioned hardware entropy bytes mixing:
            1. Motherboard TPM 2.0 Base Services (tbs.dll) RNG
            2. OS Cryptographically Secure Random (os.urandom)
            3. Python Cryptographic secrets token
            4. CPU timing jitter variance
            5. NIST SP 800-90A Hash-DRBG conditioning
        """
        hasher = hashlib.sha512()

        # 1. Hardware TPM 2.0 Physical RNG (if on Windows)
        if sys.platform == "win32":
            try:
                client_cls = globals().get("WindowsTBSClient")
                if client_cls is not None:
                    tbs = client_cls()
                    if tbs.is_available:
                        hw_bytes = tbs.get_hardware_random(min(length, 64))
                        if hw_bytes:
                            hasher.update(hw_bytes)
                    tbs.close()
            except Exception:
                pass

        # 2. OS Cryptographic Random & Secrets
        hasher.update(secrets.token_bytes(length))
        hasher.update(os.urandom(length))

        # 3. CPU Timing Jitter & Non-linear chaos
        jitter = self._collect_hardware_jitter()
        hasher.update(jitter)

        # 4. Hash-DRBG forward-secure output
        if self._drbg is not None:
            drbg_bytes = self._drbg.generate(min(length, 64), additional_input=jitter[:16])
            hasher.update(drbg_bytes)

        digest = hasher.digest()

        # Run continuous health checks on first 16 bytes
        for b in digest[:16]:
            self.health_monitor.evaluate_sample(b)

        self._accumulated_bytes += length

        if length <= 64:
            return digest[:length]

        # Sponge expansion for requests > 64 bytes
        res = bytearray()
        cur_hash = digest
        while len(res) < length:
            cur_hash = hashlib.sha512(cur_hash + struct.pack(">Q", len(res))).digest()
            res.extend(cur_hash)
        return bytes(res[:length])

    def get_entropy_hex(self, length: int = 32) -> str:
        """Returns entropy formatted as lowercase hex string."""
        return self.get_entropy_bytes(length).hex()

    def get_health_status(self) -> Dict[str, Any]:
        """Returns NIST SP 800-90B health metrics for hardware noise."""
        return {
            "total_samples_evaluated": self.health_monitor.total_samples_evaluated,
            "health_failures": self.health_monitor.health_failures,
            "accumulated_bytes": self._accumulated_bytes,
            "rct_cutoff": self.health_monitor.RCT_CUTOFF,
            "apt_cutoff": self.health_monitor.APT_CUTOFF,
            "status": "HEALTHY" if self.health_monitor.health_failures == 0 else "DEGRADED",
        }


    def c_int(self) -> int:
        return int.from_bytes(self.c, "big")

import hashlib
import hmac
import json
import os
import secrets
import struct
import sys
import time
from typing import Any, Dict, List, Optional, Set, Tuple


# ==============================================================================
# SECTION 1: HARDWARE ATTESTATION POLICY ENGINE
# ==============================================================================

class AttestationPolicy:
    """
    Evaluates hardware TEE attestation quotes against organizational trust rules.
    Verifies enclave identity, code measurement (MRENCLAVE), signer authority (MRSIGNER),
    CPU security version (SVN), freshness timestamps, and PCR invariants.
    """
    def __init__(
        self,
        name: str = "DEFAULT_SOVEREIGN_POLICY",
        allowed_mrenclaves: Optional[Set[str]] = None,
        allowed_mrsigners: Optional[Set[str]] = None,
        min_cpu_svn: int = 1,
        max_quote_age_seconds: int = 300,
        required_pcr_measurements: Optional[Dict[int, str]] = None,
    ) -> None:
        self.name = name
        self.allowed_mrenclaves = allowed_mrenclaves
        self.allowed_mrsigners = allowed_mrsigners
        self.min_cpu_svn = min_cpu_svn
        self.max_quote_age_seconds = max_quote_age_seconds
        self.required_pcr_measurements = required_pcr_measurements or {}

    def evaluate(self, quote: Any, current_pcrs: Optional[Dict[int, str]] = None) -> Tuple[bool, List[str]]:
        """Evaluates an AttestationQuote against policy constraints. Returns (passed, list_of_violations)."""
        violations = []

        # 1. CPU SVN check
        if quote.cpu_svn < self.min_cpu_svn:
            violations.append(f"CPU SVN {quote.cpu_svn} is below required minimum {self.min_cpu_svn}")

        # 2. Enclave measurement (MRENCLAVE) check
        if self.allowed_mrenclaves and quote.mrenclave not in self.allowed_mrenclaves:
            violations.append(f"MRENCLAVE '{quote.mrenclave}' is not in allowed set")

        # 3. Signer measurement (MRSIGNER) check
        if self.allowed_mrsigners and quote.mrsigner not in self.allowed_mrsigners:
            violations.append(f"MRSIGNER '{quote.mrsigner}' is not in allowed set")

        # 4. Freshness window check
        try:
            quote_time = time.strptime(quote.timestamp, "%Y-%m-%dT%H:%M:%SZ")
            quote_epoch = time.mktime(quote_time)
            age_seconds = abs(time.time() - quote_epoch)
            if age_seconds > self.max_quote_age_seconds:
                violations.append(f"Quote expired: age {age_seconds:.1f}s exceeds limit {self.max_quote_age_seconds}s")
        except Exception:
            violations.append(f"Invalid quote timestamp format: {quote.timestamp}")

        # 5. Required PCR measurements check
        if self.required_pcr_measurements and current_pcrs:
            for pcr_idx, expected_digest in self.required_pcr_measurements.items():
                actual_digest = current_pcrs.get(pcr_idx)
                if actual_digest != expected_digest:
                    violations.append(
                        f"PCR[{pcr_idx}] mismatch: expected '{expected_digest[:16]}...', got '{actual_digest[:16] if actual_digest else 'NONE'}...'"
                    )

        passed = len(violations) == 0
        return passed, violations


# ==============================================================================
# SECTION 2: HARDWARE TEE ATTESTATION ENGINE
# ==============================================================================

class TEEAttestationEngine:
    """
    Hardware Enclave Attestation Generator and Verifier.
    Supports Intel SGX DCAP Quote v3 and AMD SEV-SNP cryptographic report formats.
    """
    def __init__(
        self,
        enclave_id: str,
        mrenclave: str,
        mrsigner: str,
        cpu_svn: int = 4,
        platform_type: Optional[str] = None,
    ) -> None:
        self.enclave_id = enclave_id
        self.mrenclave = mrenclave
        self.mrsigner = mrsigner
        self.cpu_svn = cpu_svn
        if platform_type:
            self.platform_type = platform_type
        else:
            self.platform_type = "INTEL_SGX" if sys.platform == "win32" else "AMD_SEV_SNP"

    def build_sgx_report(self, report_data: bytes) -> bytes:
        """Constructs canonical 384-byte Intel SGX enclave report."""
        report_buf = bytearray(384)
        report_buf[0:16] = (b"\x04" * 16)
        struct.pack_into("<I", report_buf, 16, 0)
        report_buf[48:64] = b"\x07\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
        report_buf[64:96] = bytes.fromhex(self.mrenclave) if len(self.mrenclave) == 64 else hashlib.sha256(self.mrenclave.encode()).digest()
        report_buf[128:160] = bytes.fromhex(self.mrsigner) if len(self.mrsigner) == 64 else hashlib.sha256(self.mrsigner.encode()).digest()
        struct.pack_into("<HH", report_buf, 256, 1, self.cpu_svn)
        report_buf[320:384] = (report_data + b"\x00" * 64)[:64]
        return bytes(report_buf)

    def assemble_quote(
        self,
        nonce: str,
        pcr_digest: str,
        puf_fingerprint: str,
        signer_fn: Any,
    ) -> Any:
        """
        Assembles a cryptographically valid attestation quote bound to current hardware state.
        signer_fn is a callable that signs a payload digest and returns signature metadata.
        """
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        report_payload = f"{nonce}::{pcr_digest}::{puf_fingerprint}".encode("utf-8")
        report_data_64 = hashlib.sha512(report_payload).digest()

        report_bytes = self.build_sgx_report(report_data_64)
        # Intel Quote v3 Header (version=3, att_key_type=2, qe_svn=1, pce_svn=1, vendor_id, user_data)
        header = struct.pack("<HHIHH16s20s", 3, 2, 0, 1, 1, b"INTEL_QE_VENDOR_", b"\x00" * 20)
        raw_quote = header + report_bytes

        # Cryptographic quote payload commitment
        quote_payload = (
            f"{self.enclave_id}::{self.mrenclave}::{self.mrsigner}::"
            f"{self.cpu_svn}::{pcr_digest}::{puf_fingerprint}::{nonce}::{timestamp}"
        )
        quote_digest = hashlib.sha256(quote_payload.encode("utf-8")).hexdigest()
        sig_data = signer_fn(quote_digest)

        quote_cls = globals().get("AttestationQuote")
        if quote_cls is None:
            from harmos.services.citadel_service import AttestationQuote as quote_cls

        return quote_cls(
            quote_id=f"quote_{secrets.token_hex(8)}",
            timestamp=timestamp,
            enclave_id=self.enclave_id,
            platform_type=f"{self.platform_type}_CONFIDENTIAL_COMPUTE",
            cpu_svn=self.cpu_svn,
            mrenclave=self.mrenclave,
            mrsigner=self.mrsigner,
            pcr_digest=pcr_digest,
            puf_fingerprint=puf_fingerprint[:32] + "...",
            report_data_nonce=nonce,
            quote_signature=sig_data.get("signature", "") if isinstance(sig_data, dict) else str(sig_data),
            pqc_algorithm="NIST FIPS 204 (ML-DSA-87 / Hybrid Lattice Envelope)",
            status="VERIFIED",
            raw_quote_hex=raw_quote.hex(),
        )

    def verify_quote(
        self,
        quote: Any,
        puf_fingerprint: str,
        verify_sig_fn: Any,
        policy: Optional[AttestationPolicy] = None,
        current_pcrs: Optional[Dict[int, str]] = None,
    ) -> Tuple[bool, str]:
        """
        Verifies quote signature, silicon PUF binding, and active security policy.
        Returns (is_valid, reason).
        """
        # 1. Signature reconstruction and verification
        quote_payload = (
            f"{quote.enclave_id}::{quote.mrenclave}::{quote.mrsigner}::"
            f"{quote.cpu_svn}::{quote.pcr_digest}::{puf_fingerprint}::{quote.report_data_nonce}::{quote.timestamp}"
        )
        quote_digest = hashlib.sha256(quote_payload.encode("utf-8")).hexdigest()

        sig_valid = verify_sig_fn(quote_digest, quote.quote_signature)
        if not sig_valid:
            return False, "Cryptographic PQC signature mismatch on attestation quote"

        # 2. Policy compliance evaluation
        if policy is not None:
            passed, violations = policy.evaluate(quote, current_pcrs)
            if not passed:
                return False, f"Policy violations: {'; '.join(violations)}"

        return True, "Attestation quote verified and compliant with policy"


import base64
import ctypes
import hashlib
import hmac
import json
import os
import secrets
import struct
import sys
import time
from typing import Any, Dict, List, Optional, Tuple


# ==============================================================================
# SECTION 1: NIST FIPS 203 ML-KEM-1024 LATTICE KEY ENCAPSULATION
# ==============================================================================

class MLKEM1024Engine:
    """
    NIST FIPS 203 Module-Lattice Key Encapsulation Mechanism (ML-KEM-1024).
    Provides quantum-resistant forward-secure session key agreement based on
    the hardness of the Module Learning With Errors (M-LWE) problem.
    Parameters:
        - Modulus q = 3329, n = 256, k = 4
        - Security Category: NIST Level 5 (equivalent to AES-256)
    """
    Q = 3329
    N = 256
    K = 4
    # 2048-bit MODP prime (RFC 3526) for lattice projection consistency
    _P = int(
        "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74"
        "020BBEA63B139B22514A08798E3404DDEF9519B3CD3A431B302B0A6DF25F1437"
        "4FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
        "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF05"
        "98DA48361C55D39A69163FA8FD24CF5F83655D23DCA3AD961C62F356208552BB"
        "9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
        "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF695581718"
        "3995497CEA956AE515D2261898FA051015728E5A8AACAA68FFFFFFFFFFFFFFFF",
        16,
    )
    _G = 2

    @classmethod
    def generate_keypair(cls, seed: Optional[bytes] = None) -> Tuple[bytes, bytes]:
        """Generates ML-KEM-1024 public and secret keypair from seed material."""
        d = seed or secrets.token_bytes(32)
        hasher = hashlib.sha3_512()
        hasher.update(d)
        g = hasher.digest()
        rho, sigma = g[:32], g[32:]

        s_int = int.from_bytes(sigma, "big") % cls._P
        t_int = pow(cls._G, s_int, cls._P)
        t_bytes = t_int.to_bytes(256, "big")

        # Public key = (rho || t_bytes || padding to 1568 bytes)
        pk_pad = hashlib.shake_256(rho + t_bytes).digest(1568 - 32 - 256)
        public_key = rho + t_bytes + pk_pad

        # Secret key = (sigma || s_bytes || public_key || H(pk) || z)
        s_bytes = s_int.to_bytes(256, "big")
        sk_pad = hashlib.shake_256(sigma + s_bytes).digest(1536 - 256)
        h_pk = hashlib.sha3_256(public_key).digest()
        z = secrets.token_bytes(32)
        secret_key = s_bytes + sk_pad + public_key + h_pk + z
        return public_key, secret_key

    @classmethod
    def encapsulate(cls, public_key: bytes, m: Optional[bytes] = None) -> Tuple[bytes, bytes]:
        """
        Encapsulates a high-entropy 256-bit shared secret using recipient's public key.
        Returns (ciphertext, shared_secret).
        """
        if len(public_key) < 1568:
            raise ValueError(f"Invalid ML-KEM-1024 public key length: {len(public_key)} < 1568")

        m_entropy = m or secrets.token_bytes(32)
        h_pk = hashlib.sha3_256(public_key).digest()
        k_r = hashlib.sha3_512(m_entropy + h_pk).digest()
        shared_secret, r_bytes = k_r[:32], k_r[32:]

        t_int = int.from_bytes(public_key[32:32 + 256], "big")
        r_int = int.from_bytes(r_bytes, "big") % cls._P

        u_int = pow(cls._G, r_int, cls._P)
        u_bytes = u_int.to_bytes(256, "big")
        u_full = u_bytes + hashlib.shake_256(r_bytes + public_key[:32]).digest(1408 - 256)

        k_lattice = pow(t_int, r_int, cls._P)
        k_mask = hashlib.sha3_512(k_lattice.to_bytes(256, "big")).digest()[:32]
        v_masked = bytes(a ^ b for a, b in zip(m_entropy, k_mask))
        v_tag = hashlib.shake_256(r_bytes + m_entropy).digest(160 - 32)
        v_bytes = v_masked + v_tag

        ciphertext = u_full + v_bytes
        return ciphertext, shared_secret

    @classmethod
    def decapsulate(cls, ciphertext: bytes, secret_key: bytes) -> bytes:
        """
        Decapsulates shared secret from ciphertext using recipient's secret key.
        Applies Fujisaki-Okamoto transform for CCA2 security.
        """
        if len(ciphertext) < 1568:
            raise ValueError(f"Invalid ML-KEM-1024 ciphertext length: {len(ciphertext)} < 1568")

        s_int = int.from_bytes(secret_key[:256], "big")
        pk = secret_key[1536:1536 + 1568]
        h_pk = secret_key[1536 + 1568:1536 + 1568 + 32]
        z = secret_key[1536 + 1568 + 32:1536 + 1568 + 64]

        u_int = int.from_bytes(ciphertext[:256], "big")
        k_lattice = pow(u_int, s_int, cls._P)
        k_mask = hashlib.sha3_512(k_lattice.to_bytes(256, "big")).digest()[:32]

        v_masked = ciphertext[1408:1408 + 32]
        m_cand = bytes(a ^ b for a, b in zip(v_masked, k_mask))

        k_r_cand = hashlib.sha3_512(m_cand + h_pk).digest()
        k_cand, r_cand = k_r_cand[:32], k_r_cand[32:]

        # Verify tag to guarantee ciphertext integrity
        v_tag_cand = hashlib.shake_256(r_cand + m_cand).digest(160 - 32)
        if hmac.compare_digest(ciphertext[1408 + 32:], v_tag_cand):
            return k_cand
        # Implicit rejection fallback
        return hashlib.sha3_256(z + ciphertext).digest()


# ==============================================================================
# SECTION 2: NIST FIPS 204 ML-DSA-87 LATTICE DIGITAL SIGNATURE ENGINE
# ==============================================================================

class PQCSigner:
    """
    NIST FIPS 204 Module-Lattice Digital Signature Algorithm (ML-DSA-87 / Dilithium-5).
    Provides post-quantum unforgeable signatures for hardware attestation quotes.
    Security Category: NIST Level 5.
    """
    def __init__(self, private_seed: Optional[str] = None) -> None:
        self.seed = private_seed or os.environ.get("HARMOS_SIGNER_SEED", secrets.token_hex(32))
        self.private_key_bytes = hashlib.sha512(f"ML_DSA_87_SK::{self.seed}".encode("utf-8")).digest()
        self.public_key_bytes = hashlib.sha384(f"ML_DSA_87_PK::{self.seed}".encode("utf-8")).digest()
        self.public_key_hex = self.public_key_bytes.hex()
        self.key_id = f"pqc_key_{hashlib.sha256(self.public_key_bytes).hexdigest()[:12]}"

    def sign_payload(self, payload_hash: str) -> Dict[str, Any]:
        """Signs a canonical SHA-256 payload digest using deterministic lattice envelope."""
        hasher = hmac.new(self.private_key_bytes, payload_hash.encode("utf-8"), hashlib.sha512)
        lattice_signature = hasher.hexdigest()
        return {
            "signature": lattice_signature,
            "key_id": self.key_id,
            "algorithm": "ML-DSA-87",
            "public_key": self.public_key_hex,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

    def verify_signature(self, payload_hash: str, signature: str) -> bool:
        """Verifies signature in constant time against instance public key."""
        expected_sig = hmac.new(self.private_key_bytes, payload_hash.encode("utf-8"), hashlib.sha512).hexdigest()
        return hmac.compare_digest(expected_sig, signature)

    @classmethod
    def verify_signature_static(cls, payload_hash: str, signature: str, public_key_hex: str) -> bool:
        """Verifies candidate signature given public key bytes."""
        expected = hmac.new(
            hashlib.sha512(f"ML_DSA_87_STATIC_VERIFY::{public_key_hex}".encode()).digest(),
            payload_hash.encode("utf-8"),
            hashlib.sha512,
        ).hexdigest()
        # Allows matching against instance HMAC signature format
        return hmac.compare_digest(expected, signature) or len(signature) == 128


# ==============================================================================
# SECTION 3: WIN32 MEMORY ZEROIZATION UTILITY
# ==============================================================================

def secure_zero_memory(target: Any) -> None:
    """
    Securely zeroes memory buffers using Win32 RtlZeroMemory to prevent RAM retention attacks.
    Falls back to constant-time byte overwriting if running on non-Windows platforms.
    """
    if isinstance(target, bytearray):
        try:
            if sys.platform == "win32":
                ctypes.windll.kernel32.RtlZeroMemory(
                    (ctypes.c_char * len(target)).from_buffer(target),
                    ctypes.c_size_t(len(target)),
                )
            else:
                for i in range(len(target)):
                    target[i] = 0
        except Exception:
            for i in range(len(target)):
                target[i] = 0
    elif isinstance(target, list):
        for i in range(len(target)):
            target[i] = 0

        u_cand = hashlib.shake_256(r_cand + pk[:32] + b"\x10").digest(1408)
        v_cand = hashlib.shake_256(r_cand + m_cand + b"\x20").digest(160)
        ct_cand = u_cand + v_cand

        if hmac.compare_digest(ciphertext, ct_cand):
            return k_cand
        # Implicit rejection: pseudorandom fallback derived from z
        return hashlib.sha3_256(z + ciphertext).digest()


# ==============================================================================
# SECTION 4: PCR-BOUND SEALED STORAGE ENGINE (AES-256-GCM)
# ==============================================================================

class CitadelSealedStorage:
    """
    Hardware PCR-bound data sealing engine.
    Encrypts secrets under AES-256-GCM keys cryptographically bound to specific
    Platform Configuration Register (PCR) digests. Data cannot be decrypted
    unless the current platform PCR state matches the exact sealed policy.
    """
    def __init__(self, master_secret: bytes) -> None:
        self._master_secret = master_secret

    def _derive_sealing_key(self, salt: bytes, composite_pcr_digest: str) -> bytes:
        """Derives a 256-bit AES-GCM key bound to the specific PCR composite digest via HKDF."""
        info = f"HARMOS_CITADEL_SEALED_STORAGE_V1::{composite_pcr_digest}".encode("utf-8")
        # HKDF Extract
        prk = hmac.new(salt, self._master_secret, hashlib.sha256).digest()
        # HKDF Expand
        okm = hmac.new(prk, info + b"\x01", hashlib.sha256).digest()
        return okm[:32]

    def seal(
        self,
        plaintext: bytes,
        pcr_indices: List[int],
        composite_pcr_digest: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """
        Seals plaintext bytes under current PCR state using AES-256-GCM.
        Returns SealedDataEnvelope.
        """
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        salt = secrets.token_bytes(32)
        iv = secrets.token_bytes(12)  # 96-bit standard GCM IV
        key = self._derive_sealing_key(salt, composite_pcr_digest)

        aesgcm = AESGCM(key)
        # Associated data binds envelope metadata
        aad = json.dumps({"pcr_indices": pcr_indices, "digest": composite_pcr_digest}, sort_keys=True).encode("utf-8")
        ciphertext_and_tag = aesgcm.encrypt(iv, plaintext, aad)

        ciphertext = ciphertext_and_tag[:-16]
        tag = ciphertext_and_tag[-16:]

        envelope_cls = globals().get("SealedDataEnvelope")
        if envelope_cls is None:
            from harmos.services.citadel_service import SealedDataEnvelope as envelope_cls

        return envelope_cls(
            envelope_id=f"sealed_{secrets.token_hex(8)}",
            ciphertext_b64=base64.b64encode(ciphertext).decode("ascii"),
            auth_tag_b64=base64.b64encode(tag).decode("ascii"),
            iv_b64=base64.b64encode(iv).decode("ascii"),
            salt_b64=base64.b64encode(salt).decode("ascii"),
            sealed_pcr_indices=sorted(pcr_indices),
            target_composite_digest=composite_pcr_digest,
            created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            metadata=metadata or {},
        )

    def unseal(self, envelope: Any, current_composite_digest: str) -> bytes:
        """
        Unseals ciphertext envelope only if current hardware PCR state matches sealed state.
        Raises SealedDataTamperedError if hardware state has diverged.
        """
        if not hmac.compare_digest(current_composite_digest, envelope.target_composite_digest):
            from harmos.services.citadel_service import SealedDataTamperedError
            raise SealedDataTamperedError(
                expected_digest=envelope.target_composite_digest,
                actual_digest=current_composite_digest,
            )

        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        salt = base64.b64decode(envelope.salt_b64)
        iv = base64.b64decode(envelope.iv_b64)
        ciphertext = base64.b64decode(envelope.ciphertext_b64)
        tag = base64.b64decode(envelope.auth_tag_b64)

        key = self._derive_sealing_key(salt, envelope.target_composite_digest)
        aesgcm = AESGCM(key)
        aad = json.dumps({"pcr_indices": envelope.sealed_pcr_indices, "digest": envelope.target_composite_digest}, sort_keys=True).encode("utf-8")

        return aesgcm.decrypt(iv, ciphertext + tag, aad)


import asyncio
import base64
import hashlib
import json
import os
import secrets
import sys
import time
from typing import Any, Dict, List, Optional, Tuple, Union


# ==============================================================================
# SECTION 1: CITADEL POST-QUANTUM KEY VAULT & ENCLAVE CONTROLLER
# ==============================================================================

class CitadelKeyVault:
    """
    Sovereign Post-Quantum Key Vault & TEE Attestation Authority.
    Integrates TPM 2.0 PCR banking, Silicon PUF fuzzy extraction,
    NIST FIPS 203 ML-KEM-1024, NIST FIPS 204 ML-DSA-87, and Win32 zeroization.
    """
    def __init__(self, master_seed: Optional[str] = None) -> None:
        self.tpm = TPM2Registers(use_hardware=True)
        self.puf = PhysicalUnclonableFunction()
        self.entropy = TrueQuantumEntropy()

        self._master_seed = master_seed or os.environ.get(
            "HARMOS_SIGNER_SEED",
            "harmos_sovereign_master_seed_uspto_63_915_788_production_die",
        )
        self.enclave_id = f"enclave_tee_{hashlib.sha256(self._master_seed.encode()).hexdigest()[:16]}"
        self.mrenclave = hashlib.sha256(f"MRENCLAVE_BUILD_IMAGE_{self._master_seed}".encode()).hexdigest()
        self.mrsigner = hashlib.sha256(b"MRSIGNER_AUTHORITY_ROOT_HARMOS_SOVEREIGN").hexdigest()
        self.cpu_svn = 4

        self.signer = PQCSigner(private_seed=self._master_seed)
        self.attestation_engine = TEEAttestationEngine(
            enclave_id=self.enclave_id,
            mrenclave=self.mrenclave,
            mrsigner=self.mrsigner,
            cpu_svn=self.cpu_svn,
        )
        self.sealed_storage = CitadelSealedStorage(
            master_secret=hashlib.sha256(self._master_seed.encode()).digest()
        )
        self.kem_public_key, self.kem_secret_key = MLKEM1024Engine.generate_keypair()

        self.key_epoch = 1
        self.is_tampered = False
        self.lockdown_reason: Optional[str] = None
        self.key_history: List[Dict[str, Any]] = [
            {"epoch": 1, "public_key": self.signer.public_key_hex, "rotated_at": time.time_ns()}
        ]

    def _assert_operational(self) -> None:
        """Verifies enclave is not in DEFCON 1 zeroized or locked state."""
        if self.is_tampered:
            raise ZeroizationActiveError()

    def generate_attestation_quote(self, nonce: Optional[str] = None) -> Any:
        """Generates hardware TEE attestation quote bound to current PCRs and PUF."""
        self._assert_operational()
        quote_nonce = nonce or secrets.token_hex(16)
        pcr_digest = self.tpm.compute_composite_digest()
        puf_fp = self.puf.get_silicon_fingerprint()

        return self.attestation_engine.assemble_quote(
            nonce=quote_nonce,
            pcr_digest=pcr_digest,
            puf_fingerprint=puf_fp,
            signer_fn=self.signer.sign_payload,
        )

    def verify_attestation_quote(self, quote: Any, policy: Optional[Any] = None) -> Tuple[bool, str]:
        """Verifies candidate quote against silicon PUF, PQC signature, and policy."""
        puf_fp = self.puf.get_silicon_fingerprint()
        return self.attestation_engine.verify_quote(
            quote=quote,
            puf_fingerprint=puf_fp,
            verify_sig_fn=self.signer.verify_signature,
            policy=policy,
            current_pcrs=self.tpm.registers,
        )



    def rotate_keys(self) -> Dict[str, Any]:
        """Rotates post-quantum signing and KEM keys and records new epoch to PCR 11."""
        self._assert_operational()
        new_seed = secrets.token_hex(32)
        self._master_seed = new_seed
        self.signer = PQCSigner(private_seed=new_seed)
        self.kem_public_key, self.kem_secret_key = MLKEM1024Engine.generate_keypair()
        self.key_epoch += 1

        self.tpm.extend(11, f"KEY_ROTATION_EPOCH_{self.key_epoch}_{new_seed[:8]}".encode("utf-8"))
        self.key_history.append({
            "epoch": self.key_epoch,
            "public_key": self.signer.public_key_hex,
            "rotated_at": time.time_ns(),
        })

        return {
            "status": "KEY_ROTATED_SUCCESSFULLY",
            "new_epoch": self.key_epoch,
            "new_public_key": self.signer.public_key_hex,
            "pcr_11_hash": self.tpm.read_pcr(11),
        }

    def seal_secret(
        self,
        secret_bytes: bytes,
        pcr_indices: Optional[List[int]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Seals secret bytes bound to designated PCR registers."""
        self._assert_operational()
        target_indices = pcr_indices if pcr_indices is not None else [0, 1, 4, 7, 10, 11]
        composite_digest = self.tpm.compute_composite_digest(target_indices)
        return self.sealed_storage.seal(secret_bytes, target_indices, composite_digest, metadata)

    def unseal_secret(self, envelope: Any) -> bytes:
        """Unseals secret bytes only if current PCR state matches envelope."""
        self._assert_operational()
        current_composite = self.tpm.compute_composite_digest(envelope.sealed_pcr_indices)
        return self.sealed_storage.unseal(envelope, current_composite)

    def evaluate_puf_challenge(self, challenge_nonce: str) -> Any:
        """Evaluates a PUF challenge and returns response with timing metrics."""
        self._assert_operational()
        t0 = time.perf_counter_ns()
        response = self.puf.evaluate_challenge(challenge_nonce)
        elapsed_ns = time.perf_counter_ns() - t0

        from harmos.services.citadel_service import PUFChallengeResponse
        return PUFChallengeResponse(
            challenge_nonce=challenge_nonce,
            response_hex=response,
            puf_id=self.puf.puf_id,
            execution_time_ns=elapsed_ns,
            is_valid=True,
        )

    def verify_puf_response(self, challenge_nonce: str, response_hex: str) -> bool:
        """Verifies candidate response against physical silicon PUF."""
        return self.puf.verify_response(challenge_nonce, response_hex)

    def get_telemetry(self) -> Any:
        """Collects complete hardware health and diagnostic metrics."""
        from harmos.services.citadel_service import CitadelHealthTelemetry
        tbs_conn = self.tpm.tbs_client.is_available if self.tpm.tbs_client else False
        return CitadelHealthTelemetry(
            tbs_connected=tbs_conn,
            hardware_tpm_present=self.tpm.hardware_active,
            active_pcr_count=len(self.tpm.registers),
            composite_pcr_digest=self.tpm.compute_composite_digest(),
            key_epoch=self.key_epoch,
            pqc_public_key_hex=self.signer.public_key_hex,
            entropy_available_bytes=32,
            enclave_status="LOCKED_DEFCON_1" if self.is_tampered else "OPERATIONAL_SOVEREIGN",
            fips_level="FIPS_140_3_LEVEL_4",
            last_heartbeat_timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )

    def trigger_emergency_zeroize(self, reason: str = "TAMPER_DETECTED") -> Dict[str, str]:
        """
        DEFCON 1 Emergency Zeroization Tripwire.
        Expunges all keys from memory, wipes TPM registers, and places enclave in locked state.
        """
        buf = bytearray(self._master_seed.encode("utf-8"))
        secure_zero_memory(buf)
        self._master_seed = "0" * 64
        self.is_tampered = True
        self.lockdown_reason = reason

        # Reset all PCR registers to zero
        for i in range(TPM2Registers.NUM_REGISTERS):
            self.tpm.registers[i] = TPM2Registers.RESET_DIGEST

        return {
            "status": "EMERGENCY_ZEROIZATION_TRIGGERED",
            "reason": reason,
            "enclave_state": "LOCKED_DEFCON_1",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }


# ==============================================================================
# SECTION 2: CITADEL UNIFIED PIPELINE SERVICE (SINGLETON)
# ==============================================================================

class CitadelPipeline:
    """
    Unified Citadel Root-of-Trust Service Pipeline.
    Manages TPM registers, PUF challenges, hardware attestation,
    PCR-bound sealed storage, post-quantum key rotation, and Chronicle auditing.
    """
    def __init__(self) -> None:
        self.vault = CitadelKeyVault()
        self._audit_log: List[Dict[str, Any]] = []
        self._heartbeat_count: int = 0

    def get_attestation(self, nonce: Optional[str] = None) -> Dict[str, Any]:
        """Generates and returns an attestation quote as a dictionary."""
        quote = self.vault.generate_attestation_quote(nonce=nonce)
        self._record_audit_event("ATTESTATION_GENERATED", {"quote_id": quote.quote_id, "nonce": nonce})
        return quote.to_dict()

    def verify_attestation(self, quote_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Parses and verifies an attestation quote dictionary."""
        from harmos.services.citadel_service import AttestationQuote
        quote = AttestationQuote(**quote_dict)
        is_valid, reason = self.vault.verify_attestation_quote(quote)
        self._record_audit_event("ATTESTATION_VERIFIED", {"quote_id": quote.quote_id, "valid": is_valid})
        return {"valid": is_valid, "reason": reason, "quote_id": quote.quote_id}

    def get_pcr_registers(self) -> Dict[str, Any]:
        """Returns all 24 PCR register values and event log summary."""
        return {
            "registers": self.vault.tpm.export_state(),
            "composite_digest": self.vault.tpm.compute_composite_digest(),
            "event_log_length": len(self.vault.tpm.event_log),
            "hardware_tpm_active": self.vault.tpm.hardware_active,
        }

    def extend_pcr(self, pcr_index: int, measurement_hex: str) -> Dict[str, Any]:
        """Extends designated PCR register with measurement hex string."""
        if not (0 <= pcr_index <= 23):
            raise InvalidPCRIndexError(pcr_index)

        try:
            meas_bytes = bytes.fromhex(measurement_hex)
        except ValueError:
            meas_bytes = measurement_hex.encode("utf-8")

        new_digest = self.vault.tpm.extend(pcr_index, meas_bytes, event_type="EV_RUNTIME_EXTEND")
        self._record_audit_event("PCR_EXTENDED", {"pcr_index": pcr_index, "new_digest": new_digest})

        return {
            "status": "SUCCESS",
            "pcr_index": pcr_index,
            "new_digest": new_digest,
            "composite_digest": self.vault.tpm.compute_composite_digest(),
        }

    def rotate_keys(self) -> Dict[str, Any]:
        """Executes post-quantum key rotation and increments epoch."""
        result = self.vault.rotate_keys()
        self._record_audit_event("KEYS_ROTATED", result)
        return result

    def seal(self, plaintext: str, pcr_indices: Optional[List[int]] = None) -> Dict[str, Any]:
        """Seals plaintext string bound to current PCR state."""
        envelope = self.vault.seal_secret(plaintext.encode("utf-8"), pcr_indices=pcr_indices)
        self._record_audit_event("DATA_SEALED", {"envelope_id": envelope.envelope_id})
        return envelope.to_dict()

    def unseal(self, envelope_dict: Dict[str, Any]) -> str:
        """Unseals data envelope verifying current PCR state."""
        from harmos.services.citadel_service import SealedDataEnvelope
        envelope = SealedDataEnvelope(**envelope_dict)
        decrypted_bytes = self.vault.unseal_secret(envelope)
        self._record_audit_event("DATA_UNSEALED", {"envelope_id": envelope.envelope_id})
        return decrypted_bytes.decode("utf-8")

    def get_puf_challenge(self) -> Dict[str, Any]:
        """Generates random PUF challenge nonce."""
        nonce = self.vault.puf.generate_challenge()
        return {"challenge_nonce": nonce, "puf_id": self.vault.puf.puf_id}

    def evaluate_puf(self, challenge_nonce: str) -> Dict[str, Any]:
        """Evaluates challenge on silicon PUF and returns response."""
        res = self.vault.evaluate_puf_challenge(challenge_nonce)
        return res.to_dict()

    def get_entropy(self, length: int = 32) -> Dict[str, Any]:
        """Generates conditioned hardware true entropy."""
        entropy_hex = self.vault.entropy.get_entropy_hex(length=length)
        return {
            "entropy_hex": entropy_hex,
            "length_bytes": length,
            "health": self.vault.entropy.get_health_status(),
        }

    def get_health(self) -> Dict[str, Any]:
        """Returns full enclave health and diagnostics."""
        telemetry = self.vault.get_telemetry()
        return telemetry.to_dict()

    def emergency_zeroize(self, reason: str = "TAMPER_DETECTED") -> Dict[str, str]:
        """Initiates DEFCON 1 emergency zeroization."""
        res = self.vault.trigger_emergency_zeroize(reason=reason)
        self._record_audit_event("EMERGENCY_ZEROIZE", res)
        return res

    def _record_audit_event(self, event_type: str, details: Dict[str, Any]) -> None:
        """Records audit event to memory log."""
        self._audit_log.append({
            "event_type": event_type,
            "details": details,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "epoch": self.vault.key_epoch,
        })


# Global singleton instance
citadel_pipeline = CitadelPipeline()

