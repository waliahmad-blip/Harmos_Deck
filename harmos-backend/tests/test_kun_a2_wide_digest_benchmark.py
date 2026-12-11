"""KUN A2 wide-digest benchmark tests."""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
PY_BENCH = BACKEND / "dev/kun/kun_wide_digest_benchmark.py"
RUST_BIN = BACKEND.parent / "harmos-kun-rs" / "target" / "debug" / "kun_wide_digest_benchmark"
A2_DOC = BACKEND / "docs/DECISIONS/KUN-Q300-WIDE-DIGEST-BENCHMARK.md"
ADV = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md"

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

def _module():
    spec = importlib.util.spec_from_file_location("kun_a2_bench", str(PY_BENCH))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod

def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")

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

def test_a2_doc_exists_and_is_honest():
    txt = _read(A2_DOC)
    assert "No production Q300 hash is selected" in txt
    assert "reviewed wide-state hash candidate remains open" in txt
    assert "Q300 red gates remain open" in txt
    assert "No red gate is flipped" in txt
    assert "NO_I300_END_TO_END_FIGURE_ESTABLISHED" in txt
    assert "verifier version and security game" in txt

def test_a2_doc_has_no_retired_token_family_names():
    low = _read(A2_DOC).lower()
    for tok in _retired_tokens():
        assert tok not in low, tok

def test_a2_doc_has_no_unfilled_markers():
    txt = _read(A2_DOC)
    for tok in _bad_tokens():
        assert tok not in txt, tok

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

def test_wide_digest_is_1024_bits_and_deterministic():
    mod = _module()
    a = mod.wide_digest(b"same")
    b = mod.wide_digest(b"same")
    c = mod.wide_digest(b"other")
    assert len(a) == 128
    assert a == b
    assert a != c

def test_odd_promotion_is_explicit_and_deterministic():
    mod = _module()
    leaves = [mod.leaf_wide(i) for i in range(3)]
    expected = mod.parent_wide(mod.parent_wide(leaves[0], leaves[1]), leaves[2])
    assert mod.merkle_root(3) == expected

def test_python_root_cli_shape():
    out = subprocess.run(
        [sys.executable, str(PY_BENCH), "root", "16"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert out.returncode == 0, out.stderr
    root = out.stdout.strip()
    assert len(root) == 256
    int(root, 16)

def test_python_bench_cli_json_shape():
    out = subprocess.run(
        [sys.executable, str(PY_BENCH), "bench", "16", "2"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert out.returncode == 0, out.stderr
    data = json.loads(out.stdout.strip())
    assert data["n"] == 16
    assert data["digest_bits"] == 1024
    assert data["repetitions"] == 2
    assert len(data["samples_ns"]) == 2
    assert len(data["root"]) == 256

def test_rust_root_parity():
    assert RUST_BIN.exists(), RUST_BIN
    mod = _module()
    for n in (1, 2, 3, 4, 8, 16, 32):
        out = subprocess.run(
            [str(RUST_BIN), "root", str(n)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert out.returncode == 0, out.stderr
        assert out.stdout.strip() == mod.merkle_root(n).hex(), n

def test_rust_bench_cli_json_shape():
    assert RUST_BIN.exists(), RUST_BIN
    mod = _module()
    out = subprocess.run(
        [str(RUST_BIN), "bench", "16", "2"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert out.returncode == 0, out.stderr
    data = json.loads(out.stdout.strip())
    assert data["n"] == 16
    assert data["digest_bits"] == 1024
    assert data["repetitions"] == 2
    assert len(data["samples_ns"]) == 2
    assert data["root"] == mod.merkle_root(16).hex()
