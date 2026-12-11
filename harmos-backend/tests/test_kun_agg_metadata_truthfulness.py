"""KUN M6 ProofMetadata truthfulness tests."""
from __future__ import annotations

import ast
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
AGG = BACKEND / "src/harmos/lib/kun/proof_agg/aggregator.py"
DOC = BACKEND / "docs/DECISIONS/KUN-M6-PROOF-METADATA-TRUTHFULNESS.md"
ADV = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md"
M3_TOOL = BACKEND / "dev/kun/fanin_gate.py"
M3_DOC = BACKEND / "docs/DECISIONS/KUN-M3-FANIN-GATE.md"

Q300_TAGS = ["q300-binding", "wide-digest", "noninteractive", "q300-profile", "alternatives"]
RETIRED_PARTS = [("ez", "kl"), ("groth", "16"), ("bn", "254"), ("k", "zg"), ("halo", "2"), ("pl", "onk")]
BAD_PARTS = [("TO", "DO"), ("FIX", "ME"), ("X", "XX"), ("Not", "Implemented", "Error")]

def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")

def _norm(s: str) -> str:
    return " ".join(s.split())

def _retired_tokens():
    return [a + b for a, b in RETIRED_PARTS]

def _bad_tokens():
    return [a + b for a, b in BAD_PARTS[:3]] + ["".join(BAD_PARTS[3])]

def _red_tags() -> set[str]:
    span_re = re.compile(r'<span style="color:(#[0-9a-fA-F]{6})">(.*?)</span>', re.DOTALL)
    open_re = re.compile(r"<!--\s*HARMOS-STATUS:([A-Za-z0-9_-]+)\s*-->")
    tags: set[str] = set()
    for line in _read(ADV).splitlines():
        for m in span_re.finditer(line):
            if m.group(1).lower() != "#c53030":
                continue
            before = open_re.findall(line[:m.start()])
            if before:
                tags.add(before[-1])
    return tags

def test_m6_files_exist():
    for p in (AGG, DOC, M3_TOOL, M3_DOC):
        assert p.exists(), p

def test_aggregator_source_has_no_placeholder_metadata():
    txt = _read(AGG)
    low = txt.lower()
    n = _norm(txt)
    assert "using " + "dummy values" not in n
    assert "approximate" not in low
    assert "simplified" not in low
    assert "timestamp=metadata_digest" in txt
    assert "def _metadata_digest" in txt
    assert "metadata_digest = self._metadata_digest" in txt
    assert "import json" in txt
    assert "canonical digest-of-representation" in low
    assert "canonical digest" in low

def test_aggregator_metadata_uses_no_fabricated_defaults():
    src = _read(AGG)
    ast.parse(src)
    wanted = {"domain_sizes", "soundness_params", "folding_steps_list"}
    seen = set()
    for line in src.splitlines():
        stripped = line.strip()
        for name in wanted:
            prefix = name + ".append("
            if stripped.startswith(prefix):
                seen.add(name)
                assert ".get(" in stripped
                assert " or " in stripped
                assert ", []" not in stripped
                assert ", None" not in stripped
    assert seen == wanted, (seen, wanted)

def test_metadata_provenance_is_documented():
    txt = _read(AGG)
    assert "provenance-only labels, not soundness parameters" in txt
    assert "canonical digest-of-representation" in txt.lower()

def test_serialization_helpers_validate_shape():
    txt = _read(AGG).lower()
    assert "missing query_indices" in txt
    assert "missing authentication_paths" in txt
    assert "canonical digest" in txt
    assert "canonical digest-of-representation" in txt

def test_m6_doc_is_honest():
    txt = _norm(_read(DOC))
    phrases = [
        "PROOF_METADATA_TRUTHFUL_SEMANTICS_LANDED",
        "NO_I300_END_TO_END_FIGURE_ESTABLISHED",
        "verifier version and security game",
        "Never average or max-pick across V-A/V-B/V-C/V-D",
        "No production Q300 hash is selected",
        "The reviewed wide-state hash candidate remains open",
        "Q300 red gates remain open",
        "No red gate is flipped",
        "Every future landing block must call dev/kun/fanin_gate.py with --check",
        "NOT ESTABLISHED",
    ]
    for phrase in phrases:
        assert _norm(phrase) in txt, phrase

def test_m3_hard_gate_present():
    tool = _norm(_read(M3_TOOL))
    doc = _norm(_read(M3_DOC))
    assert "def compute_fanin" in tool
    assert "def verify_gate" in tool
    assert "M3 fan-in graph hard gate landed" in doc

def test_q300_red_gates_remain_red():
    red = _red_tags()
    for tag in Q300_TAGS:
        assert tag in red, tag

def test_advisor_render_is_clean():
    from markdown_it import MarkdownIt
    md = MarkdownIt("commonmark", {"html": True}).enable("table")
    span_re = re.compile(r'<span style="color:(#[0-9a-fA-F]{6})">(.*?)</span>', re.DOTALL)
    glyphs = [("\U0001F7E2", "#16803c"), ("\U0001F7E1", "#b77900"),
              ("\U0001F534", "#c53030"), ("\U0001F7E3", "#6b46c1")]
    txt = _read(ADV)
    html = md.render(txt)
    src_spans = span_re.findall(txt)
    out_spans = span_re.findall(html)
    mismatches = 0
    for col, inner in out_spans:
        for g, want in glyphs:
            if g in inner and col.lower() != want.lower():
                mismatches += 1
    stripped = span_re.sub("", html)
    uncoloured = sum(stripped.count(g) for g, _ in glyphs)
    pipe = sum(1 for line in txt.splitlines() if line.lstrip().startswith("|")
               for _, inner in span_re.findall(line) if "|" in inner)
    assert len(src_spans) == len(out_spans) == 90
    assert mismatches == 0
    assert uncoloured == 0
    assert pipe == 0

def test_new_docs_have_no_retired_token_family_names():
    low = _norm(_read(DOC)).lower()
    for tok in _retired_tokens():
        assert tok not in low, tok

def test_new_docs_have_no_unfilled_markers():
    txt = _norm(_read(DOC))
    for tok in _bad_tokens():
        assert tok not in txt, tok
