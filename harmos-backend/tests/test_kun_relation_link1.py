"""Link 1 tests (turn 35, Review-7 R1 link 1) — frozen.

The reverse direction is the mandate: identities on the trace domain
IMPLY a satisfying assignment (exhibited), violations NAME the failing
constraint, and the matrix wiring lives in the coefficient vectors
(demonstrated by the reorder-breaks-satisfaction witness pair).
"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND / "src"))

from harmos.lib.kun.relation_link1 import (  # noqa: E402
    R1CSConstraint, satisfy_constraint, polynomial_identity,
    reverse_direction, matrix_wiring_demo, link1_record,
)


def test_reverse_direction_honest_witness_exhibited():
    cons = [
        R1CSConstraint(lhs=(1, 0), rhs=(1, 0), out=2, name="x^2==z"),
        R1CSConstraint(lhs=(1, 0), rhs=(0, 1), out=3, name="x*y==p"),
    ]
    w = [5, 7, 25, 35]
    r = reverse_direction(cons, w)
    assert r["satisfying_assignment_exists"] is True
    assert r["witness_exhibited"] == w, (
        "the reverse proof must EXHIBIT the witness, not just claim it")
    assert r["failing_constraints"] == []


def test_reverse_direction_violation_names_the_constraint():
    cons = [
        R1CSConstraint(lhs=(1, 0), rhs=(1, 0), out=2, name="x^2==z"),
        R1CSConstraint(lhs=(1, 0), rhs=(0, 1), out=3, name="x*y==p"),
    ]
    w = [5, 7, 26, 35]  # z wrong by one
    r = reverse_direction(cons, w)
    assert r["satisfying_assignment_exists"] is False
    assert len(r["failing_constraints"]) == 1
    f = r["failing_constraints"][0]
    assert f["name"] == "x^2==z"
    assert f["claimed_out"] == 26 and f["actual_product"] == 25


def test_matrix_wiring_lives_in_coefficients():
    mw = matrix_wiring_demo()
    assert mw["witness_A_satisfies"] is True
    assert mw["witness_B_satisfies"] is False, (
        "the same entries reordered must FAIL the squaring gate — proving "
        "the wiring is the coefficient selection, not the values")
    assert "coefficient" in mw["conclusion"]


def test_identity_enumeration_covers_every_constraint():
    r = link1_record()
    assert len(r["identity_enumeration"]) == 3
    for ident in r["identity_enumeration"]:
        assert "== 0" in ident and "on H" in ident


def test_link1_record_end_to_end():
    r = link1_record()
    assert r["honest_witness"]["satisfying_assignment_exists"]
    assert r["honest_witness"]["witness_exhibited"] is not None
    assert not r["dishonest_witness"]["satisfying_assignment_exists"]
    assert r["dishonest_witness"]["failing_constraints"][0]["name"]
    assert "Link 2" in r["scope"]
    # the R1CS ONE-variable convention is on record (the turn-35 lesson:
    # '(x+y)*1' needs the constant as a witness variable)
    assert "ONE-variable" in r["witness_layout"] or "one," in r["witness_layout"]
