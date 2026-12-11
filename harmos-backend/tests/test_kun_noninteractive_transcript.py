"""KUN A3 exact transcript specification tests."""
from __future__ import annotations

import json
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
RUST = BACKEND.parent / "harmos-kun-rs"
ADV = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md"
TSPEC = BACKEND / "docs/DECISIONS/KUN-NONINTERACTIVE-TRANSCRIPT.md"
FSREG = BACKEND / "docs/DECISIONS/KUN-FS-REDUCTION-APPLICABILITY.md"
ORDER = BACKEND / "dev/kun/transcript_order.json"
M3_TOOL = BACKEND / "dev/kun/fanin_gate.py"
M3_DOC = BACKEND / "docs/DECISIONS/KUN-M3-FANIN-GATE.md"
CH_PY = BACKEND / "src/harmos/lib/kun/challenge_sites.py"
CH_RS = RUST / "src/challenge_sites.rs"
REGISTRY = BACKEND / "dev/kun/challenge_registry.json"

Q300_TAGS = [
    "q300-binding",
    "wide-digest",
    "noninteractive",
    "q300-profile",
    "alternatives",
]

RETIRED_PARTS = [
    ("ez", "kl"),
    ("groth", "16"),
    ("bn", "254"),
    ("k", "zg"),
    ("halo", "2"),
    ("pl", "onk"),
]

BAD_PARTS = [
    ("TO", "DO"),
    ("FIX", "ME"),
    ("X", "XX"),
    ("Not", "Implemented", "Error"),
]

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

def test_a3_files_exist():
    for p in (TSPEC, FSREG, ORDER, M3_TOOL, M3_DOC, CH_PY, CH_RS, REGISTRY):
        assert p.exists(), p

def test_transcript_doc_is_honest():
    txt = _norm(_read(TSPEC))
    phrases = [
        "NO_I300_END_TO_END_FIGURE_ESTABLISHED",
        "verifier version and security game",
        "Never average or max-pick across V-A/V-B/V-C/V-D",
        "No production Q300 hash is selected",
        "The reviewed wide-state hash candidate remains open",
        "Q300 red gates remain open",
        "No red gate is flipped",
        "does not prove a CMS19-style theorem applies to KUN",
        "does not establish a noninteractive forgery probability",
        "does not establish quantum work",
        "does not start a Q300 profile",
        "Every future landing block must call dev/kun/fanin_gate.py with --check",
    ]
    for phrase in phrases:
        assert _norm(phrase) in txt, phrase

def test_fs_register_is_honest():
    txt = _norm(_read(FSREG))
    phrases = [
        "NO_I300_END_TO_END_FIGURE_ESTABLISHED",
        "verifier version and security game",
        "Never average or max-pick across V-A/V-B/V-C/V-D",
        "NOT ESTABLISHED",
        "does not prove a CMS19-style theorem applies to KUN",
        "does not establish a noninteractive forgery probability",
        "does not establish quantum work",
        "Every future landing block must call dev/kun/fanin_gate.py with --check",
    ]
    for phrase in phrases:
        assert _norm(phrase) in txt, phrase

def test_transcript_order_json():
    data = json.loads(_read(ORDER))
    assert data["schema"] == "kun/noninteractive-transcript/v1"
    assert data["status"] == "SPECIFICATION_ONLY_NOT_ESTABLISHED"
    assert data["no_figure_marker"] == "NO_I300_END_TO_END_FIGURE_ESTABLISHED"
    assert data["exact_serialized_fields"][:7] == [
        "trace_count", "n0", "final_size", "q", "fold_factor", "root0", "rho"
    ]
    assert data["derived_not_on_wire"]["r"].startswith("derived from")
    roles = [x["role"] for x in data["challenge_order"]]
    assert roles == ["rho_base", "rho_q", "alpha_k"]
    assert "dev/kun/fanin_gate.py" in data["m3_hard_gate"]

def test_m1_challenge_dependency_present():
    py = _norm(_read(CH_PY))
    rs = _norm(_read(CH_RS))
    assert "def challenge" in py
    assert "pub fn challenge" in rs
    assert "pub fn rho_q" in rs
    assert "pub fn alpha" in rs
    registry = json.loads(_read(REGISTRY))
    assert registry["schema"] == "kun/challenge-sites/v1"

def test_m3_fanin_hard_gate_present():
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
    glyphs = [
        ("\U0001F7E2", "#16803c"),
        ("\U0001F7E1", "#b77900"),
        ("\U0001F534", "#c53030"),
        ("\U0001F7E3", "#6b46c1"),
    ]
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
    for p in (TSPEC, FSREG, ORDER):
        low = _norm(_read(p)).lower()
        for tok in _retired_tokens():
            assert tok not in low, (p.name, tok)

def test_new_docs_have_no_unfilled_markers():
    for p in (TSPEC, FSREG, ORDER):
        txt = _norm(_read(p))
        for tok in _bad_tokens():
            assert tok not in txt, (p.name, tok)
