"""Pin the Link-3 delta mapping: BCI+20 Thm 1.5, l = T-1, l*eps threshold."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
REC = ROOT / "dev" / "kun" / "kun_link3_delta_mapping.json"
PREP = ROOT / "docs" / "DECISIONS" / "KUN-LINK3-PREP.md"
from harmos.lib.kun.relation_link3 import create_proximity_linkage


def test_theorem_quote_carries_the_l_eps_threshold():
    r = json.loads(REC.read_text())
    raw = r["quotes"]["theorem_1_5_raw_extraction"]
    ascii_t = r["quotes"]["theorem_1_5_ascii_transcription"]
    # the RAW extraction is the evidence: it must name the theorem and the curve set
    assert "Theorem 1.5" in raw
    assert "curve(u)" in raw
    # the ASCII transcription is OUR reading (math glyphs are mangled in the PDF text)
    assert "l * eps" in ascii_t
    assert "Delta(f, V)" in ascii_t
    assert "Theorem 1.5" in r["source"]["locator"]
    assert len(r["source"]["sha256"]) == 64
    assert "U+FFFD" in r["quotes"]["note"]


def test_l_is_the_curve_degree_and_equals_the_relation_invariant():
    r = json.loads(REC.read_text())
    assert r["mapping"]["l_is_curve_degree"] is True
    assert "trace_count - 1" in r["mapping"]["l_expression"]
    # the code's own invariant agrees
    lk = create_proximity_linkage(4, 256, [[1]], b"c")
    assert lk.l_parameter == lk.trace_count - 1


def test_l_sum_is_recorded_as_not_l():
    r = json.loads(REC.read_text())
    assert "NOT the l" in r["resolves_l_sum"]["answer"]
    assert "prod_i l^(i)" in r["resolves_l_sum"]["why"]


def test_delta_conclusion_is_still_false():
    r = json.loads(REC.read_text())
    assert "delta_conclusion_delivered stays False" in r["still_missing"]


def test_prep_doc_carries_the_mapping():
    t = PREP.read_text(encoding="utf-8")
    assert "LINK3-DELTA-MAPPING" in t
    assert "l = T-1" in t
