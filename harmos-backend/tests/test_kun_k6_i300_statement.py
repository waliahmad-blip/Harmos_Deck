"""Contract tests for the complete KUN I300 statement definition.

Pin the STRUCTURE of the statement: six sections, the non-strict founder
acceptance, wire accounting, the two named gates, and the honest status of
every known-open item. The two known strict pins are asserted PRESENT and
OPEN — closing them is a separate K5 task with its own commit.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
STATEMENT_MODULE = BACKEND_ROOT / "dev" / "kun" / "k6_i300_statement.py"


def _load_statement_module():
    spec = importlib.util.spec_from_file_location("k6_i300_statement", STATEMENT_MODULE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("k6_i300_statement", mod)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def stmt_mod():
    return _load_statement_module()


@pytest.fixture(scope="module")
def statement(stmt_mod):
    return stmt_mod.build_statement()


def test_statement_has_exactly_six_sections(statement):
    assert len(statement.sections) == 6
    assert [s.index for s in statement.sections] == [1, 2, 3, 4, 5, 6]


def test_every_section_has_a_name_and_purpose(statement):
    for s in statement.sections:
        assert s.name, f"section {s.index} missing name"
        assert len(s.purpose) > 20, f"section {s.index} purpose too thin"


def test_every_section_declares_at_least_one_wire(statement):
    for s in statement.sections:
        assert len(s.wires) >= 1, f"section {s.index} has no wires"


def test_wire_names_are_globally_unique(statement):
    names = [w.name for s in statement.sections for w in s.wires]
    assert len(names) == len(set(names)), "duplicate wire names in statement"


def test_section3_lambda_wire_bound_via_r1cs(statement):
    s3 = [s for s in statement.sections if s.index == 3][0]
    wire = [w for w in s3.wires if w.name == "s3.eigenvalue_lambda"][0]
    assert wire.binding_status.value == "bound"
    assert "k6_i300_lambda_r1cs" in wire.note
def test_wire_sections_match_their_container(statement):
    for s in statement.sections:
        for w in s.wires:
            assert w.section == s.index, f"wire {w.name} misfiled"


def test_wire_domains_are_from_the_known_vocabulary(statement):
    known = {"koalabear", "ext_deg11", "bool", "index"}
    for s in statement.sections:
        for w in s.wires:
            assert w.field_domain in known, f"wire {w.name} unknown domain"


def test_acceptance_is_non_strict(statement):
    assert statement.acceptance.strict is False


def test_residual_target_remains_zero(statement):
    assert statement.acceptance.residual_target_zero is True


def test_acceptance_formula_separates_lambda_and_tau(statement):
    f = statement.acceptance.formula
    assert "lambda" in f and "tau" in f
    assert statement.acceptance.lambda_provenance
    assert statement.acceptance.tau_provenance


def test_non_strict_boundary_value_accepts(statement):
    assert statement.acceptance.accepts(residual_norm=10.0, tau=10.0) is True


def test_above_boundary_rejects(statement):
    assert statement.acceptance.accepts(residual_norm=10.1, tau=10.0) is False


def test_below_boundary_accepts(statement):
    assert statement.acceptance.accepts(residual_norm=9.9, tau=10.0) is True


def test_zero_residual_accepts_with_any_positive_tau(statement):
    assert statement.acceptance.accepts(residual_norm=0.0, tau=1e-9) is True


def test_exactly_two_known_strict_pins_are_recorded(statement):
    pins = statement.open_pins()
    assert len(pins) == 2, f"expected 2 pinned-open wires, got {[w.name for w in pins]}"


def test_section1_first_power_sum_pin_is_present(statement):
    pins = [w for w in statement.open_pins()
            if w.section == 1 and "power_sums[0]" in w.name]
    assert len(pins) == 1
    assert pins[0].binding_status.value == "pinned_open"
    assert "pin" in pins[0].note.lower()


def test_section5_accumulator_pin_is_present(statement):
    pins = [w for w in statement.open_pins()
            if w.section == 5 and "accumulator" in w.name
            and w.name != "s5.accumulator_tip"]
    assert len(pins) == 1
    assert pins[0].binding_status.value == "pinned_open"


def test_unbound_wires_are_enumerated_not_hidden(statement):
    names = {w.name for w in statement.unbound_wires()}
    # s3.eigenvalue_lambda graduated to BOUND via the research R1CS row
    # (k6_i300_lambda_r1cs); the remaining unbound wires stay listed.
    assert "s5.accumulator_tip" not in names  # bound: external tip root (R8)
    assert "s6.fri_root" not in names         # bound: FS transcript binding (R7)
    assert "s6.query_indices" not in names    # bound: query-count enforcement (R8)
    assert "s3.eigenvalue_lambda" not in names


def test_every_nonbound_wire_carries_a_note(statement):
    for s in statement.sections:
        for w in s.wires:
            if w.binding_status.value != "bound":
                assert w.note, f"non-bound wire {w.name} lacks a note"


def test_sections_with_nonbound_wires_declare_obligations(statement):
    for s in statement.sections:
        nonbound = [w for w in s.wires if w.binding_status.value != "bound"]
        if nonbound:
            assert s.obligations, f"section {s.index} has gaps but no obligations"


def test_statement_gate_names_are_exact(statement, stmt_mod):
    assert stmt_mod.GATE_STATEMENT == "KUN-I300-STATEMENT-GATE"
    assert stmt_mod.GATE_FRI_THEOREM == "KUN-I300-FRI-THEOREM-GATE"
    assert {g.name for g in statement.gates} == {
        "KUN-I300-STATEMENT-GATE", "KUN-I300-FRI-THEOREM-GATE"}


def test_both_gates_start_open(statement):
    for g in statement.gates:
        assert g.status == "open", f"gate {g.name} claimed closed without evidence"


def test_fri_gate_cites_the_theorem_lead(statement):
    fri = [g for g in statement.gates if g.name == "KUN-I300-FRI-THEOREM-GATE"][0]
    assert "ICALP 2018" in fri.criterion or "Ben-Sasson" in fri.criterion


def test_completeness_report_mentions_all_key_facts(statement):
    report = statement.completeness_report()
    for needle in ("KUN-I300", "<= tau", "KUN-I300-STATEMENT-GATE",
                   "KUN-I300-FRI-THEOREM-GATE", "open obligations"):
        assert needle in report, f"report missing {needle!r}"


def test_operator_dimension_matches_the_two_dim_operator(statement):
    assert statement.operator_dimension == 2


def test_build_statement_returns_fresh_equal_instances(stmt_mod):
    a, b = stmt_mod.build_statement(), stmt_mod.build_statement()
    assert a == b and a is not b
