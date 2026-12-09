#!/usr/bin/env python3
"""Soundness-claims versioning pins (2026-12-09).

The advisor's demand: every soundness figure versioned as a separate
claim with verifier version + security game; never averaged, never
max-picked. These tests freeze the versions doc's structure so the
discipline cannot silently decay."""

import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DOC = BASE / "docs" / "DECISIONS" / "KUN-SOUNDNESS-VERSIONS.md"


def _doc():
    return DOC.read_text(encoding="utf-8")


def test_doc_exists_with_all_four_versions():
    t = _doc()
    for v in ("## V-A ", "## V-B ", "## V-C ", "## V-D "):
        assert v in t, "missing version section: %s" % v


def test_every_version_carries_game_and_status():
    t = _doc()
    for v in ("V-A", "V-B", "V-C", "V-D"):
        sec = t.split("## %s " % v)[1].split("\n## ")[0]
        assert "Security game" in sec, "%s missing security game" % v
        assert "Status" in sec, "%s missing status" % v
        assert "Verifier version" in sec, "%s missing verifier version" % v


def test_superseded_never_averaged_rule_present():
    t = _doc()
    assert "never averaged" in t or "Never averaged" in t
    assert "SUPERSEDED" in t


def test_three_quantities_table_structure():
    t = _doc()
    sec = t.split("## The three quantities")[1]
    for q in ("Interactive statistical soundness",
              "Noninteractive forgery probability",
              "classical/quantum work"):
        assert q.lower() in sec.lower(), "missing quantity: %s" % q
    # honest statuses: noninteractive + work must be NOT ESTABLISHED
    assert sec.count("NOT ESTABLISHED") >= 2


def test_no_cross_version_borrowing_language():
    t = _doc()
    assert "No row may borrow" in t


def test_tag_stmt_v1_identified_as_verifier_anchor():
    t = _doc()
    assert "kun/recur/stmt/v1" in t, (
        "verifier version anchor (TAG_STMT) must be cited")
