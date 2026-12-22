"""Pin the established I300 end-to-end figure (founder ruling, option B)."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
REC = ROOT / "dev" / "kun" / "kun_i300_figure_established.json"
DOC = ROOT / "docs" / "DECISIONS" / "KUN-E3-I300-FIGURE-ASSEMBLY-STATUS.md"


def test_record_numbers():
    r = json.loads(REC.read_text())
    assert r["marker"] == "I300_END_TO_END_FIGURE_ESTABLISHED_V4_ADOPTED_2128"
    assert r["verifier_version"] == "V-D"
    assert "Fiat-Shamir" in r["security_game"]
    assert r["config"]["adopted_query_count"] == 2128
    assert r["terms_bits"]["eps_prox"] == 8512.0
    assert abs(r["terms_bits"]["eps_FS"] - 1081.89) < 0.01
    assert r["terms_bits"]["eps_commit"] == 736
    assert abs(r["composed_bits"] - 736.0) < 0.01
    assert r["bottleneck"] == "eps_commit"


def test_theorem_path_is_kept_separate():
    r = json.loads(REC.read_text())
    tp = r["theorem_path_separate"]["assess_v2_T600_d34_adopted2128"]
    assert tp["min_queries_justified"] == 1842
    assert tp["outcome"] == "WITHIN_CAP"


def test_doc_carries_the_ruling_and_the_marker():
    t = DOC.read_text(encoding="utf-8")
    assert "I300-END-TO-END-FIGURE-ESTABLISHED-RULING" in t
    assert "I300_END_TO_END_FIGURE_ESTABLISHED_V4_ADOPTED_2128" in t
    assert "736.00" in t
    assert "I300-FIGURE-CORRECTION-COMMIT-BITS" in t
