"""Contract tests for the Theorem 1.2 transcription scaffold.

Pin: fabrication impossibility (no constant settable without locator
provenance), the honest blank state, checklist completeness, and that
the FRI gate cannot close on an incomplete transcription.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _load(name, relpath):
    spec = importlib.util.spec_from_file_location(name, BACKEND_ROOT / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def thm():
    return _load("k6_i300_theorem12", "dev/kun/k6_i300_theorem12.py")


@pytest.fixture(scope="module")
def blank(thm):
    return thm.blank_transcription()


def test_blank_starts_fully_unsourced(blank):
    assert len(blank.unsourced()) == len(blank.constants)
    assert len(blank.sourced()) == 0
    assert not blank.sourcing_complete()
    assert not blank.gate_can_close()


def test_citation_names_the_paper(blank):
    assert "ICALP 2018" in blank.citation
    assert "Theorem 1.2" in blank.citation


def test_every_constant_has_a_role(blank):
    for c in blank.constants:
        assert c.role, f"constant {c.name} lacks a role"


def test_expected_constants_present(blank):
    names = {c.name for c in blank.constants}
    assert {"per_query_decay_a", "additive_proximity_term",
            "domain_condition", "degree_condition"} <= names


def test_setting_requires_provenance(thm, blank):
    with pytest.raises(ValueError):
        blank.set_constant("per_query_decay_a", 0.25, "")


def test_setting_requires_nontrivial_provenance(thm, blank):
    with pytest.raises(ValueError):
        blank.set_constant("per_query_decay_a", 0.25, "pg")


def test_setting_requires_a_value(thm, blank):
    with pytest.raises(ValueError):
        blank.set_constant("per_query_decay_a", None, "p. 4, Thm 1.2")


def test_unknown_constant_rejected(thm, blank):
    with pytest.raises(KeyError):
        blank.set_constant("made_up_constant", 1.0, "p. 4")


def test_valid_set_flips_sourced_state(thm, blank):
    t = blank.set_constant("per_query_decay_a", 0.25, "p. 4, Thm 1.2")
    assert t.sourced()[0].name == "per_query_decay_a"
    assert len(t.unsourced()) == len(blank.constants) - 1
    # Immutability: the blank scaffold is untouched.
    assert len(blank.sourced()) == 0


def test_partial_fill_still_cannot_close_gate(thm, blank):
    t = blank.set_constant("per_query_decay_a", 0.25, "p. 4, Thm 1.2")
    t = t.add_hypothesis("the domain is a multiplicative subgroup of "
                         "size a power of two (transcribed verbatim)")
    assert not t.gate_can_close(), (
        "gate must not close while any constant is unsourced")


def test_hypothesis_requires_real_text(thm, blank):
    with pytest.raises(ValueError):
        blank.add_hypothesis("short")


def test_checklist_covers_constants_and_reconciliation(blank):
    cl = " ".join(blank.sourcing_checklist())
    for c in blank.constants:
        assert c.name in cl
    assert "verbatim" in cl
    assert "33-query" in cl
    assert "author list" in cl


def test_instantiation_kept_separate_from_theorem_text(blank):
    # The repo paraphrase lives in instantiation_notes, never as a
    # sourced constant — the boundary the advisor demanded.
    assert any("paraphrase" in n for n in blank.instantiation_notes)
    assert all(c.value is None for c in blank.constants)


def test_report_renders(thm, blank):
    text = thm.report(blank)
    assert "sourcing complete: False" in text
    assert "checklist:" in text


def test_cross_check_fri_ledger_ratio_still_open():
    """The FRI ledger's per_query_ratio_a must STILL be unfixed — the
    scaffold and the ledger agree that nothing is sourced yet."""
    spec = importlib.util.spec_from_file_location(
        "fricross", BACKEND_ROOT / "dev/kun/k6_i300_fri_theorem.py")
    fri = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("fricross", fri)
    spec.loader.exec_module(fri)
    rep = fri.build_report()
    a = [x for x in rep.parameters if x.name == "per_query_ratio_a"][0]
    assert not a.is_fixed
