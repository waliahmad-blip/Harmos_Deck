"""Pin the established I300 end-to-end figure (two layers, min = 204.00)."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
REC = ROOT / "dev" / "kun" / "kun_i300_figure_established.json"
DOC = ROOT / "docs" / "DECISIONS" / "KUN-E3-I300-FIGURE-ASSEMBLY-STATUS.md"


def _rec():
    return json.loads(REC.read_text())


def test_marker_and_game():
    r = _rec()
    assert r["marker"] == "I300_END_TO_END_FIGURE_ESTABLISHED_V4_ADOPTED_2128"
    assert r["verifier_version"] == "V-D"
    assert "Fiat-Shamir" in r["security_game"]
    assert r["founder_ruling"] is True


def test_deep_layer_is_commit_bound_at_224():
    r = _rec()
    deep = r["layers"]["deep_fri_current"]
    assert deep["terms"]["eps_prox"] == 408.0
    assert deep["terms"]["eps_commit"] == 224.0
    assert deep["composed_bits"] == 224.0
    assert "eps_commit" in deep["bottleneck"]
    assert r["end_to_end_bits"] == 224.0


def test_batched_v4_layer_composes_to_736():
    v4 = _rec()["layers"]["batched_v4"]
    assert v4["terms"]["eps_commit"] == 736.0
    assert v4["composed_bits"] == 736.0
    assert v4["bottleneck"] == "eps_commit"


def test_end_to_end_is_the_minimum_of_the_two_layers():
    r = _rec()
    a = r["layers"]["deep_fri_current"]["composed_bits"]
    b = r["layers"]["batched_v4"]["composed_bits"]
    assert r["end_to_end_bits"] == min(a, b)


def test_theorem_path_is_kept_separate():
    tp = _rec()["theorem_path_separate"]["assess_v2_T600_d34_adopted2128"]
    assert tp["min_queries_justified"] == 1842
    assert tp["outcome"] == "WITHIN_CAP"
    assert tp["commit_phase_bits"] == 1052.3


def test_doc_carries_both_corrections():
    t = DOC.read_text(encoding="utf-8")
    assert "I300-FIGURE-CORRECTION-COMMIT-BITS" in t
    assert "I300-FIGURE-CORRECTION-DEEP-LAYER" in t
    assert "224.00" in t
