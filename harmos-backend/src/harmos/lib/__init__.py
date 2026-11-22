# -*- coding: utf-8 -*-
"""Harmos Lib Package.

Names resolve lazily (PEP 562), so importing harmos.lib.sig_contexts or
harmos.lib.merkle does not load the receipt module or application configuration.
"""
from __future__ import annotations

import importlib
from typing import Any

_LAZY: dict[str, str] = {
    "MerkleTree": "harmos.lib.merkle",
    "verify_merkle_proof": "harmos.lib.merkle",
    "PQCSigner": "harmos.lib.merkle",
    "ConclaveVerdict": "harmos.lib.receipt",
    "ExecutionReceipt": "harmos.lib.receipt",
    "generate_code_manifest": "harmos.lib.receipt",
}

__all__ = sorted(_LAZY)


def __getattr__(name: str) -> Any:
    module_name = _LAZY.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(module_name), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LAZY))
