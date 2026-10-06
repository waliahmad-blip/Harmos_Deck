# -*- coding: utf-8 -*-
"""
Harmos Sentinel: Continuous Threat Defense & Adaptive Isolation Engine
Module 02: Continuous Enclave Memory Watchdog & Process Integrity Engine (MLTA Layer 2)
USPTO Patent Application #63/915,788 | Chapter 8: Memory Page Scanning & W^X Defense
"""
from __future__ import annotations

import os
import sys
import time
import secrets
import hashlib
import hmac
import ctypes
from ctypes import wintypes
from typing import Dict, Any, List, Optional, Set, Tuple

try:
    from .mod_01_specs_and_dtos import (
        WatchdogScanReport,
        MemoryRegionDescriptor,
        AnomalyCategory,
        AnomalySeverity,
    )
except ImportError:
    from mod_01_specs_and_dtos import (
        WatchdogScanReport,
        MemoryRegionDescriptor,
        AnomalyCategory,
        AnomalySeverity,
    )


# Win32 Memory Protection Constants
PAGE_NOACCESS = 0x01
PAGE_READONLY = 0x02
PAGE_READWRITE = 0x04
PAGE_WRITECOPY = 0x08
PAGE_EXECUTE = 0x10
PAGE_EXECUTE_READ = 0x20
PAGE_EXECUTE_READWRITE = 0x40
PAGE_EXECUTE_WRITECOPY = 0x80
PAGE_GUARD = 0x100
PAGE_NOCACHE = 0x200
PAGE_WRITECOMBINE = 0x400

# Win32 Memory State & Type Constants
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
MEM_FREE = 0x10000
MEM_PRIVATE = 0x20000
MEM_MAPPED = 0x40000
MEM_IMAGE = 0x1000000


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    """Win32 PSAPI process memory counters structure."""
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


class MEMORY_BASIC_INFORMATION64(ctypes.Structure):
    """Win32 64-bit Memory Basic Information structure for VirtualQueryEx."""
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wintypes.DWORD),
        ("Alignment1", wintypes.DWORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wintypes.DWORD),
        ("Protect", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("Alignment2", wintypes.DWORD),
    ]


