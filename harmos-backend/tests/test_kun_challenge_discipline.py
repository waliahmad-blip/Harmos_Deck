#!/usr/bin/env python3
"""Challenge-function discipline tests (WP-3, 2026-12-09).

Pins: (1) the committed inventory JSON matches a live re-scan of the source
(drift alarm), (2) each derivation site's behavior reproduced independently,
(3) Poseidon2 holds zero executable challenge roles (advisor doctrine)."""

import ast
import hashlib
import json
import re
import sys
import os
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import harmos.lib.kun.batched as kb
from harmos.lib.kun.zk_blinding import derive_challenge, derive_challenge_stream
from harmos.lib.kun.fri_query.query_binding import (
    generate_query_indices, _verify_challenge_binding,
)
from harmos.lib.kun.merkle_auth.path_verification import (
    create_merkle_processor, TreePurpose,
)

ROOT = Path(__file__).resolve().parent.parent / "src" / "harmos" / "lib" / "kun"
INV = Path(__file__).resolve().parent.parent / "docs" / "DECISIONS" / "challenge_sites_inventory.json"


def _fn_src(relpath, name):
    src = (ROOT / relpath).read_text()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(src, node)
    return None


def _scan(seg):
    return {
        "sha512": seg.count("sha512"),
        "sha256": seg.count("sha256"),
        "blake3": seg.count("blake3"),
        "truncations": sorted(set(re.findall(r"$$\s*:\s*(\d+)\s*$$", seg))),
        "mod_P": bool(re.search(r"%\s*P\b", seg)),
    }


def _live_sites():
    sites = {}
    for rel, fn, key in [
        ("batched.py", "_challenge", "batched._challenge"),
        ("zk_blinding.py", "derive_challenge", "zk_blinding.derive_challenge"),
        ("zk_blinding.py", "derive_challenge_stream", "zk_blinding.derive_challenge_stream"),
        ("fri_query/query_binding.py", "_verify_challenge_binding", "query_binding.fs_recompute"),
        ("merkle_auth/path_verification.py", "_apply_domain_separation", "merkle_auth.domain_separation"),
    ]:
        sites[key] = _scan(_fn_src(rel, fn))
    p2 = (ROOT / "poseidon2_hb.py").read_text()
    sites["poseidon2_hb.module"] = {
        "blake3": p2.count("blake3"),
        "sha256": p2.count("sha256"),
        "challenge_mentions_lower": p2.lower().count("challenge"),
    }
    return sites


def _poseidon_challenge_cooccurrences():
    cooc = []
    state = {"doc": False}
    for py in sorted(ROOT.rglob("*.py")):
        state = {"doc": False}
        for i, line in enumerate(py.read_text().splitlines()):
            triples = line.count('"""')
            stripped = line.strip()
            noncode = state["doc"] or stripped.startswith("#")
            if ("poseidon" in line.lower() and "challenge" in line.lower()
                    and not noncode):
                cooc.append("%s:%d" % (py, i + 1))
            if triples:
                state["doc"] = (state["doc"] != (triples % 2 == 1))
    return cooc


# ── inventory drift pin ────────────────────────────────────────────

def test_inventory_matches_live_source():
    inv = json.loads(INV.read_text())
    assert _live_sites() == inv["sites"], (
        "challenge-site inventory drifted from live source — regenerate")


def test_poseidon_has_zero_executable_challenge_roles():
    inv = json.loads(INV.read_text())
    live = _poseidon_challenge_cooccurrences()
    assert live == inv["poseidon_challenge_cooccurrences"]
    assert len(live) == 0, (
        "Poseidon2 appears in executable challenge lines — doctrine violated: %r"
        % (live,))


# ── production FS challenge: batched._challenge ────────────────────

def test_batched_challenge_independent_recompute():
    # First-hand formula (audited): sha512(concat(parts))[:16] as BE int, mod P
    for parts in [(b"a", b"b"),
                  (b"kun/batch/alpha/v2", b"\x01" * 64, b"\x02" * 4)]:
        expect = int.from_bytes(hashlib.sha512(b"".join(parts)).digest()[:16], "big") % kb.P
        got = kb._challenge(*parts)
        assert got == expect, "production challenge derivation drifted"
    # R1: the rho tag yields the F_{p^4} ext draw (tag kun/batch/rho/v2),
    # one sha512 split 4x16 bytes mod P -- mirroring alpha_ext exactly.
    from harmos.lib.kun import challenge_sites as cs
    parts = (b"kun/batch/rho", b"\x00" * 64)
    d = hashlib.sha512(cs.TAG_RHO_EXT + b"\x00" * 64).digest()
    expect4 = tuple(int.from_bytes(d[i * 16:(i + 1) * 16], "big") % kb.P for i in range(4))
    assert kb._challenge(*parts) == expect4, "rho ext derivation drifted"


def test_batched_challenge_deterministic_domain_separated_in_range():
    seen = set()
    for k in range(20):
        c1 = kb._challenge(b"dom", str(k).encode())
        c2 = kb._challenge(b"dom", str(k).encode())
        assert c1 == c2                      # deterministic
        assert 0 <= c1 < kb.P                # field-reduced
        c3 = kb._challenge(b"other", str(k).encode())
        assert c3 != c1                      # domain-separated
        seen.add(c1)
    assert len(seen) == 20                   # no collisions across distinct inputs


# ── confidential-profile challenges: zk_blinding ───────────────────

def test_zk_challenge_stream_deterministic_distinct():
    s1 = derive_challenge_stream(b"prefix", b"nonce", 8)
    s2 = derive_challenge_stream(b"prefix", b"nonce", 8)
    assert s1 == s2, "stream must be deterministic"
    assert len(s1) == 8
    assert len(set(map(repr, s1))) == 8, "stream elements must be distinct"
    s3 = derive_challenge_stream(b"prefix2", b"nonce", 8)
    assert s1 != s3, "prefix must separate streams"
    # per-index derivation agrees with the stream's own pattern
    for i in range(8):
        assert derive_challenge(b"prefix", b"nonce", i) == s1[i]


# ── Link-7 scaffold FS recompute (sha256, scaffold-confined) ───────

def test_query_binding_fs_recompute_formula():
    ts = hashlib.sha256(b"ts-discipline").digest()
    batch = generate_query_indices(64, 2, 1, ts)
    for q in batch.queries:
        expect = hashlib.sha256(
            ts + b"query_binding" + q.index.to_bytes(4, "big")).digest()
        assert q.challenge_binding == expect
        assert _verify_challenge_binding(q.challenge_binding, q.index, ts)


# ── merkle domain separation (sha256, purpose/level tags) ──────────

def test_merkle_domain_separation_tags():
    node = hashlib.sha256(b"node").digest()
    p1 = create_merkle_processor(TreePurpose.FRI_LAYER)._apply_domain_separation(node, 0)
    p2 = create_merkle_processor(TreePurpose.COMMITMENT_BATCH)._apply_domain_separation(node, 0)
    p3 = create_merkle_processor(TreePurpose.FRI_LAYER)._apply_domain_separation(node, 1)
    assert p1 != p2 and p1 != p3


# ── poseidon2 module posture ───────────────────────────────────────

def test_poseidon2_rc_derivation_present_and_documented_candidate():
    text = (ROOT / "poseidon2_hb.py").read_text()
    assert "blake3" in text, "round constants must remain certified-blake3 derived"
    assert "CANDIDATE" in text.upper(), "module must declare candidate status"
