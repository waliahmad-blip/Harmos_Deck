# -*- coding: utf-8 -*-
"""Shared R1CS container types.

LinearConstraint and MulConstraint were byte-identical (decorator included)
across all eight section modules. Extracted here 2026-12-03 (§104). The
originals re-export these names, so every existing import keeps working.
"""
from __future__ import annotations

from dataclasses import dataclass

@dataclass(frozen=True)
class LinearConstraint:
    """One R1CS linear relation: sum(coeff * var) == constant."""

    terms: tuple[tuple[str, float], ...]
    constant: float

@dataclass(frozen=True)
class MulConstraint:
    """One R1CS multiplication: out == a * b."""

    out: str
    a: str
    b: str
