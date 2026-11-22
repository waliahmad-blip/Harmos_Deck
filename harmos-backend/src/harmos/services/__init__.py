# -*- coding: utf-8 -*-
"""Harmos Services Package.

Names resolve lazily (PEP 562). Importing any submodule, such as
harmos.services.dms_watchdog, runs this file first. An eager import of
sentinel_service and fee_engine here would load application configuration into
every such import, including the watchdog, which must not need app secrets.
"""
from __future__ import annotations

import importlib
from typing import Any

_LAZY: dict[str, str] = {
    "FeeEngine": "harmos.services.fee_engine",
    "FeeResult": "harmos.services.fee_engine",
    "ActionCategory": "harmos.services.fee_engine",
    "fee_engine": "harmos.services.fee_engine",
    "HarmosSentinelPipeline": "harmos.services.sentinel_service",
    "sentinel_pipeline": "harmos.services.sentinel_service",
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
