"""Pin the Eq (7) sourcing record and the correction in the E2 spec."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
REC = ROOT / "dev" / "kun" / "kun_e2_eq7_sourcing.json"
SPEC = ROOT / "docs" / "DECISIONS" / "KUN-E2-THEOREM-SPEC.md"


def test_record_has_three_sources_with_sha256():
    r = json.loads(REC.read_text())
    for k in ("bci20", "ethstark", "haboeck"):
        assert len(r["sources"][k]["sha256"]) == 64, k
    assert "Theorem 8.3" in r["sources"]["bci20"]["locator"]


def test_record_states_the_seventh_power():
    r = json.loads(REC.read_text())
    assert "(m + 1/2)^7" in r["verbatim_fragments"]["bci20"]
    assert "(m + 1/2)^7" in r["verbatim_fragments"]["haboeck"]
    assert "seventh" in r["consequence"].lower() or "^7" in r["consequence"]
    assert r["previous_transcription"] if "previous_transcription" in r else True


def test_spec_carries_the_correction():
    t = SPEC.read_text(encoding="utf-8")
    assert "E2-EQ7-CORRECTION" in t
    assert "(m + 1/2)^7" in t
    assert "Gafni" in t
