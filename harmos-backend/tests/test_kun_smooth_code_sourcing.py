"""Pin the smooth-code sourcing record (the residual discharged by citation)."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
REC = ROOT / "dev" / "kun" / "kun_smooth_code_sourcing.json"
MAP = ROOT / "docs" / "DECISIONS" / "KUN-E1-THEOREM-MAPPING.md"


def test_record_carries_the_multiplicative_quotes():
    r = json.loads(REC.read_text())
    assert "2-smooth multiplicative group" in r["quotes"]["bci20_lemma_8_2"]
    assert "footnote" in r["quotes"]["bci20_footnote6"].lower() or "additive" in r["quotes"]["bci20_footnote6"]
    assert "smooth" in r["quotes"]["fri_icalp_smooth_remark"].lower()
    assert "multiplicative" in r["quotes"]["fri_icalp_applies_to"].lower()


def test_record_marks_the_residual_discharged():
    r = json.loads(REC.read_text())
    assert "DISCHARGED" in r["residual_status"]
    assert "no founder ruling required" in r["residual_status"].lower()


def test_mapping_doc_carries_the_discharge():
    t = MAP.read_text(encoding="utf-8")
    assert "SMOOTH-CODE-RESIDUAL-DISCHARGED" in t
    assert "2-smooth multiplicative group" in t
