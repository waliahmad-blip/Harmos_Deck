"""ZK proof engines behind one router.

EZKL is engine #1. It is halo2/KZG over BN254, for liveness and
conservation statements only: not post-quantum, and never a substitute for
an ML-DSA-87 signature. Engines report their own unavailability rather
than failing at proof time.
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass


class ZkEngineUnavailable(RuntimeError):
    """An engine was asked for that cannot run in this environment."""


@dataclass(frozen=True)
class ZkEngine:
    name: str
    module: str
    requires: tuple[str, ...]
    curve: str
    post_quantum: bool = False

    def missing(self) -> tuple[str, ...]:
        absent = []
        for dependency in (self.module,) + self.requires:
            try:
                importlib.import_module(dependency)
            except ImportError:
                absent.append(dependency)
        return tuple(absent)

    @property
    def available(self) -> bool:
        return not self.missing()


EZKL = ZkEngine(
    name="ezkl",
    module="ezkl",
    requires=("onnx", "torch"),
    curve="BN254",
)

ENGINES = {engine.name: engine for engine in (EZKL,)}


def select_engine(name: str = "ezkl") -> ZkEngine:
    engine = ENGINES.get(name)
    if engine is None:
        raise ZkEngineUnavailable(f"unknown zk engine: {name!r}")
    absent = engine.missing()
    if absent:
        raise ZkEngineUnavailable(
            f"{name} cannot run here; missing: " + ", ".join(absent)
        )
    return engine


def engine_module(name: str = "ezkl"):
    """Resolve the selected engine to its implementation module.

    Imported lazily on purpose: the router must stay importable on a host
    without the toolchain, so it can report unavailability rather than fail
    at import time.
    """
    engine = select_engine(name)
    if engine.name == "ezkl":
        from harmos.provers import ezkl_engine

        return ezkl_engine
    raise ZkEngineUnavailable(f"no implementation registered for {name!r}")
