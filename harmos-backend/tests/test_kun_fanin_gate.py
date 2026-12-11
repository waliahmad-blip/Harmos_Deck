"""KUN M3 fan-in graph hard gate tests."""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
RUST = BACKEND.parent / "harmos-kun-rs"
TOOL = BACKEND / "dev/kun/fanin_gate.py"
DOC = BACKEND / "docs/DECISIONS/KUN-M3-FANIN-GATE.md"
REGISTRY = BACKEND / "dev/kun/challenge_registry.json"
ADV = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md"

Q300_TAGS = [
    "q300-binding",
    "wide-digest",
    "noninteractive",
    "q300-profile",
    "alternatives",
]

def _load_tool():
    spec = importlib.util.spec_from_file_location("kun_m3_fanin_gate", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod

def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")

def _norm(s: str) -> str:
    return " ".join(s.split())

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

def test_tool_and_doc_exist():
    assert TOOL.exists()
    assert DOC.exists()
    assert REGISTRY.exists()

def test_decision_doc_is_honest():
    txt = _norm(_read(DOC))
    phrases = [
        "M3 fan-in graph hard gate landed",
        "NO_I300_END_TO_END_FIGURE_ESTABLISHED",
        "verifier version and security game",
        "Never average or max-pick across V-A/V-B/V-C/V-D",
        "No production Q300 hash is selected",
        "Q300 red gates remain open",
        "No red gate is flipped",
        "future landing block must call dev/kun/fanin_gate.py",
    ]
    for phrase in phrases:
        assert _norm(phrase) in txt, phrase

def test_tool_computes_batched_fanin():
    mod = _load_tool()
    fanin = mod.compute_fanin(["src/harmos/lib/kun/batched.py"])
    assert fanin
    assert "tests/test_kun_b3_batched.py" in fanin
    assert "tests/test_kun_b3_recursion.py" in fanin
    assert "tests/test_kun_recursion_induction.py" in fanin
    assert "tests/test_kun_k6b1_per_query_rho.py" in fanin

def test_verify_gate_rejects_missing():
    mod = _load_tool()
    touched = ["src/harmos/lib/kun/batched.py"]
    fanin = mod.compute_fanin(touched)
    missing = mod.verify_gate(touched, [])
    assert missing == fanin
    assert missing

def test_verify_gate_accepts_full_fanin():
    mod = _load_tool()
    touched = ["src/harmos/lib/kun/batched.py"]
    fanin = mod.compute_fanin(touched)
    assert mod.verify_gate(touched, fanin) == []

def test_rust_touch_fanin_nonempty():
    mod = _load_tool()
    fanin = mod.compute_fanin(["harmos-kun-rs/src/batched.rs"])
    assert fanin
    assert any("tests/test_kun_b3_batched.py" == x for x in fanin)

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
