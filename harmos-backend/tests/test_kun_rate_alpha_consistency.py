#!/usr/bin/env python3
"""Rate/alpha tension closure tests (WP-2, 2026-12-09).

The turn-34 'typo' finding was WITHDRAWN (paste-mangled superscripts;
2^-2 = 1/4 is correct). These tests pin the INTERNAL CONSISTENCY of the
recorded rate/alpha arithmetic — the honest terminal state: consistent
engineering record; page-image confirmation remains advisor-flagged."""

import json
import math
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def _log2(x):
    return math.log2(x)


def test_withdrawn_typo_fact():
    assert 2 ** -2 == 0.25


def test_rate_alpha_pairs_are_mutually_consistent():
    # rho=1/16 <-> alpha_0=7/96 <-> 3.7776 bits/query (recorded 3.776)
    assert abs(_log2(96 / 7) - 3.776) <= 0.003
    # rho=1/4 <-> alpha_0=0.250061 <-> ~2.0 bits/query
    assert abs(_log2(1 / 0.250061) - 2.0) <= 0.001
    # the two rates' alpha_0s are DISTINCT (no silent rate collapse)
    assert abs(_log2(96 / 7) - _log2(1 / 0.250061)) > 1.0


def test_paper_example_self_consistency():
    # alpha_0=0.250061 raised to 65 must land at the recorded 2^-129.98
    lhs = 65 * _log2(0.250061)
    assert abs(lhs - (-129.98)) <= 0.01


def test_sweep_rows_scale_linearly_in_s():
    # bits = s * (-log2(alpha_0)): 76 and 80 rows must scale exactly
    per_q = _log2(96 / 7)
    assert abs(76 * per_q - 287.10) <= 0.05
    assert abs(80 * per_q - 302.21) <= 0.05
    assert abs(80 * per_q - 76 * per_q - 4 * per_q) <= 1e-9


def test_machine_readable_record_if_present():
    """The turn-34 record (docs/refs/ethstark_rate_record.json) is a
    DISPOSITION document, not a sweep table. Its actual contract (read
    from the file, 2026-12-09): locator + printed-expression placeholders
    (grep-miss, honestly marked) + the alpha-arithmetic rate lineage
    (1/4, 0.250061) + the WITHDRAWN disposition. Absence of the file
    would have to be declared in the decision doc — it is present."""
    rec_path = BASE / "docs" / "refs" / "ethstark_rate_record.json"
    assert rec_path.exists(), (
        "record was present at WP-2 diag time — unexpected removal")
    rec = json.loads(rec_path.read_text())

    # Schema contract (from the file itself, not guessed)
    for key in ("locator", "alpha_arithmetic_rate", "disposition"):
        assert key in rec, "record missing key %r" % key

    # The alpha-arithmetic lineage the record actually carries
    assert "1/4" in rec["alpha_arithmetic_rate"]
    assert "0.250061" in rec["alpha_arithmetic_rate"]

    # The withdrawal disposition is on the record
    assert "WITHDRAWN" in rec["disposition"]
    assert "page image" in rec["disposition"]

    # Honestly-marked gaps stay marked (no fabricated precision)
    assert "grep miss" in rec["printed_rate_expression"]
    assert "grep miss" in rec["printed_alpha"]

    # The closure doc must reference the record's existence
    doc = (BASE / "docs" / "DECISIONS" / "KUN-RATE-ALPHA-TENSION.md").read_text()
    assert "ethstark_rate_record.json" in doc
