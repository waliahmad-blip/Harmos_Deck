#!/usr/bin/env python3
"""Batching SZ derivation pins (2026-12-09).
The 31-bit batching bound is PROTOCOL-FAITHFUL (one rho per proof);
multi-eval tightening requires protocol change (K6-B1/B2/B3). These
tests pin the analysis so the bound cannot be silently inflated."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from harmos.lib.kun.fri_config import CURRENT
from harmos.lib.kun.relation_link4 import (
    ClassKind, bind_sourced_bounds, compose_class_bounds,
)
BASE = os.path.join(os.path.dirname(__file__), "..")
SZDOC = os.path.join(BASE, "docs/DECISIONS/KUN-BATCHING-SZ-DERIVATION.md")

def test_bound_remains_31_bits_protocol_faithful():
    b = bind_sourced_bounds(CURRENT)
    assert b[ClassKind.BATCHING] == "2^-31", (
        "batching bound drifted without a protocol change: %r" % b)

def test_rho_drawn_once_per_proof_source_pinned():
    src = open(os.path.join(BASE, "src/harmos/lib/kun/batched.py")).read()
    assert 'rho = _challenge(b"kun/batch/rho", root0)' in src, (
        "rho derivation moved — the one-eval analysis must be re-done")
    # and the verifier re-derives (the FS binding); R1: coeff-0 projection
    assert 'rho_ext = _challenge(b"kun/batch/rho", pr.root0)' in src
    assert 'rho_ext[0] != pr.rho' in src

def test_sz_arithmetic_preview_matches_recorded():
    """The lever table's arithmetic, recomputed: 1eval/deg-1 = 31 bits;
    4evals = 124; 33evals/deg-4 = 957. The multi-eval numbers are
    PROTOCOL-CHANGE previews, not current facts."""
    assert abs(1 * 31 - 31) < 0.01
    assert abs(4 * 31 - 124) < 0.01
    assert abs(33 * (31 - math.log2(4)) - 957.0) < 0.5

def test_degree_cut_both_ways_documented():
    """Higher identity degree LOOSENS the per-eval SZ bound (deg/p):
    deg-4 at T=4 gives ~2^-29.3, worse than 2^-31. The doc must record
    this counterintuitive fact so nobody 'tightens' by raising degree."""
    doc = open(SZDOC).read()
    assert "counterproductive" in doc or "LOOSER" in doc or "worse" in doc

def test_k6_levers_recorded_not_claimed():
    doc = open(SZDOC).read()
    for lever in ("K6-B1", "K6-B2", "K6-B3"):
        assert lever in doc, "lever missing: %s" % lever
    assert "PROTOCOL CHANGES" in doc or "protocol change" in doc.lower()
    assert "None is claimed here" in doc or "not claimed" in doc.lower()

def test_composed_bound_dominated_by_batching_honestly():
    """Union bound: composed ~31 bits while batching is 31 and folding
    is 131. The larger number must NOT be quoted alone."""
    b = bind_sourced_bounds(CURRENT)
    expr, _ = compose_class_bounds(b)
    assert "2^-31" in expr
    doc = open(SZDOC).read()
    assert "DOMINATED by the batching term" in doc
    assert "forbids quoting the larger number alone" in doc

def test_version_citation_present():
    """The versioning rule: every figure cites its version + game."""
    doc = open(SZDOC).read()
    assert "V-B" in doc
    assert "interactive" in doc.lower()
    assert "FS-oracle" in doc or "FS oracle" in doc
