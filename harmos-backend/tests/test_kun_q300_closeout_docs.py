"""KUN Q300 closeout dossier tests."""
from __future__ import annotations

import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ADV = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md"
CLOSEOUT = BACKEND / "docs/DECISIONS/KUN-Q300-CLOSEOUT-PLAN.md"
TRANSCRIPT = BACKEND / "docs/DECISIONS/KUN-Q300-TRANSCRIPT-RESEARCH.md"
ALTERNATIVES = BACKEND / "docs/DECISIONS/KUN-Q300-ALTERNATIVES-PLAN.md"
A2_DOC = BACKEND / "docs/DECISIONS/KUN-Q300-WIDE-DIGEST-BENCHMARK.md"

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

def test_closeout_docs_exist():
    for p in (CLOSEOUT, TRANSCRIPT, ALTERNATIVES):
        assert p.exists(), p

def test_closeout_plan_is_honest():
    txt = _norm(_read(CLOSEOUT))
    phrases = [
        "No production Q300 hash is selected",
        "reviewed wide-state hash candidate remains open",
        "Q300 red gates remain open",
        "No red gate is flipped",
        "NO_I300_END_TO_END_FIGURE_ESTABLISHED",
        "verifier version and security game",
        "Never average or max-pick across V-A/V-B/V-C/V-D",
    ]
    for phrase in phrases:
        assert _norm(phrase) in txt, phrase

def test_transcript_doc_is_research_only():
    txt = _norm(_read(TRANSCRIPT))
    phrases = [
        "does not prove a CMS19-style theorem applies to KUN",
        "does not establish a noninteractive forgery probability",
        "does not establish quantum work",
        "No Poseidon2 challenge role",
        "SHA-512 128-bit draws mod P",
        "NO_I300_END_TO_END_FIGURE_ESTABLISHED",
    ]
    for phrase in phrases:
        assert _norm(phrase) in txt, phrase

def test_alternatives_doc_has_equal_security_rule():
    txt = _norm(_read(ALTERNATIVES))
    phrases = [
        "equal justified security",
        "WHIR",
        "STIR",
        "BaseFold",
        "NOT ESTABLISHED",
        "NO_I300_END_TO_END_FIGURE_ESTABLISHED",
    ]
    for phrase in phrases:
        assert _norm(phrase) in txt, phrase

def test_a2_benchmark_doc_still_says_no_production_hash():
    txt = _norm(_read(A2_DOC))
    phrases = [
        "No production Q300 hash is selected",
        "reviewed wide-state hash candidate remains open",
        "No red gate is flipped",
    ]
    for phrase in phrases:
        assert _norm(phrase) in txt, phrase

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
    for p in (CLOSEOUT, TRANSCRIPT, ALTERNATIVES):
        low = _norm(_read(p)).lower()
        for tok in _retired_tokens():
            assert tok not in low, (p.name, tok)

def test_new_docs_have_no_unfilled_markers():
    for p in (CLOSEOUT, TRANSCRIPT, ALTERNATIVES):
        txt = _norm(_read(p))
        for tok in _bad_tokens():
            assert tok not in txt, (p.name, tok)
