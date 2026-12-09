#!/usr/bin/env python3
"""eps_C exponent recorded-arithmetic pins (WP-1, 2026-12-09).

Every expectation is a value recorded in HANDOFF turns 33/34 (BCI+20
calibration) and re-derived here first-hand from closed-form arithmetic —
assertions from recorded computation, never memory. The calibration
anchor file is drift-frozen by sha256 slice."""

import hashlib
import json
import math
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ANCHOR = BASE / "docs" / "DECISIONS" / "eps_c_anchor.json"


def _log2(x):
    return math.log2(x)


# ── recorded sweep rows (HANDOFF turn 33/34) ───────────────────────

def test_our_rate_alpha0_bits_per_query():
    # recorded: rho=1/16, exact alpha_0 = 7/96 -> 3.776 bits/query
    bits = _log2(96 / 7)
    assert abs(bits - 3.776) <= 0.003, bits


def test_76q_row_at_alpha_7_96():
    # recorded: 76q = 287.10 bits
    bits = 76 * _log2(96 / 7)
    assert abs(bits - 287.10) <= 0.05, bits


def test_deg12_m3_winner_row():
    # recorded: s=80 -> 302.21 bits
    bits = 80 * _log2(96 / 7)
    assert abs(bits - 302.21) <= 0.05, bits


def test_m_ge20_rows_alpha_41_640():
    # recorded: alpha=41/640 -> 301.2 bits at 76q (loose tol: prose rounding)
    bits = 76 * _log2(640 / 41)
    assert abs(bits - 301.2) <= 0.15, bits


def test_paper_example_alpha_power():
    # recorded: rho=1/4 example, alpha_0=0.250061, alpha_0^65 = 2^-129.98
    lhs = 65 * _log2(0.250061)
    assert abs(lhs - (-129.98)) <= 0.01, lhs


def test_withdrawn_typo_fact_exact():
    # recorded (turn 34): the 'typo' finding was withdrawn; 2^-2 = 1/4 exactly
    assert 2 ** -2 == 0.25


def test_eps_c_recorded_constant_present_in_doc():
    # eps_C = 2^-137 is RECORDED (paper example), not re-derived — the doc
    # must carry it verbatim so the advisor-flagged cross-check has its hook
    doc = (BASE / "docs" / "DECISIONS" / "KUN-EPS-C-EXPONENT.md").read_text()
    assert "2^-137" in doc


# ── calibration anchor drift freeze ────────────────────────────────

def test_calibration_anchor_undrifted():
    meta = json.loads(ANCHOR.read_text())
    lines = (BASE / meta["file"]).read_text().splitlines()
    slice_text = "\n".join(lines[meta["start"] - 1:meta["end"]])
    assert hashlib.sha256(slice_text.encode()).hexdigest() == meta["sha256"], (
        "calibration anchor drifted — recorded rows may no longer describe "
        "the live test; regenerate the anchor")
    assert "alpha" in slice_text.lower()
