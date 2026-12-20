"""KUN E1/E2 sourced theorem locator tests."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
ADV = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md"
DOC = BACKEND / "docs/DECISIONS/KUN-E1-E2-THEOREM-LOCATOR-REGISTER.md"
STATUS = BACKEND / "docs/DECISIONS/KUN-E1-E2-PARAMETER-MAPPING-STATUS.md"
LOCATOR = BACKEND / "dev/kun/e1_e2_theorem_locator.json"
M3_TOOL = BACKEND / "dev/kun/fanin_gate.py"
M3_DOC = BACKEND / "docs/DECISIONS/KUN-M3-FANIN-GATE.md"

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

def _sha512(p: Path) -> str:
    return hashlib.sha512(p.read_bytes()).hexdigest()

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

def test_e1e2_files_exist():
    for p in (DOC, STATUS, LOCATOR, M3_TOOL, M3_DOC):
        assert p.exists(), p

def test_locator_schema_and_source_hashes():
    data = json.loads(_read(LOCATOR))
    assert data["schema"] == "kun/e1e2-theorem-locator/v1"
    assert data["status"] == "SOURCE_PRESENT_THEOREM_MAPPING_NOT_ESTABLISHED"
    assert data["no_figure_marker"] == "NO_I300_END_TO_END_FIGURE_ESTABLISHED"
    assert len(data["source_files"]) >= 10
    for rec in data["source_files"]:
        p = REPO / rec["rel"]
        assert p.exists(), rec["rel"]
        assert _sha512(p) == rec["sha512"], rec["rel"]
    ids = [x["id"] for x in data["theorem_locators"]]
    assert "E1-DEEP-FRI" in ids
    assert "E1-PROXIMITY-GAPS" in ids
    assert "E2-HABOECK" in ids
    for x in data["theorem_locators"]:
        assert x["status"] in ("NOT ESTABLISHED",) or x["status"].startswith("MAPPED")

def test_docs_are_honest():
    for p in (DOC, STATUS):
        txt = _norm(_read(p))
        phrases = [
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
            assert _norm(phrase) in txt, (p.name, phrase)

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
    for p in (DOC, STATUS, LOCATOR):
        low = _norm(_read(p)).lower()
        for tok in _retired_tokens():
            assert tok not in low, (p.name, tok)

def test_new_docs_have_no_unfilled_markers():
    for p in (DOC, STATUS, LOCATOR):
        txt = _norm(_read(p))
        for tok in _bad_tokens():
            assert tok not in txt, (p.name, tok)
