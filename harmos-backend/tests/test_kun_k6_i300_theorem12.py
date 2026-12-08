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


def test_cross_check_fri_ledger_ratio_sourced():
    """Doctrine evolved (turn 24b): the FRI ledger's per_query_ratio_a is
    NOW SOURCED from Theorem 3.3 (ECCC rev2) — with the critical finding
    that the proven per-chain ratio (~0.797 at rho=1/16) differs from the
    repo's blowup^-n_q paraphrase. The test freezes the sourced state and
    the finding's presence in the provenance."""
    spec = importlib.util.spec_from_file_location(
        "fricross", BACKEND_ROOT / "dev/kun/k6_i300_fri_theorem.py")
    fri = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("fricross", fri)
    spec.loader.exec_module(fri)
    rep = fri.build_report()
    a = [x for x in rep.parameters if x.name == "per_query_ratio_a"][0]
    assert a.is_fixed, "per_query_ratio_a regressed to unsourced"
    assert "Theorem 3.3" in a.value or "Theorem 3.3" in a.provenance
    assert "0.797" in a.provenance or "0.203" in a.provenance, (
        "the sourced finding (cap ~= 0.203 / a ~= 0.797) must stay on record")

def test_sourced_reference_completes_gate(thm):
    # Turn-22d milestone frozen: the SOURCED reference transcription passes
    # the gate — every constant set WITH provenance. The blank workflow
    # doctrine is untouched; this is the completed record alongside it.
    t = thm.sourced_transcription()
    assert t.gate_can_close(), (
        "sourced reference must close the gate — mapping regressed?")
    assert len(t.sourced()) == len(t.constants)
    for c in t.sourced():
        assert c.provenance, f"{c.name}: sourced without provenance"
        assert c.value is not None, f"{c.name}: sourced without value"


def test_sourced_reference_provenance_traces_to_paper(thm):
    t = thm.sourced_transcription()
    for c in t.sourced():
        ok = ("ICALP2018" in c.provenance or "ICALP 2018" in c.provenance
              or "full version" in c.provenance or "Table 1" in c.provenance
              or "Section 1.3" in c.provenance)
        assert ok, f"{c.name}: provenance does not trace to the sourced paper"


def test_blank_factory_contract_restored(thm):
    # The turn-22b regression (blank shipped pre-sourced) is closed.
    b = thm.blank_transcription()
    assert all(c.value is None for c in b.constants)
    assert len(b.unsourced()) == len(b.constants)
    assert not b.gate_can_close()


def test_sourced_and_blank_are_independent(thm):
    # Immutability across factories: mutating neither touches the other.
    b = thm.blank_transcription()
    t = thm.sourced_transcription()
    assert all(c.value is None for c in b.constants)
    assert all(c.value is not None for c in t.constants)
