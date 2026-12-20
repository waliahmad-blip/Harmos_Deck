"""Documentation and source-interface gates for the candidate full statement.

These checks do not prove statement semantics or cryptographic soundness.
"""

import ast
from pathlib import Path
from runpy import run_path

BACKEND = Path(__file__).resolve().parents[1]
ARCHITECTURE = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md"

INTERFACES = {
    "src/harmos/lib/kun/section1_operator.py": {"assemble_operator"},
    "src/harmos/lib/kun/r1cs.py": {"purity_constraints", "power_sums_constraints"},
    "src/harmos/lib/kun/section3_newton_r1cs.py": {"build_newton_r1cs", "verify_witness"},
    "src/harmos/lib/kun/section4_eigenpair_r1cs.py": {"build_eigenpair_r1cs", "verify_witness"},
    "src/harmos/lib/kun/section5_range_r1cs.py": {"build_range_r1cs", "verify_witness"},
    "src/harmos/lib/kun/section6_sos_r1cs.py": {"build_sos_r1cs", "verify_witness"},
}


def test_kun_k6_full_statement_contract_is_explicitly_candidate():
    text = ARCHITECTURE.read_text(encoding="utf-8")
    heading = "## CANDIDATE: KUN-I300 complete statement and theorem gates"
    assert text.count(heading) == 1
    section = text.split(heading, 1)[1]
    assert "**Status:** CANDIDATE." in section
    assert "KUN-I300-STATEMENT-GATE" in section
    assert "KUN-I300-FRI-THEOREM-GATE" in section
    assert "**Claim boundary:**" in section
    assert "No end-to-end I300 or Q300 strength is established" in section


def test_kun_k6_full_statement_contract_references_actual_source_interfaces():
    text = ARCHITECTURE.read_text(encoding="utf-8")
    for relative, required in INTERFACES.items():
        path = BACKEND / relative
        assert path.is_file()
        assert f"`{relative}`" in text
        tree = ast.parse(path.read_bytes(), filename=str(path))
        names = {
            node.name for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        assert required <= names
        for name in required:
            assert f"`{name}(" in text


def test_kun_k6_ledger_does_not_claim_complete_protocol_soundness():
    ledger = run_path(str(BACKEND / "dev/kun/k6_i300_ledger.py"))
    result = ledger["provisional_protocol_ledger"]()
    assert "fri_proximity" in result["missing_bounds"]
    assert result["complete_union_bound"] is None
    assert result["numerical_target_met"] is None
    assert not result["coverage_reference_supplied"]
    assert not result["cryptographic_proof_established"]

import pytest as _statement_pytest


@_statement_pytest.mark.parametrize(
    "diagonal,eigenvalue,tau_squared,expected",
    (
        (2.0, 1.0, 1.0, True),      # residual equals tau
        (1.5, 1.0, 1.0, True),      # residual is below tau
        (3.0, 1.0, 1.0, False),     # residual is above tau
        (1.0, 1.0, 0.0, True),      # zero residual and zero bound
        (2.0, 1.5, 0.25, True),     # lambda and tau are distinct
    ),
)
def test_kun_d100_non_strict_residual_boundaries(
    diagonal, eigenvalue, tau_squared, expected
):
    from harmos.lib.kun import section4_eigenpair_r1cs as section4

    dimension = 8
    matrix = [
        [complex(diagonal if i == j else 0, 0) for j in range(dimension)]
        for i in range(dimension)
    ]
    vectors = [
        [complex(1 if i == j else 0, 0) for j in range(dimension)]
        for i in range(dimension)
    ]
    eigenvalues = [eigenvalue] * dimension
    assignment = section4.witness_assignment(matrix, vectors, eigenvalues, tau_squared)
    assert section4.verify_witness(
        matrix, vectors, eigenvalues, tau_squared, assignment, tol=0.0
    ) is expected

@_statement_pytest.mark.parametrize("omega", (3, 5, 6))
@_statement_pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Term 9 sums set-bit positions instead of the natural logarithm",
)
def test_kun_term9_matches_natural_log_for_nonpowers(omega):
    import math

    from harmos.lib.kun.threshold import term_9_universe

    observed = term_9_universe(omega, 1.0, 1.0)
    assert math.isclose(observed, math.log(omega), rel_tol=1e-12, abs_tol=1e-12)


@_statement_pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="The local threshold gives equal values for omega two and three",
)
def test_kun_threshold_distinguishes_omega_two_and_three():
    from harmos.lib.kun.threshold import threshold_sum

    kwargs = {
        "hbar": 1.0,
        "omega_rho": 0.0,
        "rho": ((1 + 0j,),),
        "omega_S": 0.0,
        "lambdas": (1.0,),
        "t_planck": 1.0,
    }
    assert threshold_sum(omega=2, **kwargs) != threshold_sum(omega=3, **kwargs)


@_statement_pytest.mark.parametrize("omega", (1, 2, 4, 8, 2**64))
def test_kun_term9_matches_natural_log_for_power_of_two_examples(omega):
    import math

    from harmos.lib.kun.threshold import term_9_universe

    observed = term_9_universe(omega, 1.0, 1.0)
    assert math.isclose(observed, math.log(omega), rel_tol=1e-12, abs_tol=1e-12)
