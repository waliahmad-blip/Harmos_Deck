"""KUN Q300 formal prep docs tests."""
from __future__ import annotations

import json
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
RUST = BACKEND.parent / "harmos-kun-rs"
ADV = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md"
INDEX = BACKEND / "docs/DECISIONS/KUN-Q300-FORMAL-PREP-INDEX.md"
DOCS = [
    BACKEND / "docs/DECISIONS/KUN-Q300-A1-BINDING-CHECKLIST.md",
    BACKEND / "docs/DECISIONS/KUN-Q300-A3-FS-REDUCTION-MATRIX.md",
    BACKEND / "docs/DECISIONS/KUN-Q300-A5-ALTERNATIVES-PIPELINE.md",
    BACKEND / "docs/DECISIONS/KUN-Q300-E3-FIGURE-ASSEMBLY-GATE.md",
    BACKEND / "docs/DECISIONS/KUN-Q300-EVIDENCE-TO-GREEN-MATRIX.md",
]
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

def test_formal_prep_docs_exist():
    assert INDEX.exists()
    for p in DOCS:
        assert p.exists(), p

def test_index_is_honest():
    txt = _norm(_read(INDEX))
    phrases = [
        "NO_I300_END_TO_END_FIGURE_ESTABLISHED",
        "Every future figure must cite verifier version and security game",
        "Never average or max-pick across V-A/V-B/V-C/V-D",
        "No production Q300 hash is selected",
        "The reviewed wide-state hash candidate remains open",
        "Q300 red gates remain open",
        "No red gate is flipped",
        "does not start a Q300 profile",
    ]
    for phrase in phrases:
        assert _norm(phrase) in txt, phrase

def test_all_formal_prep_docs_have_version_discipline():
    for p in DOCS:
        txt = _norm(_read(p))
        assert "NO_I300_END_TO_END_FIGURE_ESTABLISHED" in txt, p.name
        assert "verifier version and security game" in txt, p.name
        assert "Never average or max-pick across V-A/V-B/V-C/V-D" in txt, p.name

def test_q300_red_gates_remain_red():
    red = _red_tags()
    for tag in Q300_TAGS:
        assert tag in red, tag

def test_m1_dependency_exists():
    assert (BACKEND / "src/harmos/lib/kun/challenge_sites.py").exists()
    assert (RUST / "src/challenge_sites.rs").exists()
    data = json.loads(_read(REGISTRY))
    assert data["schema"] == "kun/challenge-sites/v1"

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

def test_formal_prep_docs_have_no_retired_token_family_names():
    for p in [INDEX] + DOCS:
        low = _norm(_read(p)).lower()
        for tok in _retired_tokens():
            assert tok not in low, (p.name, tok)

def test_formal_prep_docs_have_no_unfilled_markers():
    for p in [INDEX] + DOCS:
        txt = _norm(_read(p))
        for tok in _bad_tokens():
            assert tok not in txt, (p.name, tok)
