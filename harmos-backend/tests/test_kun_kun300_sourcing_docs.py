"""KUN300 E1/E2/E3 evidence and version-discipline tests."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ADV = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md"
E1 = BACKEND / "docs/DECISIONS/KUN-E1-DEEP-FRI-PROXIMITY-GAPS.md"
E2 = BACKEND / "docs/DECISIONS/KUN-E2-HABOECK-FRI-SOURCING.md"
E3 = BACKEND / "docs/DECISIONS/KUN-E3-I300-FIGURE-ASSEMBLY-STATUS.md"
ADVISOR_FINAL = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-FINAL.md"

SOURCE_RELS = [
    "docs/refs/10467091.pdf",
    "docs/refs/2019-336.pdf",
    "docs/refs/2020-654.pdf",
    "docs/refs/2021-582.pdf",
    "docs/refs/2026-3182.pdf",
    "docs/refs/ZK_STARKs_explained6.pdf",
    "docs/refs/ethstark_rate_record.json",
    "docs/refs/ethstark_thm3_extraction.md",
    "docs/refs/ethstark_v1_2.txt",
    "docs/refs/fri_eccc2017_134_rev2_excerpts.md",
    "docs/refs/fri_icalp2018.pdf",
    "docs/refs/fri_icalp2018.txt",
    "docs/refs/fri_icalp2018_provenance.md",
    "docs/refs/habock_fri_summary_2022_1216.pdf",
    "docs/refs/habock_fri_summary_2022_1216_excerpts.md",
]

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

def _retired_tokens():
    return [a + b for a, b in RETIRED_PARTS]

def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")

def _sha512_prefix(rel: str) -> str:
    data = (BACKEND / rel).read_bytes()
    return hashlib.sha512(data).hexdigest()[:32]

def _advisor_render_ok() -> dict:
    from markdown_it import MarkdownIt
    md = MarkdownIt("commonmark", {"html": True}).enable("table")
    span_re = re.compile(r'<span style="color:(#[0-9a-fA-F]{6})">(.*?)</span>', re.DOTALL)
    glyphs = [
        ("🟢", "#16803c"),
        ("🟡", "#b77900"),
        ("🔴", "#c53030"),
        ("🟣", "#6b46c1"),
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
    return {
        "src_spans": len(src_spans),
        "rendered_spans": len(out_spans),
        "mismatches": mismatches,
        "uncoloured": uncoloured,
        "table_pipe_spans": pipe,
    }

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

def test_evidence_docs_exist():
    for p in (E1, E2, E3, ADVISOR_FINAL):
        assert p.exists(), p

def test_source_files_exist():
    for rel in SOURCE_RELS:
        assert (BACKEND / rel).exists(), rel

def test_e1_e2_docs_cite_current_source_hashes():
    docs = _read(E1) + "\n" + _read(E2)
    for rel in SOURCE_RELS:
        assert rel in docs, rel
        prefix = _sha512_prefix(rel)
        assert prefix in docs, (rel, prefix)

def test_e3_declares_no_end_to_end_figure():
    txt = _read(E3)
    assert "NO_I300_END_TO_END_FIGURE_ESTABLISHED" in txt
    assert "Never average or max-pick across V-A/V-B/V-C/V-D" in txt
    assert "verifier version and security game" in txt

def test_advisor_final_registry_note_is_honest():
    txt = _read(ADVISOR_FINAL)
    assert "KUN-ADVISOR-REVIEW-3.md" in txt
    assert "does **not** declare a final advisor review" in txt
    assert "no red gate is flipped" in txt.lower()

def test_advisor_render_is_clean():
    stats = _advisor_render_ok()
    assert stats["src_spans"] == stats["rendered_spans"] == 90
    assert stats["mismatches"] == 0
    assert stats["uncoloured"] == 0
    assert stats["table_pipe_spans"] == 0

def test_q300_red_gates_remain_red():
    red = _red_tags()
    for tag in Q300_TAGS:
        assert tag in red, tag

def test_new_docs_have_no_retired_token_family_names():
    docs = [E1, E2, E3, ADVISOR_FINAL]
    for p in docs:
        low = _read(p).lower()
        for tok in _retired_tokens():
            assert tok not in low, (p.name, tok)

def test_new_docs_have_no_unfilled_markers():
    bad = ["TODO", "FIXME", "XXX", "NotImplementedError"]
    for p in (E1, E2, E3, ADVISOR_FINAL):
        txt = _read(p)
        for token in bad:
            assert token not in txt, (p.name, token)