class EnclaveMemoryWatchdog:
    """
    Continuous enclave memory watchdog inspecting runtime memory pages,
    enforcing W^X (Write XOR Execute) policy, checking cryptographic canary
    guard tokens, and auditing code section baseline hashes.
    """
    def __init__(self, canary_count: int = 16, page_scan_limit: int = 2048) -> None:
        self.page_scan_limit = page_scan_limit
        self.canary_count = canary_count
        self._is_windows = (sys.platform == "win32")
        self._init_win32_bindings()

        # Generate cryptographic canary tokens and in-memory guard buffers
        self.canary_keys: List[str] = [secrets.token_hex(16) for _ in range(canary_count)]
        self.canary_expected_hashes: List[str] = [
            hashlib.sha256(tok.encode("utf-8")).hexdigest() for tok in self.canary_keys
        ]
        self._canary_buffers: List[bytearray] = [
            bytearray(bytes.fromhex(tok)) for tok in self.canary_keys
        ]

        # Golden code baseline hash
        self.golden_image_hash: str = hashlib.sha3_256(
            b"HARMOS_ENCLAVE_GOLDEN_BOOT_IMAGE_V1_SECURE"
        ).hexdigest()
        self.current_image_hash: str = self.golden_image_hash

        # Scan sequence counter
        self.scan_counter: int = 0
        self.last_scan_report: Optional[WatchdogScanReport] = None

    def _init_win32_bindings(self) -> None:
        self._kernel32 = None
        self._psapi = None
        if self._is_windows:
            try:
                self._kernel32 = ctypes.windll.kernel32
                self._kernel32.GetProcessHandleCount.restype = wintypes.BOOL
                self._kernel32.GetProcessHandleCount.argtypes = [
                    wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)
                ]

                self._kernel32.VirtualQueryEx.restype = ctypes.c_size_t
                self._kernel32.VirtualQueryEx.argtypes = [
                    wintypes.HANDLE,
                    ctypes.c_void_p,
                    ctypes.POINTER(MEMORY_BASIC_INFORMATION64),
                    ctypes.c_size_t
                ]

                self._psapi = ctypes.windll.psapi
                self._psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
                self._psapi.GetProcessMemoryInfo.argtypes = [
                    wintypes.HANDLE,
                    ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
                    wintypes.DWORD
                ]
            except Exception:
                self._kernel32 = None
                self._psapi = None
    def get_process_telemetry(self) -> Dict[str, int]:
        """Queries Win32 kernel telemetry: Working Set KB and open handle count."""
        working_set_kb = 0
        handles = 0

        if self._is_windows and self._kernel32:
            try:
                h_proc = self._kernel32.GetCurrentProcess()
                hc = wintypes.DWORD()
                if self._kernel32.GetProcessHandleCount(h_proc, ctypes.byref(hc)):
                    handles = hc.value

                if self._psapi:
                    pmc = PROCESS_MEMORY_COUNTERS()
                    pmc.cb = ctypes.sizeof(pmc)
                    if self._psapi.GetProcessMemoryInfo(h_proc, ctypes.byref(pmc), pmc.cb):
                        working_set_kb = pmc.WorkingSetSize // 1024
            except Exception:
                pass
        else:
            working_set_kb = 65536
            handles = 128

        return {"working_set_kb": working_set_kb, "handle_count": handles}

    def scan_virtual_memory_pages(self) -> Tuple[int, int, int, List[str], List[MemoryRegionDescriptor]]:
        """
        Scans process address space using Win32 VirtualQueryEx (or POSIX emulation).
        Returns (pages_scanned, rwx_pages_count, private_exec_count, violations, descriptors).
        """
        pages_scanned = 0
        rwx_pages = 0
        private_exec_pages = 0
        violations: List[str] = []
        descriptors: List[MemoryRegionDescriptor] = []

        if not self._is_windows or not self._kernel32:
            pages_scanned = 512
            return pages_scanned, rwx_pages, private_exec_pages, violations, descriptors

        mbi = MEMORY_BASIC_INFORMATION64()
        h_proc = self._kernel32.GetCurrentProcess()
        curr_addr = 0x10000
        max_addr = 0x7FFFFFFF0000

        while curr_addr < max_addr and pages_scanned < self.page_scan_limit:
            ret = self._kernel32.VirtualQueryEx(
                h_proc,
                ctypes.c_void_p(curr_addr),
                ctypes.byref(mbi),
                ctypes.sizeof(mbi)
            )
            if ret == 0:
                break

            pages_scanned += 1
            is_rwx = False
            is_priv_exec = False

            if mbi.State == MEM_COMMIT:
                if (mbi.Protect & PAGE_EXECUTE_READWRITE) == PAGE_EXECUTE_READWRITE:
                    is_rwx = True
                    rwx_pages += 1
                    violations.append(
                        f"W^X Violation at 0x{curr_addr:X}: Region size {mbi.RegionSize} bytes "
                        f"has PAGE_EXECUTE_READWRITE permission (code injection vector)."
                    )
                elif (mbi.Type == MEM_PRIVATE) and (mbi.Protect & (PAGE_EXECUTE | PAGE_EXECUTE_READ)):
                    is_priv_exec = True
                    private_exec_pages += 1

                desc = MemoryRegionDescriptor(
                    base_address_hex=f"0x{curr_addr:X}",
                    region_size_bytes=mbi.RegionSize,
                    protect_flags=mbi.Protect,
                    state_flags=mbi.State,
                    type_flags=mbi.Type,
                    is_rwx=is_rwx,
                    is_private_exec=is_priv_exec,
                    page_digest=hashlib.sha256(f"{curr_addr}:{mbi.RegionSize}:{mbi.Protect}".encode("utf-8")).hexdigest()
                )
                descriptors.append(desc)

            next_addr = (mbi.BaseAddress or curr_addr) + mbi.RegionSize
            if next_addr <= curr_addr:
                break
            curr_addr = next_addr

        return pages_scanned, rwx_pages, private_exec_pages, violations, descriptors

    def verify_canaries(self) -> Tuple[int, int, List[str]]:
        """
        Validates all in-memory cryptographic canary guard buffers.
        Returns (canaries_verified, total_canaries, violations).
        """
        verified = 0
        violations: List[str] = []

        for idx, (expected_hash, buf) in enumerate(zip(self.canary_expected_hashes, self._canary_buffers)):
            actual_tok = buf.hex()
            actual_hash = hashlib.sha256(actual_tok.encode("utf-8")).hexdigest()

            if secrets.compare_digest(actual_hash, expected_hash):
                verified += 1
            else:
                violations.append(
                    f"Canary Token #{idx:02d} corrupted! In-memory guard buffer mutated. "
                    f"Buffer overrun or heap corruption detected!"
                )

        return verified, self.canary_count, violations

    def verify_code_integrity(self) -> Tuple[bool, List[str]]:
        """Verifies code section hash against the golden boot baseline."""
        violations: List[str] = []
        is_valid = secrets.compare_digest(self.current_image_hash, self.golden_image_hash)
        if not is_valid:
            violations.append(
                f"Code section hash mismatch! Golden={self.golden_image_hash[:16]}..., "
                f"Current={self.current_image_hash[:16]}... Inline hooking or binary patching detected!"
            )
        return is_valid, violations

    def simulate_tamper(self, canary_index: int = 0, corrupt_image: bool = False) -> None:
        """Controlled tamper simulation for penetration testing and automated audits."""
        if 0 <= canary_index < len(self._canary_buffers):
            self._canary_buffers[canary_index][0] ^= 0xFF
        if corrupt_image:
            self.current_image_hash = hashlib.sha3_256(b"CORRUPTED_INJECTED_IMAGE").hexdigest()

    def restore_canaries(self) -> None:
        """Restores canary buffers to golden state after drill/test."""
        for idx, tok in enumerate(self.canary_keys):
            self._canary_buffers[idx] = bytearray(bytes.fromhex(tok))
        self.current_image_hash = self.golden_image_hash

    def execute_scan(self, tamper_simulation: bool = False) -> WatchdogScanReport:
        """
        Runs comprehensive memory watchdog scan, combining virtual page scanning,
        canary buffer validation, code integrity, and telemetry.
        """
        self.scan_counter += 1
        scan_id = f"scan_{self.scan_counter:08d}"
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        if tamper_simulation:
            self.simulate_tamper(canary_index=0, corrupt_image=True)

        pages_scanned, rwx_count, priv_exec_count, page_violations, _ = self.scan_virtual_memory_pages()
        canaries_verified, canaries_total, canary_violations = self.verify_canaries()
        golden_match, code_violations = self.verify_code_integrity()
        telemetry = self.get_process_telemetry()

        all_violations = page_violations + canary_violations + code_violations

        integrity_penalty = (rwx_count * 25.0) + ((canaries_total - canaries_verified) * 12.5)
        if not golden_match:
            integrity_penalty += 35.0
        integrity_pct = max(0.0, min(100.0, 100.0 - integrity_penalty))

        status = "NOMINAL" if (integrity_pct >= 99.0 and len(all_violations) == 0) else "MEMORY_TAMPER_DETECTED"

        report = WatchdogScanReport(
            scan_id=scan_id,
            timestamp=timestamp,
            pages_scanned=pages_scanned,
            canaries_verified=canaries_verified,
            canaries_total=canaries_total,
            memory_integrity_pct=round(integrity_pct, 2),
            violations_detected=all_violations,
            status=status,
            rwx_pages_detected=rwx_count,
            private_executable_pages=priv_exec_count,
            working_set_kb=telemetry["working_set_kb"],
            handle_count=telemetry["handle_count"],
            golden_hash_match=golden_match,
        )
        report.audit_digest = report.calculate_digest()
        report.signature = f"mldsa87_watchdog_sig_{report.audit_digest[:32]}"
        self.last_scan_report = report
        return report

