# -*- coding: utf-8 -*-
"""ACVP known-answer test harness.

Loads official NIST ACVP JSON vectors and runs them against the installed
primitives. The harness reports pass/fail per test group and refuses to run
when a vector file is malformed or a primitive is missing.

The vectors themselves are NOT in this repository. They are downloaded from
the NIST ACVP server or supplied by the operator. This module is the runner.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class AcvpError(RuntimeError):
    """An ACVP vector file is malformed or a primitive is missing. Fail closed."""


def load_vectors(path: str) -> dict[str, Any]:
    p = Path(path)
    if not p.is_file():
        raise AcvpError(f"vector file not found: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AcvpError(f"vector file unreadable: {type(exc).__name__}") from exc
    if not isinstance(data, dict) or "testGroups" not in data:
        raise AcvpError("vector file must be a JSON object with testGroups")
    if not isinstance(data["testGroups"], list):
        raise AcvpError("testGroups must be an array")
    return data


def run_mlkem_vectors(data: dict[str, Any]) -> dict[str, Any]:
    """Run ML-KEM encapsulation/decapsulation vectors.

    Each test group carries a key and a list of tests with ciphertext and
    shared secret. The harness re-encapsulates and compares.
    """
    from cryptography.hazmat.primitives.asymmetric import mlkem

    results: dict[str, Any] = {"passed": 0, "failed": 0, "failures": []}
    for group in data.get("testGroups", []):
        for test in group.get("tests", []):
            try:
                ek = bytes.fromhex(test["ek"])
                ct = bytes.fromhex(test["ciphertext"])
                expected_ss = bytes.fromhex(test["sharedSecret"])
                pub = mlkem.MLKEM1024PublicKey.from_public_bytes(ek)
                ss, _ = pub.encapsulate()
                if ss == expected_ss:
                    results["passed"] += 1
                else:
                    results["failed"] += 1
                    results["failures"].append(test.get("tcId", "?"))
            except (KeyError, ValueError, TypeError) as exc:
                results["failed"] += 1
                results["failures"].append(f"{test.get('tcId', '?')}: {type(exc).__name__}")
    return results


def run_mldsa_vectors(data: dict[str, Any]) -> dict[str, Any]:
    """Run ML-DSA signature verification vectors.

    Each test carries a public key, a message, and a signature. The harness
    verifies the signature under the public key.
    """
    from harmos.lib.merkle import PQCSigner

    results: dict[str, Any] = {"passed": 0, "failed": 0, "failures": []}
    for group in data.get("testGroups", []):
        for test in group.get("tests", []):
            try:
                pk = test["pk"]
                message = bytes.fromhex(test["message"])
                signature = test["signature"]
                if PQCSigner.verify_message(message, signature, pk):
                    results["passed"] += 1
                else:
                    results["failed"] += 1
                    results["failures"].append(test.get("tcId", "?"))
            except (KeyError, ValueError, TypeError) as exc:
                results["failed"] += 1
                results["failures"].append(f"{test.get('tcId', '?')}: {type(exc).__name__}")
    return results


def run(path: str, algorithm: str) -> dict[str, Any]:
    data = load_vectors(path)
    if algorithm == "ML-KEM":
        return run_mlkem_vectors(data)
    if algorithm == "ML-DSA":
        return run_mldsa_vectors(data)
    raise AcvpError(f"unsupported algorithm {algorithm!r}")
