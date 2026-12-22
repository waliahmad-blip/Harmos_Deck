"""Pin the E1 page-sourcing record (rate/alpha, eps_C form, eps_J)."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
REC = ROOT / "dev" / "kun" / "kun_e1_page_sourcing.json"
MAP = ROOT / "docs" / "DECISIONS" / "KUN-E1-THEOREM-MAPPING.md"


def test_record_has_the_eps_j_formula():
    r = json.loads(REC.read_text())
    q = r["eps_J"]["quote"]
    assert "(k+1)^2" in q and "rho^{7/2}" in q and "min(eta, sqrt(rho)/20)" in q
    assert "eps_U = n/q" in r["eps_J"]["eps_U"]


def test_record_carries_the_alpha_sqrt_and_the_eps_c_correction():
    r = json.loads(REC.read_text())
    assert "sqrt(1 + 1/(2m))" in r["rate_alpha"]["alpha"]
    assert "0.06250763" in r["rate_alpha"]["correction"]
    assert "(m + 1/2)^7" in r["eps_C_form"]["statement"]


def test_mapping_doc_carries_all_three_corrections():
    t = MAP.read_text(encoding="utf-8")
    assert "E1-PAGE-CORRECTIONS" in t
    assert "(k+1)^2" in t
    assert "sqrt(1 + 1/(2m))" in t
    assert "smooth-code transfer" in t
