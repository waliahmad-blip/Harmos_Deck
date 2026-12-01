# -*- coding: utf-8 -*-
"""KUN-PQ — the constraint system for rung 7 of PQ-100.

The founder's own invention. Every other rung uses a standard (ML-DSA,
SLH-DSA, SHA-512). This one is the equation the founder wrote, and the
circuit that proves it.

WHAT IS HERE
    section1_operator.py — operator assembly, linear, field-agnostic

WHAT IS NOT HERE YET
    Section 2 (Leverrier–Faddeev), Section 3 (Newton identities),
    Section 4 (eigenpair residual), Section 5 (fixed-point range discipline),
    Section 6 (convergence certificates). Each is drawn after the founder
    reads the previous one.

THE PATTERN
    Python is the reference. Rust (harmos-kun-rs) is the prover. A
    differential test proves they agree byte-for-byte. Same shape as
    canonical_json_bytes and RevocationList.
"""
from __future__ import annotations

from harmos.lib.kun.section1_operator import (
    KOALABEAR_P,
    SparseMatrix,
    assemble_operator,
    kb_reduce,
    term_1_js,
    term_2,
    term_3,
    term_4,
    term_7_kick,
    term_8,
)

__all__ = [
    "KOALABEAR_P",
    "SparseMatrix",
    "assemble_operator",
    "kb_reduce",
    "term_1_js",
    "term_2",
    "term_3",
    "term_4",
    "term_7_kick",
    "term_8",
]
