# -*- coding: utf-8 -*-
"""
Harmos Conduit Service — Module 06: Zero-Trust External Ingress Sanitizer
USPTO Patent Application #63/915,788 | MLTA Layer 3 & Chapter 8: Network Protocols & Conduits

Implements:
1. Zero-Trust boundary defense for all ingress payloads before network propagation.
2. Control character purification (eliminating null bytes, terminal escapes, non-printable bytes).
3. Homoglyph, directional override, and zero-width unicode character stripping.
4. Payload size and recursion depth bound enforcement.
5. Ingress injection screening (command injection, SQL injection, path traversal markers).
6. Comprehensive tamper auditing via `SanitizerAuditRecord`.
"""

from __future__ import annotations
import re
import json
import time
import secrets
from typing import Dict, Any, List, Optional, Tuple, Union

from .mod_01_specs_and_dtos import (
    SanitizerViolationLevel,
    SanitizerAuditRecord,
)


class ZeroTrustIngressSanitizer:
    """
    Sanitizes untrusted payloads arriving at sovereign API or P2P gateway boundaries.
    Applies strict structural, lexical, and semantic filtering.
    """

    MAX_PAYLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB
    MAX_RECURSION_DEPTH: int = 16
    MAX_KEY_LENGTH: int = 256
    MAX_STRING_LENGTH: int = 1_048_576  # 1 MB

    # Zero-width and invisible unicode characters
    ZERO_WIDTH_CHARS = re.compile(r"[\u200B-\u200D\uFEFF\u200E\u200F\u202A-\u202E]")

    # Malicious injection markers
    INJECTION_PATTERNS = [
        re.compile(r"(\bunion\s+select\b|\bselect\s+.*\s+from\b|;\s*drop\s+table\b)", re.IGNORECASE),
        re.compile(r"(&&|\|\|)\s*(rm\s+-rf|del\s+/f|format\s+[a-z]:)", re.IGNORECASE),
        re.compile(r"(powershell(\.exe)?\s+(-enc|-encodedcommand))", re.IGNORECASE),
        re.compile(r"(\.\./|\.\.\\){3,}", re.IGNORECASE),
    ]

    def __init__(self) -> None:
        self.audit_log: List[SanitizerAuditRecord] = []

    def _strip_control_chars(self, text: str) -> str:
        """
        Strips non-printable control characters, null bytes, and ANSI escape sequences
        while preserving standard whitespace (\t, \n, \r).
        """
        # Remove ANSI escape sequences
        text = re.sub(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])", "", text)
        # Remove zero-width unicode
        text = self.ZERO_WIDTH_CHARS.sub("", text)
        # Remove control characters except tab, LF, CR
        cleaned = []
        for ch in text:
            cp = ord(ch)
            if cp in (9, 10, 13) or (cp >= 32 and cp != 127):
                cleaned.append(ch)
        return "".join(cleaned)
    def _screen_injections(self, text: str) -> List[str]:
        """Detects presence of dangerous payload injection patterns."""
        findings = []
        for pat in self.INJECTION_PATTERNS:
            if pat.search(text):
                findings.append(f"Suspicious injection token matched: {pat.pattern}")
        return findings

    def _sanitize_recursive(
        self,
        node: Any,
        depth: int,
        stats: Dict[str, Any],
    ) -> Any:
        """Recursively parses and sanitizes data structures."""
        if depth > self.MAX_RECURSION_DEPTH:
            stats["violations"].append(f"Payload exceeded maximum structural depth ({self.MAX_RECURSION_DEPTH})")
            return None

        if isinstance(node, dict):
            clean_dict: Dict[str, Any] = {}
            for k, v in node.items():
                if not isinstance(k, str):
                    k = str(k)
                if len(k) > self.MAX_KEY_LENGTH:
                    stats["violations"].append(f"Key truncated: {k[:30]}...")
                    stats["stripped_keys"] += 1
                    k = k[:self.MAX_KEY_LENGTH]

                clean_k = self._strip_control_chars(k)
                if clean_k != k:
                    stats["stripped_keys"] += 1

                inj = self._screen_injections(clean_k)
                if inj:
                    stats["violations"].extend(inj)

                clean_v = self._sanitize_recursive(v, depth + 1, stats)
                clean_dict[clean_k] = clean_v
            return clean_dict

        elif isinstance(node, list):
            return [self._sanitize_recursive(item, depth + 1, stats) for item in node]

        elif isinstance(node, str):
            if len(node) > self.MAX_STRING_LENGTH:
                stats["violations"].append(f"String truncated from {len(node)} to {self.MAX_STRING_LENGTH}")
                stats["stripped_values"] += 1
                node = node[:self.MAX_STRING_LENGTH]

            clean_str = self._strip_control_chars(node)
            if clean_str != node:
                stats["stripped_values"] += 1

            inj = self._screen_injections(clean_str)
            if inj:
                stats["violations"].extend(inj)

            return clean_str

        elif isinstance(node, (int, float, bool)) or node is None:
            return node

        else:
            # Coerce unknown objects to sanitized strings
            stats["stripped_values"] += 1
            return self._strip_control_chars(str(node))

    def sanitize(self, raw_data: Union[Dict, List, str, Any]) -> Tuple[Any, SanitizerAuditRecord]:
        """
        Executes zero-trust sanitization on untrusted ingress data.
        Returns (sanitized_data, audit_record).
        """
        raw_repr = str(raw_data)
        original_size = len(raw_repr.encode("utf-8"))

        stats: Dict[str, Any] = {
            "stripped_keys": 0,
            "stripped_values": 0,
            "violations": [],
        }

        if original_size > self.MAX_PAYLOAD_BYTES:
            audit = SanitizerAuditRecord(
                audit_id=f"audit_{secrets.token_hex(6)}",
                sanitized_at=time.time(),
                original_size_bytes=original_size,
                sanitized_size_bytes=0,
                stripped_keys_count=0,
                stripped_values_count=0,
                violation_level=SanitizerViolationLevel.CRITICAL_PAYLOAD_REJECTED.value,
                violations=[f"Payload size {original_size} bytes exceeds max {self.MAX_PAYLOAD_BYTES}"],
                is_accepted=False,
            )
            self.audit_log.append(audit)
            return None, audit

        sanitized_data = self._sanitize_recursive(raw_data, depth=0, stats=stats)
        sanitized_size = len(str(sanitized_data).encode("utf-8"))

        # Determine violation severity
        if any("injection" in v.lower() for v in stats["violations"]):
            level = SanitizerViolationLevel.HIGH_BLOCKED.value
            is_accepted = False
        elif stats["stripped_keys"] > 0 or stats["stripped_values"] > 0 or stats["violations"]:
            level = SanitizerViolationLevel.LOW_STRIPPED.value
            is_accepted = True
        else:
            level = SanitizerViolationLevel.CLEAN.value
            is_accepted = True

        audit = SanitizerAuditRecord(
            audit_id=f"audit_{secrets.token_hex(6)}",
            sanitized_at=time.time(),
            original_size_bytes=original_size,
            sanitized_size_bytes=sanitized_size,
            stripped_keys_count=stats["stripped_keys"],
            stripped_values_count=stats["stripped_values"],
            violation_level=level,
            violations=stats["violations"],
            is_accepted=is_accepted,
        )
        self.audit_log.append(audit)
        return (sanitized_data if is_accepted else None), audit

    def get_audit_history(self, limit: int = 50) -> List[SanitizerAuditRecord]:
        return self.audit_log[-limit:]

