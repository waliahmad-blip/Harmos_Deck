"""KUN M1 shared challenge-site registry tests."""
from __future__ import annotations

import json
import re
from pathlib import Path

from harmos.lib.kun import batched as kb
from harmos.lib.kun import challenge_sites as cs

BACKEND = Path(__file__).resolve().parents[1]
RUST = BACKEND.parent / "harmos-kun-rs"
ADV = BACKEND / "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md"
REGISTRY = BACKEND / "dev/kun/challenge_registry.json"
M1_DOC = BACKEND / "docs/DECISIONS/KUN-M1-CHALLENGE-SITES.md"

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

def test_registry_schema():
    data = json.loads(_read(REGISTRY))
    assert data["schema"] == "kun/challenge-sites/v1"
    assert data["primitive"] == "SHA-512 128-bit draw mod P"
    assert "kun/batch/rho" in data["tags"]
    assert "kun/batch/alpha" in data["tags"]
    assert "rho_base" in data["tags"]["kun/batch/rho"]["roles"]
    assert "rho_q" in data["tags"]["kun/batch/rho"]["roles"]

def test_python_challenge_sites_match_batched_wrapper():
    root0 = bytes([17]) * 64
    chain_root = bytes([23]) * 64
    idx0 = 7
    assert cs.P == kb.P
    # R2: the dispatcher routes rho to the v3 F_{p^11} draw, so coeff-0
    # of the dispatcher output is the ext draw's coeff-0, NOT the legacy
    # base-field draw. The base functions still exist (additive) and are
    # pinned against their own derivation below.
    import hashlib
    # rho_base/rho_q are the coeff-0 projections of the v2 F_{p^4} draws
    # (tag kun/batch/rho/v2): one sha512 digest split into four 16-byte
    # draws, coeff-0 = first 16 bytes BE mod P.
    d_rho = hashlib.sha512(cs.TAG_RHO_EXT + root0).digest()
    assert cs.rho_base(root0) == int.from_bytes(d_rho[0:16], "big") % cs.P
    d_rho_q = hashlib.sha512(cs.TAG_RHO_EXT + root0 + idx0.to_bytes(4, "big")).digest()
    assert cs.rho_q(root0, idx0) == int.from_bytes(d_rho_q[0:16], "big") % cs.P
    # dispatcher coeff-0 equals the v3 ext draw coeff-0
    assert kb._challenge(b"kun/batch/rho", root0)[0] == cs.rho_base_ext11(root0)[0]
    assert kb._challenge(b"kun/batch/rho", root0, idx0.to_bytes(4, "big"))[0] == cs.rho_q_ext11(root0, idx0)[0]
    # R2: the dispatcher routes rho/alpha to the v3 F_{p^11} draws
    # (11-tuples). The v2 F_{p^4} functions still exist (additive) but
    # are no longer what the dispatcher returns.
    assert cs.rho_base_ext11(root0) == kb._challenge(b"kun/batch/rho", root0)
    assert cs.rho_q_ext11(root0, idx0) == kb._challenge(
        b"kun/batch/rho", root0, idx0.to_bytes(4, "big")
    )
    assert cs.alpha_ext11(chain_root, 3) == kb._challenge(
        b"kun/batch/alpha", chain_root, (3).to_bytes(4, "big")
    )
    roots = [bytes([31 + k]) * 64 for k in range(4)]
    assert [cs.alpha_ext11(roots[k], k) for k in range(4)] == [
        kb._challenge(b"kun/batch/alpha", roots[k], k.to_bytes(4, "big"))
        for k in range(4)
    ]

def test_python_batched_wrapper_delegates():
    txt = _read(BACKEND / "src/harmos/lib/kun/batched.py")
    assert "from harmos.lib.kun import challenge_sites" in txt
    assert "return challenge_sites.challenge(*parts) % P" in txt

def test_rust_module_registered_and_wrappers_delegate():
    lib = _read(RUST / "src/lib.rs")
    assert "pub mod challenge_sites;" in lib
    assert "pub mod challenge_sites_v3;" in lib
    batched = _read(RUST / "src/batched.rs")
    assert "crate::challenge_sites_v3::rho_base_ext11" in batched
    assert "crate::challenge_sites_v3::alpha_ext11" in batched
    assert "crate::challenge_sites_v3::rho_q_ext11" in batched
    recursion = _read(RUST / "src/recursion.rs")
    assert "crate::challenge_sites_v3::alphas_ext11(&s.chain_roots)" in recursion
    assert "crate::challenge_sites_v3::rho_base_ext11" in recursion
    accumulate = _read(RUST / "src/accumulate.rs")
    assert "crate::challenge_sites_v3::alphas_ext11(&chain_roots)" in accumulate

def test_m1_doc_is_honest():
    txt = _norm(_read(M1_DOC))
    phrases = [
        "M1 shared challenge derivation module landed",
        "Q300 red gates remain open",
        "No production Q300 hash is selected",
        "No red gate is flipped",
        "NO_I300_END_TO_END_FIGURE_ESTABLISHED",
        "verifier version and security game",
        "Never average or max-pick across V-A/V-B/V-C/V-D",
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
    for p in (M1_DOC, REGISTRY):
        low = _norm(_read(p)).lower()
        for tok in _retired_tokens():
            assert tok not in low, (p.name, tok)

def test_new_docs_have_no_unfilled_markers():
    for p in (M1_DOC, REGISTRY):
        txt = _norm(_read(p))
        for tok in _bad_tokens():
            assert tok not in txt, (p.name, tok)
