"""Pin the established I300 end-to-end figure.

KUN-FL L5: BOTH layers now consume the FULL F_{FP^34} element. The deep layer is
commit-bound at 736.0 (the R6 ladder raises proximity to 760.0) and
batched_v4 is commit-bound at 736.0, so the end-to-end figure is
min(736.0, 736.0) = 736.0.
"""
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
REC = ROOT / "dev" / "kun" / "kun_i300_figure_established.json"
DOC = ROOT / "docs" / "DECISIONS" / "KUN-E3-I300-FIGURE-ASSEMBLY-STATUS.md"

# the alphabet the code actually CONSUMES (measured, not a label)
# KUN-FL L5: the installed deep and v4 folds consume the FULL F_{FP^34} element
# (34 coefficients), so the consumed alphabet is 34*log2(FP), not log2(FP).
MEASURED_ALPHABET_BITS = 34 * math.log2(3221225473)


def _rec():
    return json.loads(REC.read_text())


def test_marker_and_game():
    r = _rec()
    assert r["marker"] == "I300_END_TO_END_FIGURE_ESTABLISHED_V4_ADOPTED_2128"
    assert r["verifier_version"] == "V-D"
    assert "Fiat-Shamir" in r["security_game"]
    assert r["founder_ruling"] is True


def test_deep_layer_is_proximity_bound_at_the_installed_alphabet():
    r = _rec()
    deep = r["layers"]["deep_fri_current"]
    assert deep["terms"]["eps_prox"] == 1040.0
    assert deep["terms"]["eps_commit"] == 1000.0
    assert abs(deep["config"]["challenge_bits"] - MEASURED_ALPHABET_BITS) < 1e-9
    assert abs(deep["terms"]["eps_FS"] - (MEASURED_ALPHABET_BITS + 24 - 16)) < 1e-9
    assert abs(deep["composed_bits"] - min(deep["terms"]["eps_prox"],
                                           deep["terms"]["eps_FS"],
                                           deep["terms"]["eps_commit"])) < 1e-6
    assert deep["composed_bits"] == 1000.0
    assert "eps_commit" in deep["bottleneck"]
    assert abs(r["end_to_end_bits"] - deep["composed_bits"]) < 1e-6


def test_batched_v4_layer_is_commit_bound_and_consumes_the_full_draw():
    v4 = _rec()["layers"]["batched_v4"]
    assert v4["terms"]["eps_commit"] == 1000.0
    assert v4["config"]["draw_space_bits"] == 1073.888725
    assert abs(v4["config"]["consumed_alphabet_bits"] - MEASURED_ALPHABET_BITS) < 1e-9
    assert abs(v4["terms"]["eps_FS"] - (MEASURED_ALPHABET_BITS + 24 - 16)) < 1e-9
    assert abs(v4["config"]["consumed_alphabet_bits"] - v4["config"]["draw_space_bits"]) < 1e-6
    assert v4["bottleneck"] == "eps_commit"


def test_no_quoted_alphabet_exceeds_the_measured_one():
    r = _rec()
    for name, layer in r["layers"].items():
        cfg = layer["config"]
        for key in ("challenge_bits", "consumed_alphabet_bits"):
            if key in cfg:
                assert cfg[key] <= MEASURED_ALPHABET_BITS + 1e-6, (name, key, cfg[key])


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
    assert "VOID" in tp["caveat"]


def test_doc_carries_both_corrections():
    t = DOC.read_text(encoding="utf-8")
    assert "I300-FIGURE-CORRECTION-COMMIT-BITS" in t
    assert "I300-FIGURE-CORRECTION-DEEP-LAYER" in t
    assert "224.00" in t


def test_doc_carries_the_coeff0_correction():
    t = DOC.read_text(encoding="utf-8")
    assert "I300-FIGURE-CORRECTION-COEFF0" in t
    assert "39.585" in t
