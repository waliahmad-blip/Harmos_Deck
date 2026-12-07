"""Contract tests for the Section 3 characteristic-equation R1CS row.

Pin: the five-constraint structure, acceptance of true eigenvalues,
rejection of impostor lambdas and tampered witnesses, agreement with the
algebraic binding module, and the statement wire flip to BOUND.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _load(name, relpath):
    path = BACKEND_ROOT / relpath
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def lb():
    return _load("lb_for_r1cs", "dev/kun/k6_i300_lambda_binding.py")


@pytest.fixture(scope="module")
def r1cs():
    return _load("k6_i300_lambda_r1cs", "dev/kun/k6_i300_lambda_r1cs.py")


@pytest.fixture(scope="module")
def stmt():
    return _load("stmt_for_r1cs", "dev/kun/k6_i300_statement.py")


@pytest.fixture(scope="module")
def companion(lb):
    l1 = lb.ext(4)
    l2 = lb.ext(9)
    tr = lb.ext_add(l1, l2)
    det = lb.ext_mul(l1, l2)
    return ((lb.EXT_ZERO, lb.ext_neg(det), lb.EXT_ONE, tr), l1, l2)


# ----------------------------------------------------------------------
# Structure.
# ----------------------------------------------------------------------

def test_exactly_five_constraints(r1cs):
    assert len(r1cs.build_constraints()) == 5


def test_variable_layout_is_pinned(r1cs):
    assert r1cs.NUM_VARS == 10
    assert r1cs.IDX_ONE == 0
    assert r1cs.VAR_NAMES[r1cs.IDX_LAM] == "lam"


def test_constraint_labels_are_distinct(r1cs):
    labels = [c.label for c in r1cs.build_constraints()]
    assert len(labels) == len(set(labels))
    assert any("char_eq" in lab for lab in labels)


# ----------------------------------------------------------------------
# Satisfaction: true eigenvalues, impostors, tampering.
# ----------------------------------------------------------------------

def test_true_eigenvalue_satisfies(r1cs, companion):
    M, l1, _l2 = companion
    ok, why = r1cs.enforce_lambda_spectrum(M, l1)
    assert ok, f"true eigenvalue rejected: {why}"
    assert why == "ok"


def test_second_eigenvalue_satisfies(r1cs, companion):
    M, _l1, l2 = companion
    ok, why = r1cs.enforce_lambda_spectrum(M, l2)
    assert ok, f"second eigenvalue rejected: {why}"


def test_impostor_lambda_fails(r1cs, companion, lb):
    M, l1, _l2 = companion
    impostor = lb.ext_add(l1, lb.EXT_ONE)
    ok, why = r1cs.enforce_lambda_spectrum(M, impostor)
    assert not ok
    assert why != "ok"


def test_agrees_with_the_algebraic_binding(r1cs, lb, companion):
    M, l1, l2 = companion
    for lam in (l1, l2, lb.ext(0), lb.ext(1)):
        algebraic = lb.binds_lambda(M, lam)
        circuit, _ = r1cs.enforce_lambda_spectrum(M, lam)
        assert algebraic == circuit, f"disagreement at lambda={lam}"


def test_tampered_aux_cell_fails(r1cs, companion, lb):
    M, l1, _l2 = companion
    w = r1cs.build_witness(M, l1)
    w_tampered = list(w)
    w_tampered[r1cs.IDX_LAM_SQ] = lb.ext_add(w[r1cs.IDX_LAM_SQ], lb.EXT_ONE)
    ok, why = r1cs.satisfy(w_tampered)
    assert not ok


def test_wrong_length_witness_fails(r1cs, companion):
    M, l1, _l2 = companion
    w = r1cs.build_witness(M, l1)[:-1]
    ok, why = r1cs.satisfy(w)
    assert not ok and why == "witness_len"


def test_constant_one_convention_enforced(r1cs, companion, lb):
    M, l1, _l2 = companion
    w = r1cs.build_witness(M, l1)
    w_bad = list(w)
    w_bad[r1cs.IDX_ONE] = lb.ext(7)
    ok, why = r1cs.satisfy(w_bad)
    assert not ok and why == "one_not_one"


def test_extension_element_eigenvalues_satisfy(r1cs, lb):
    # Deg-11 extension eigenvalues through the full circuit path.
    e1 = lb.ext_from_coeffs([3, 1] + [0] * 9)
    e2 = lb.ext_from_coeffs([5, 0, 2] + [0] * 8)
    tr = lb.ext_add(e1, e2)
    det = lb.ext_mul(e1, e2)
    M = (lb.EXT_ZERO, lb.ext_neg(det), lb.EXT_ONE, tr)
    for lam in (e1, e2):
        ok, why = r1cs.enforce_lambda_spectrum(M, lam)
        assert ok, f"extension eigenvalue rejected: {why}"


# ----------------------------------------------------------------------
# The statement wire flip.
# ----------------------------------------------------------------------

def test_section3_lambda_wire_is_now_bound(stmt):
    obj = stmt.build_statement()
    s3 = [s for s in obj.sections if s.index == 3][0]
    wire = [w for w in s3.wires if w.name == "s3.eigenvalue_lambda"][0]
    assert wire.binding_status.value == "bound", (
        "wire expected BOUND via the research R1CS row; if reverted, "
        "revert deliberately with the R1CS module")
    assert "lambda_r1cs" in wire.note


def test_unbound_wire_set_no_longer_contains_lambda(stmt):
    obj = stmt.build_statement()
    names = {w.name for w in obj.unbound_wires()}
    assert "s3.eigenvalue_lambda" not in names


def test_strict_pin_count_unchanged(stmt):
    # The two K5 strict pins must be untouched by this flip.
    assert len(stmt.build_statement().open_pins()) == 2


def test_r1cs_report_renders(r1cs):
    text = r1cs.report()
    assert "5" in text and "char_eq" in text
