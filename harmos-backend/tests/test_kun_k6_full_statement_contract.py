"""Documentation and source-interface gates for the candidate full statement.

These checks do not prove statement semantics or cryptographic soundness.
"""

import ast
from pathlib import Path
from runpy import run_path

BACKEND = Path(__file__).resolve().parents[1]
ARCHITECTURE = BACKEND / "docs/DECISIONS/KUN-ARCHITECTURE.md"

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
