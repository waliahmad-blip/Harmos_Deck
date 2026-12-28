#!/usr/bin/env python3
"""Advisor gate runner: deterministic re-check of the KUN soundness chain.

A-checks: code facts the proof relies on (fri.py + batched.py).
B-checks: constants and the ladder of S17/S24/S25 from the exact rate.
C-checks: empirical paired-support detection (S21, c = 1).
D-checks: the statement-binding contract points (S16/S4C).

  PYTHONPATH=src .venv/bin/python dev/kun/advisor_gate.py
  PYTHONPATH=src .venv/bin/python dev/kun/advisor_gate.py --sign
"""
from __future__ import annotations
import datetime
import hashlib
import json
import math
import pathlib
import random
import sys

BACKEND = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND / "src"))
from harmos.lib.kun import fri as F  # noqa: E402
from harmos.lib.kun import batched as kb  # noqa: E402
sys.path.append(str(pathlib.Path(__file__).resolve().parent))
from k6_i300_budget_calculator import assess_v2  # noqa: E402
from k6_i300_budget_calculator import ADOPTED_Q300_COUNT as _ADOPTED_Q300  # noqa: E402
from harmos.lib.kun import profile_registry as pr  # noqa: E402
from harmos.lib.kun.relation_link3 import link3_record as _link3_record  # noqa: E402
from harmos.lib.kun.relation_link3 import full_opening_record as _fo_record  # noqa: E402
from harmos.lib.kun.relation_link4 import link4_composition_record as _l4compose  # noqa: E402
from harmos.lib.kun import ext_field34 as _ef34  # noqa: E402
from harmos.lib.kun import wide_digest1536 as _w1536  # noqa: E402

DRAFT = BACKEND / "docs" / "DECISIONS" / "KUN-E1-R5-CORRECTIVE-REVIEW.md"
LEDGER = BACKEND / "docs" / "DECISIONS" / "KUN-ADVISOR-REVIEW-3.md"
FP = F.FP
P = kb.P
res: list[tuple[str, bool]] = []


def chk(name: str, ok: bool, detail: str = "") -> None:
    res.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + detail) if detail else ""))


fri_src = (BACKEND / "src/harmos/lib/kun/fri.py").read_text()
bat_src = (BACKEND / "src/harmos/lib/kun/batched.py").read_text()

# --- A: code facts ---
chk("A1 verify_deep binds qr0.v1 to _horner(coeffs, dom_e[z])",
    "qr0.v1 != _horner(coeffs, dom_e[z])" in fri_src)
chk("A2 verify_deep binds qr0.v2 to _horner(coeffs, dom_e[qr0.idx2])",
    "qr0.v2 != _horner(coeffs, dom_e[qr0.idx2])" in fri_src)
chk("A3 fp_from_bytes is a streaming mod-FP reduction",
    "v = (v * 256 + byte) % FP" in fri_src)
chk("A4 deep digest is the live HARMOS-W2304 (320 bytes); legacy _sha_r4 still 128", len(F._sha(b"x" * 64)) == 320 and len(F._sha_r4(b"x" * 64)) == 128, "sha=%d r4=%d" % (len(F._sha(b"x" * 64)), len(F._sha_r4(b"x" * 64))))
chk("A5 batched _decompose requires r >= 2", "if x != 1 or r < 2:" in bat_src)
chk("A6 batched _enc is 4-byte little", 'x.to_bytes(4, "little")' in bat_src)
chk("A7 batched level contract len(levels)+2 == r",
    "len(qp.levels) + 2 != r" in bat_src)
chk("A8 batched last_level root check",
    "merkle_levels([_leafk(v) for v in qp.last_level])[-1][0] != qp.chain_roots[r - 1]" in bat_src)
chk("A9 batched full tail fold check",
    "_fold(qp.last_level, alpha_last, f) != qp.terminal_values" in bat_src)
chk("A10 deep statement binding present",
    "deep_statement_commitment_base(list(proof.deep_evals)) != statement_root" in fri_src)
chk("A11 deep S14 folded constancy present",
    "any(v != proof.folded_values[0] for v in proof.folded_values)" in fri_src)

# --- B: arithmetic ---
rate = -math.log2(817 / 1024)
chk("B1 rate = 0.32581 bits/query", abs(rate - 0.32580773) < 1e-6, "%.8f" % rate)
bias = 1024 - math.log2(FP)
chk("B2 mod-FP bias = 2^-992.42", abs(bias - 992.42) < 0.01, "%.2f" % bias)
chk("B3 two-adicity T_max ~ 341541", abs(1048576 * rate - 93 - 341541) < 5)
chk("B5 grinding shift +285 queries at w=93",
    all((math.ceil((T + 93) / rate) - math.ceil(T / rate)) in (285, 286)
        for T in (300, 500, 1000, 10000, 100000)))
chk("B6 bias threshold 992", abs(bias - 992.42) < 0.01)
chk("B7 batched additive term 2^-326.9",
    abs(math.log2(4 * 16 * 256) - 11 * math.log2(P) + 326.88) < 0.05)


def ladder(T: int, w: int = 93, s: int = 16):
    q = math.ceil((T + w) / rate)
    n0 = 1
    while n0 < q:
        n0 <<= 1
    m = s * n0
    t = int(math.log2(n0))
    d = math.ceil((T + w + math.log2(t * m)) / math.log2(P))
    return q, n0, d


ROWS = [
    (300, 1207, 2048, 14),
    (500, 1821, 2048, 20),
    (1000, 3355, 4096, 36),
    (2000, 6425, 8192, 69),
    (3000, 9494, 16384, 101),
    (5000, 15632, 16384, 166),
    (10000, 30979, 32768, 327),
    (20000, 61672, 65536, 650),
    (50000, 153751, 262144, 1618),
    (100000, 307215, 524288, 3231),
    (200000, 614145, 1048576, 6458),
]
for T, q0, n0_0, d0 in ROWS:
    q, n0, d = ladder(T)
    chk("B4 ladder T=%d -> q=%d n0=%d deg=%d" % (T, q, n0, d),
        (q, n0, d) == (q0, n0_0, d0), "computed %d %d %d" % (q, n0, d))

# --- D: commit-phase ceiling (S37/S38) ---
# The commit-phase algebraic term 3*|L^(0)|/|F| is a FIXED cost: raising the query
# count shrinks only the per-query term (Review-5 composition rule). These checks
# pin the ceiling at the current challenge field and the extension degree needed
# to clear it for a 600-bit classical (300-bit quantum) target.
_d319 = assess_v2(319, log2_field=11 * math.log2(P))
_d320 = assess_v2(320, log2_field=11 * math.log2(P))
_d600 = assess_v2(600, log2_field=11 * math.log2(P))
_d600_20 = assess_v2(600, log2_field=20 * math.log2(P))
_d600_21 = assess_v2(600, log2_field=21 * math.log2(P))
chk("D1 T=319 WITHIN_CAP at d=11 (classical ceiling is 319 bits)",
    _d319.get("outcome") == "WITHIN_CAP" and _d319.get("min_queries_justified") == 987,
    "%s q=%s" % (_d319.get("outcome"), _d319.get("min_queries_justified")))
chk("D2 T=320 NOT_CERTIFIABLE at d=11 (commit-phase caps the figure)",
    _d320.get("outcome") == "NOT_CERTIFIABLE",
    str(_d320.get("outcome")))
chk("D3 commit_phase_bits == 319.29 at d=11",
    abs(float(_d319.get("commit_phase_bits")) - 319.29) < 0.02,
    str(_d319.get("commit_phase_bits")))
chk("D4 T=600 NOT_CERTIFIABLE at d=11 (300-bit quantum unreachable here)",
    _d600.get("outcome") == "NOT_CERTIFIABLE",
    str(_d600.get("outcome")))
chk("D5 T=600 d=20 still NOT_CERTIFIABLE (598.19 commit-phase bits < 600)",
    _d600_20.get("outcome") == "NOT_CERTIFIABLE",
    str(_d600_20.get("outcome")))
chk("D6 T=600 d=21 clears the ceiling: EXCEEDS_CAP at min_queries 1842",
    _d600_21.get("outcome") == "EXCEEDS_CAP"
    and _d600_21.get("min_queries_justified") == 1842,
    "%s q=%s" % (_d600_21.get("outcome"), _d600_21.get("min_queries_justified")))


_cpb = float(_d319.get("commit_phase_bits"))
chk("D7 registry ceiling constants match the calculator at d=11",
    abs(pr.COMMIT_PHASE_CEILING_BITS_AT_D11 - _cpb) < 0.01
    and abs(pr.QUANTUM_CEILING_BITS_AT_D11 - _cpb / 2.0) < 0.01
    and pr.Q300_QUANTUM_TARGET_BITS == 300,
    "registry %.3f/%.3f vs calc %.2f/%.2f"
    % (pr.COMMIT_PHASE_CEILING_BITS_AT_D11, pr.QUANTUM_CEILING_BITS_AT_D11,
       _cpb, _cpb / 2.0))
_blk = pr.q300_allowlist_blocker()
chk("D8 KUN-Q300-EXP claim WITHDRAWN on the PROOFS (numeric shortfall closed); verifier ability retained",
    pr.KUN_Q300_EXP in pr.WITHDRAWN_CLAIM_PROFILES
    and len(pr.PROFILE_STATEMENT_ALLOWLIST[pr.KUN_Q300_EXP]) > 0
    and _blk is not None
    and pr.V4_MEASURED_QUANTUM_CEILING_BITS >= pr.Q300_QUANTUM_TARGET_BITS
    and abs(pr.V4_MEASURED_COMMIT_PHASE_BITS - 1052.3) < 0.01
    and abs(pr.V4_DIGEST_QUANTUM_BITS - 2048.0 / 3.0) < 0.01,   # 2026-12-27: output 2048 caps it
    "withdrawn=%s entries=%d blocker=%s measured_ceiling=%s"
    % (pr.KUN_Q300_EXP in pr.WITHDRAWN_CLAIM_PROFILES,
       len(pr.PROFILE_STATEMENT_ALLOWLIST[pr.KUN_Q300_EXP]), bool(_blk),
       pr.V4_MEASURED_QUANTUM_CEILING_BITS))

_l3 = _link3_record()
chk("D9 link3 record: l = T-1, NOT domain-derived, delta NOT delivered",
    _l3["l_equals_T_minus_1"] is True
    and _l3["l_is_domain_derived"] is False
    and _l3["delta_conclusion_delivered"] is False,
    "T=%s l=%s domain=%s" % (_l3["trace_count"], _l3["l_parameter"], _l3["domain_size"]))
chk("D10 link3 record: rho coeff-0 projection re-derived and batched_verify agrees",
    _l3["rho_rederived_matches"] is True
    and _l3["rho_ext11_draw_len"] == 11
    and _l3["batched_verify_ok"] is True,
    "rho_match=%r draw_len=%s verify=%r"
    % (_l3["rho_rederived_matches"], _l3["rho_ext11_draw_len"], _l3["batched_verify_ok"]))

_fo = _fo_record()
chk("D11 full opening live: full tail opened, all tamper cases rejected, proximity NOT delivered",
    _fo["honest_verify"]["ok"] is True
    and _fo["full_terminal_opening_live"] is True
    and _fo["all_tamper_cases_rejected"] is True
    and _fo["proximity_argument_delivered"] is False,
    "live=%r tamper_all_rejected=%r proximity=%r"
    % (_fo["full_terminal_opening_live"], _fo["all_tamper_cases_rejected"],
       _fo["proximity_argument_delivered"]))

_l4c = _l4compose()
chk("D12 link4 composition: density handoff composed, l=T-1 held, Link-5 hop emitted",
    _l4c.get("fri_config_found") is True
    and _l4c["l_invariant_held"] is True
    and _l4c["density_handoff_validated"] is True
    and _l4c["handoff_ok"]["accepted"] is True
    and _l4c["handoff_with_folding_failed"]["accepted"] is False
    and _l4c["verifier_path_hop"]["source_module"] == "link4_density_processor",
    "fri_cfg=%r l=%r validated=%r accepted=%r fail_rejected=%r hop=%r"
    % (_l4c.get("fri_config_found"), _l4c.get("l_invariant_held"),
       _l4c.get("density_handoff_validated"),
       _l4c.get("handoff_ok", {}).get("accepted"),
       not _l4c.get("handoff_with_folding_failed", {}).get("accepted", True),
       _l4c.get("verifier_path_hop", {}).get("source_module")))

_cand = json.loads((BACKEND / "dev" / "kun" / "k6_q512_field_candidate.json").read_text(encoding="utf-8"))
_FP = 3221225473
_r34 = assess_v2(1024, log2_field=34 * math.log2(_FP), field_cardinality=_FP ** 34)
_r33 = assess_v2(1024, log2_field=33 * math.log2(_FP), field_cardinality=_FP ** 33)
chk("D13 512-bit QUANTUM (T=1024): d=34 minimal over FP, exactly expressible, digest gap recorded",
    abs(float(_r34["commit_phase_bits"]) - 1052.30) < 0.05
    and _r34["min_queries_justified"] == 3143
    and _r33["outcome"] == "NOT_CERTIFIABLE"
    and len(_cand["polynomial_ascending"]) == 35
    and all(_cand["certificate"].values())
    and _cand["digest_requirement"]["gap_bits"] == 512,
    "d34 cpb=%s q=%s d33=%s polylen=%d cert=%s gap=%s"
    % (_r34["commit_phase_bits"], _r34["min_queries_justified"], _r33["outcome"],
       len(_cand["polynomial_ascending"]), all(_cand["certificate"].values()),
       _cand["digest_requirement"]["gap_bits"]))

_ef34_rec = json.loads((BACKEND / "dev" / "kun" / "ext_field34_record.json").read_text(encoding="utf-8"))
chk("D14 ext_field34: axioms hold, x^34 + x + 106, order = 34*log2(FP)",
    _ef34.DEG == 34 and len(_ef34.MOD) == 35
    and _ef34.MOD[0] == 106 and _ef34.MOD[1] == 1 and _ef34.MOD[34] == 1   # irreducible modulus, 2026-12-27
    and _ef34_rec["all_axioms_hold"] is True
    and abs(_ef34_rec["log2_order"] - 34 * math.log2(3221225473)) < 0.01
    and _ef34.FP == 3221225473,
    "deg=%d modlen=%d axioms=%s order=%.3f"
    % (_ef34.DEG, len(_ef34.MOD), _ef34_rec["all_axioms_hold"], _ef34_rec["log2_order"]))

_dcap = json.loads((BACKEND / "dev" / "kun" / "k6_q512_digest_cap_record.json").read_text(encoding="utf-8"))
chk("D15 digest construction cap: width-only 341.33 vs construction-qualified 170.67 quantum bits",
    abs(_dcap["width_only_quantum_bits"] - 1024 / 3.0) < 0.01
    and abs(_dcap["construction_qualified_quantum_bits"] - 512 / 3.0) < 0.01
    and _dcap["required_for_target"]["output_bits"] == 1536
    and _dcap["required_for_target"]["classical_collision_bits"] == 768,
    "width=%.2f construction=%.2f required_out=%s"
    % (_dcap["width_only_quantum_bits"], _dcap["construction_qualified_quantum_bits"],
       _dcap["required_for_target"]["output_bits"]))

_wrec = json.loads((BACKEND / "dev" / "kun" / "wide_digest1536_record.json").read_text(encoding="utf-8"))
_wlive = _w1536.security_record()
from harmos.lib.kun import fri_lifted as _QL  # noqa: E402
from harmos.lib.kun import fri_lifted_deep as _QD  # noqa: E402
_qi = _QL.query_indices(bytes(range(32)), 130, 4096)
_qd = _QD._indices(bytes(range(32)), 130, 65536)
chk("D27 distinct query sampling: q pairwise-distinct indices on both paths (H2b)",
    len(_qi) == 130 and len(set(_qi)) == 130
    and len(_qd) == 130 and len(set(_qd)) == 130
    and _QL.query_index_attempt(bytes(range(32)), 0, 4096, 0) == _QL.query_index(bytes(range(32)), 0, 4096),
    "shallow=%d/%d deep=%d/%d" % (len(set(_qi)), len(_qi), len(set(_qd)), len(_qd)))
chk("D16 HARMOS-W1536: capacity 1536, quantum collision 512, KAT matches live code",
    _w1536.CAPACITY_BITS == 1536 and _w1536.OUT_BYTES == 192
    and _wlive["quantum_collision_bits_bht"] == 512
    and _wlive["classical_collision_bits"] == 768
    and _wrec["kat"] == _wlive["kat"],
    "cap=%d out=%d q=%d kat_match=%s"
    % (_w1536.CAPACITY_BITS, _w1536.OUT_BYTES * 8,
       _wlive["quantum_collision_bits_bht"], _wrec["kat"] == _wlive["kat"]))

from harmos.lib.kun import wide_digest2048 as _w2048  # noqa: E402
_w2048rec = json.loads((BACKEND / "dev" / "kun" / "wide_digest2048_record.json").read_text(encoding="utf-8"))
_w2048live = _w2048.security_record()
chk("D16b HARMOS-W2048: capacity 2048, quantum collision 682 (+170 margin over the 512 target), KAT matches live code",
    _w2048.CAPACITY_BITS == 2048 and _w2048.OUT_BYTES == 256
    and _w2048live["quantum_collision_bits_bht"] == 682
    and _w2048live["classical_collision_bits"] == 1024
    and _w2048live["margin_bits"] == 170
    and _w2048live["lane_diffusion_is_bijection"] is True
    and _w2048live["lane_diffusion_order"] >= _w2048.ROUNDS
    and _w2048rec["kat"] == _w2048live["kat"],
    "cap=%d out=%d q=%d margin=%s perm_order=%s kat_match=%s"
    % (_w2048.CAPACITY_BITS, _w2048.OUT_BYTES * 8,
       _w2048live["quantum_collision_bits_bht"], _w2048live["margin_bits"],
       _w2048live["lane_diffusion_order"], _w2048rec["kat"] == _w2048live["kat"]))

from harmos.lib.kun import kun_digest as _kdg  # noqa: E402
from harmos.lib.kun import wide_digest2304 as _w2304  # noqa: E402
chk("D16c the LIVE digest is HARMOS-W2304: 320-byte output, capacity 2304, quantum 768",
    _kdg.DIGEST_ID == "HARMOS-W2304-v1"
    and _kdg.DIGEST_BYTES == 320
    and _kdg.DIGEST_CAPACITY_BITS == 2304
    and _kdg.hash_digest(b"abc", b"kat") == _w2304.hash2304(b"abc", b"kat"),
    "id=%s bytes=%d cap=%d" % (_kdg.DIGEST_ID, _kdg.DIGEST_BYTES, _kdg.DIGEST_CAPACITY_BITS))
_w2304rec = json.loads((BACKEND / "dev" / "kun" / "wide_digest2304_record.json").read_text(encoding="utf-8"))
_w2304live = _w2304.security_record()
chk("D16d HARMOS-W2304: capacity 2304, quantum 768 (44 lanes, shift 13, order 44), KAT matches live code",
    _w2304.CAPACITY_BITS == 2304 and _w2304.OUT_BYTES == 320 and _w2304.LANES == 44
    and _w2304live["quantum_collision_bits_bht"] == 768
    and _w2304live["classical_collision_bits"] == 1152
    and _w2304live["lane_diffusion_is_bijection"] is True
    and _w2304live["lane_diffusion_order"] == 44
    and _w2304rec["kat"] == _w2304live["kat"],
    "cap=%d q=%d order=%s kat_match=%s" % (_w2304.CAPACITY_BITS, _w2304live["quantum_collision_bits_bht"],
                                           _w2304live["lane_diffusion_order"], _w2304rec["kat"] == _w2304live["kat"]))

from harmos.lib.kun import challenge_sites as _cs  # noqa: E402
_d34 = _cs.rho_base_ext34(bytes(range(64)))
_d34b = _cs.alpha_ext34(bytes(range(64)), 2)
chk("D17 width-34 exact-uniform draw: 34 coeffs in F_FP, domain-separated, 1073.889-bit space",
    len(_d34) == 34 and all(0 <= x < _cs._FP34 for x in _d34)
    and _d34 != _d34b
    and _cs.LIMIT_512_FP % _cs._FP34 == 0
    and abs(_cs.challenge_space_bits_ext34() - 1073.888725039747) < 0.01,
    "len=%d space_bits=%.3f" % (len(_d34), _cs.challenge_space_bits_ext34()))

import importlib.util as _ilu  # noqa: E402
_lad_spec = _ilu.spec_from_file_location("lad_gate", str(BACKEND / "dev" / "kun" / "k6_q512_ladder.py"))
_lad = _ilu.module_from_spec(_lad_spec)
_lad_spec.loader.exec_module(_lad)
_lad_rec = json.loads((BACKEND / "dev" / "kun" / "k6_q512_ladder_record.json").read_text(encoding="utf-8"))
_lq, _ln0, _ld = _lad.ladder_v4(1024)
_gq, _gn0, _gd = ladder(300)
_l300 = _lad.ladder_v4(300)
_l600 = _lad.ladder_v4(600)
_l300b = _lad.ladder_v4(300)
_row = lambda _T: (_lad_rec["rows"][str(_T)]["q"], _lad_rec["rows"][str(_T)]["n0"],
                   _lad_rec["rows"][str(_T)]["deg"])
chk("D18 v4 ladder over FP, ALL THREE rows (300 / 600 = the Q300 figure / 1024) + gate cross-check",
    _row(1024) == (_lq, _ln0, _ld)
    and _row(600) == _l600
    and _row(300) == _l300b
    and _lad_rec["rows"]["1024"]["quantum_bits"] == 512.0
    and _lad_rec["rows"]["600"]["quantum_bits"] == 300.0
    and _lad.FP == 3221225473
    and (_l300[0], _l300[1]) == (_gq, _gn0)
    and abs(_lad.BITS_PER_QUERY - 0.32580773) < 1e-6,
    "T1024=%s T600=%s T300=%s gate300=(%s,%s)" % (_row(1024), _row(600), _row(300), _gq, _gn0))

from harmos.lib.kun import batched_v4 as _v4  # noqa: E402
import copy as _copy  # noqa: E402
_tr = [[(t + 1) * (i * i % 97) % _v4.P for i in range(64)] for t in range(2)]
_pr4 = _v4.batched_prove_v4(_tr, n0=64, final_size=8, q=2, fold_factor=2)
def _kz_bump(v):
    """Tamper ONE COEFFICIENT of a terminal value. Works for a base-field int AND
    for a full F_{FP^34} element: KUN-FL L3 lifted the v4 value type, so the
    tamper bumps a coefficient instead of the whole value."""
    if isinstance(v, (tuple, list)):
        return ((v[0] + 1) % _v4.P,) + tuple(v[1:])
    return (v + 1) % _v4.P


_ok4, _why4 = _v4.batched_verify_v4(_pr4)
_bad4 = _copy.deepcopy(_pr4)
_bad4.queries[0].terminal_values[0] = _kz_bump(_bad4.queries[0].terminal_values[0])
_bok4, _bwhy4 = _v4.batched_verify_v4(_bad4)
chk("D19 v4 batched path (ext_field34 + width-34 draws + HARMOS-W1536): roundtrip + tail tamper",
    _ok4 is True and _why4 == "ok" and _bok4 is False and _bwhy4 == "fold_full_tail"
    and len(_pr4.root0) == 320 and _v4.P == 3221225473,
    "verify=%s/%s tamper=%s/%s root0_len=%d" % (_ok4, _why4, _bok4, _bwhy4, len(_pr4.root0)))

from harmos.lib.kun.statement_kernel import EXACT_EIGENPAIR_V1 as _EIG  # noqa: E402
_q300_proof = _pr4
_q300_proof.profile = pr.KUN_Q300_EXP
_q300_res = pr.verify(_EIG, {"matrix": ((2.0, 0.0), (0.0, 3.0)), "eigenvalue": 2.0,
                             "vector": (1.0, 0.0)}, [pr.KUN_Q300_EXP], _q300_proof)
_q300_bad = _copy.deepcopy(_q300_proof)
_q300_bad.queries[0].terminal_values[0] = _kz_bump(_q300_bad.queries[0].terminal_values[0])
_q300_bad.profile = pr.KUN_Q300_EXP
_q300_res_bad = pr.verify(_EIG, {"matrix": ((2.0, 0.0), (0.0, 3.0)), "eigenvalue": 2.0,
                                 "vector": (1.0, 0.0)}, [pr.KUN_Q300_EXP], _q300_bad)
chk("D20 KUN-Q300-EXP live verifier: real v4 proof accepted, tampered rejected, ceiling 526.15",
    isinstance(_q300_res, pr.VerifiedClaim)
    and isinstance(_q300_res_bad, pr.Rejection)
    and "fold_full_tail" in _q300_res_bad.reason
    and pr.V4_QUANTUM_CEILING_BITS == 526.15,
    "accept=%s reject=%s ceiling=%s"
    % (isinstance(_q300_res, pr.VerifiedClaim),
       isinstance(_q300_res_bad, pr.Rejection), pr.V4_QUANTUM_CEILING_BITS))

from harmos.api.v1.kun import kun_claim_status as _kcs  # noqa: E402
_kst = _kcs()
_krows = {r["profile"]: r for r in _kst["profiles"]}
chk("D21 KUN claim-status endpoint agrees with the registry (Q300 claim withdrawn)",
    _krows[pr.KUN_Q300_EXP]["status"] == "NOT_CERTIFIABLE"
    and "claim withdrawn" in _krows[pr.KUN_Q300_EXP]["reason"]
    and _krows[pr.KUN_Q300_EXP]["verifier_gate"] == "batched_v4.batched_verify_v4"
    and _kst["ceilings"]["v4_quantum_ceiling_bits"] == pr.V4_QUANTUM_CEILING_BITS
    and _kst["ceilings"]["v4_measured_quantum_ceiling_bits"] == pr.V4_MEASURED_QUANTUM_CEILING_BITS
    and _kst["q300_allowlist_blocker"] is not None,
    "q300=%s measured=%s"
    % (_krows[pr.KUN_Q300_EXP]["status"],
       _kst["ceilings"]["v4_measured_quantum_ceiling_bits"]))

_wire_blob = _v4.serialize_v4(_pr4)
_wire_back = _v4.deserialize_v4(_wire_blob)
_wire_ok, _wire_why = _v4.batched_verify_v4(_wire_back)
chk("D22 v4 wire: round-trip verifies, roots 320 bytes, re-serialize is byte-identical",
    _wire_ok is True and _wire_why == "ok"
    and _wire_back.root0 == _pr4.root0 and len(_wire_back.root0) == 320
    and _v4.serialize_v4(_wire_back) == _wire_blob,
    "ok=%s len=%d root=%d" % (_wire_ok, len(_wire_blob), len(_wire_back.root0)))

_bud = json.loads((BACKEND / "dev" / "kun" / "v4_resource_budget_record.json").read_text(encoding="utf-8"))
chk("D23 v4 resource budget record: structure + sanity, Rust number cited not re-measured",
    0 < _bud["python_unit_costs"]["ext_field34_mul_us"] < 20000
    and 0 < _bud["python_unit_costs"]["hash1536_136B_us"] < 20000
    and _bud["python_prove_verify"]["verify_ok"] is True
    and _bud["wire_bytes_64_leaves"] > 1000
    and _bud["rust_release_cited"]["hashes_per_second"] == 2070106.2,
    "mul_us=%s hash_us=%s prove_ms=%s verify_ms=%s wire=%s"
    % (_bud["python_unit_costs"]["ext_field34_mul_us"],
       _bud["python_unit_costs"]["hash1536_136B_us"],
       _bud["python_prove_verify"]["prove_ms"],
       _bud["python_prove_verify"]["verify_ms"],
       _bud["wire_bytes_64_leaves"]))

_r600_def = assess_v2(600, log2_field=34 * math.log2(_FP), field_cardinality=_FP ** 34)
_r600_ad = assess_v2(600, log2_field=34 * math.log2(_FP), field_cardinality=_FP ** 34,
                     adopted=_ADOPTED_Q300)
chk("D24 founder ruling: adopted 2128 makes T=600 WITHIN_CAP (min 1842); default cap untouched",
    _r600_def.get("outcome") == "EXCEEDS_CAP"
    and _r600_ad.get("outcome") == "WITHIN_CAP"
    and _r600_ad.get("min_queries_justified") == 1842
    and _ADOPTED_Q300 == 2128,
    "default=%s adopted=%s min=%s cap=%s"
    % (_r600_def.get("outcome"), _r600_ad.get("outcome"),
       _r600_ad.get("min_queries_justified"), _ADOPTED_Q300))

# --- A12/D25/D26: challenge CONSUMPTION, measured from the code path (2026-12) ---
from harmos.lib.kun import fri_config as _kz_fc  # noqa: E402
from harmos.lib.kun import challenge_sites as _kz_cs  # noqa: E402
from harmos.lib.kun import batched_v4 as _kz_b4  # noqa: E402

from harmos.lib.kun import fri_ext as _kz_fe  # noqa: E402
_kz_a = _kz_fe.fs_alpha_ext34(0, b"\x00" * 32)
_kz_a_bits = _kz_fe.consumed_alphabet_bits()
_kz_a_deg = len(_kz_a) if isinstance(_kz_a, (tuple, list)) else -1
_kz_a_flat = (_kz_a_deg == _kz_fe.DEG
              and tuple(_kz_a) == (tuple(_kz_a)[0],) + (0,) * (_kz_fe.DEG - 1))
chk("A12 deep challenge: FriConfig.challenge_bits == MEASURED consumed alphabet of the INSTALLED draw (fri_ext.fs_alpha_ext34)",
    _kz_a_deg == _kz_fe.DEG
    and all(isinstance(_c, int) and 0 <= _c < FP for _c in _kz_a)
    and not _kz_a_flat
    and abs(_kz_a_bits - 34 * math.log2(FP)) < 1e-9
    and abs(_kz_fc.CURRENT.challenge_bits - _kz_a_bits) < 1e-9
    and abs(_kz_fc.TARGET.challenge_bits - _kz_a_bits) < 1e-9,
    "deg=%d flat=%s bits=%.12f current=%s target=%s"
    % (_kz_a_deg, _kz_a_flat, _kz_a_bits, _kz_fc.CURRENT.challenge_bits, _kz_fc.TARGET.challenge_bits))

_kz_alpha = _kz_cs.alpha_ext34(bytes(range(64)), 2)
_kz_c1 = _kz_b4._fold([0, 1, 0, 0], _kz_alpha, 4)[0]
_kz_fig = json.loads((BACKEND / "dev" / "kun" / "kun_i300_figure_established.json").read_text(encoding="utf-8"))
_kz_v4_bits = _kz_fe.consumed_alphabet_bits()
_kz_c1_deg = len(_kz_c1) if isinstance(_kz_c1, (tuple, list)) else -1
chk("D25 v4 consumed alphabet is the INSTALLED F_{FP^34} element (measured) and no quoted figure exceeds it",
    _kz_c1_deg == 34
    and all(isinstance(_c, int) and 0 <= _c < FP for _c in _kz_c1)
    and abs(_kz_v4_bits - 34 * math.log2(FP)) < 1e-9
    and _kz_fig["layers"]["deep_fri_current"]["config"]["challenge_bits"] <= _kz_v4_bits + 1e-6
    and _kz_fig["layers"]["batched_v4"]["config"]["consumed_alphabet_bits"] <= _kz_v4_bits + 1e-6,
    "deg=%d bits=%.12f quoted_deep=%s quoted_v4=%s"
    % (_kz_c1_deg, _kz_v4_bits,
       _kz_fig["layers"]["deep_fri_current"]["config"]["challenge_bits"],
       _kz_fig["layers"]["batched_v4"]["config"]["consumed_alphabet_bits"]))

_kz_out = _kz_b4._fold([0, 1, 0, 0], _kz_alpha, 4)
chk("D26 v4 fold carries the FULL F_{FP^34} element (no coefficient-0 projection)",
    isinstance(_kz_out[0], tuple) and len(_kz_out[0]) == 34,
    "out[0] type=%s -> projection present, the 1073.889-bit alphabet is NOT delivered"
    % type(_kz_out[0]).__name__)

# --- C: empirical paired support (S21) ---
n0_, s_ = 16, 16
m_ = s_ * n0_
rnd = random.Random(13)
ED = [k for k in range(m_) if k % s_ != 0]
for dlt in (0.05, 0.1, 0.2):
    half = max(1, int(round(dlt * m_ / 2)))
    rej = 0
    for _ in range(4000):
        B = set(rnd.sample(ED, half))
        S = B | {(b + m_ // 2) % m_ for b in B}
        if rnd.randrange(m_) in S:
            rej += 1
    p = rej / 4000
    chk("C1 paired support delta=%.2f reject~delta" % dlt, abs(p - dlt) < 0.03, "%.4f" % p)

# ---- KUN-2000 profile (floor 2000 quantum bits) ----
try:
    from harmos.lib.kun import profile_kun2000 as _p2k
    from harmos.lib.kun import wide_digest6144 as _w6144
    from harmos.lib.kun import ext_field128 as _e128
    import importlib.util as _ilu, json as _json
    _disk = _json.loads((BACKEND / "dev" / "kun" / "kun2000_profile_record.json").read_text())
    chk("K1 KUN-2000 record on disk equals the module", _disk == _p2k.record(), "record match")
    _t = _p2k.ledger_terms()
    chk("K2 KUN-2000 quantum floor met", _t["quantum"] >= 2000, "quantum=%.1f" % _t["quantum"])
    _spec = _ilu.spec_from_file_location("field_irreducibility", BACKEND / "dev" / "kun" / "field_irreducibility.py")
    _fi = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_fi)
    _cert = _fi.rabin_certificate(list(_e128.MOD), _e128.FP)
    chk("K3 KUN-2000 modulus irreducible (computed live)", _cert["irreducible"], "frobenius=%s" % _cert["frobenius_x_pow_pn_equals_x"])
    chk("K4 KUN-2000 sponge shape", (_w6144.LANES == 104 and _w6144.CAPACITY_BITS == 6144 and _w6144.OUT_BYTES == 768 and _w6144._perm_order() == 104 and _w6144.LANE_SHIFT == 11), "lanes=104 cap=6144 sqz=12 order=104")
    _legacy = {b"kun/fri/deep/v4", b"HARMOS-FRI-LEAF\x00", b"HARMOS-FRI-NODE\x00"}
    _mine = {_p2k.DEEP_DOMAIN, _p2k.LEAF_PREFIX, _p2k.NODE_PREFIX}
    chk("K5 KUN-2000 domain tags disjoint from legacy", _mine.isdisjoint(_legacy), "disjoint")
except Exception as _exc:
    for _n in ("K1 KUN-2000 record on disk equals the module",
               "K2 KUN-2000 quantum floor met",
               "K3 KUN-2000 modulus irreducible (computed live)",
               "K4 KUN-2000 sponge shape",
               "K5 KUN-2000 domain tags disjoint from legacy"):
        chk(_n, False, str(_exc))


try:
    from harmos.lib.kun import kun2000_pipeline as _kp
    _pipe_disk = _json.loads((BACKEND / "dev" / "kun" / "kun2000_pipeline_record.json").read_text())
    _pipe_live = _kp.pipeline_record()
    chk("K6 KUN-2000 shipped verifier path record and claimable false",
        _pipe_disk == _pipe_live and _pipe_live["verifier_built"] is True and _pipe_live["claimable"] is False,
        "verifier_built=True claimable=False record match")
except Exception as _exc:
    chk("K6 KUN-2000 shipped verifier path record and claimable false", False, str(_exc))

try:
    from harmos.lib.kun import kun2000_verifier_path as _vp
    _b = _vp.ledger_budget(0.0)
    chk("K7 KUN-2000 H1 explicit L budget enforced",
        _b["l_max_for_floor"] > 0 and _b["meets_floor"] is True and
        _vp.ledger_budget(_b["l_max_for_floor"] + 1.0)["meets_floor"] is False and
        _b["claimable"] is False,
        "l_max=%.6f claimable=False" % _b["l_max_for_floor"])
except Exception as _exc:
    chk("K7 KUN-2000 H1 explicit L budget enforced", False, str(_exc))

try:
    from harmos.lib.kun import h2a_order_2000 as _h2a
    _h2a_disk = _json.loads((BACKEND / "dev" / "kun" / "h2a_order_2000_record.json").read_text())
    _h2a_live = _h2a.order_record()
    chk("K8 KUN-2000 H2a per-site order lemma enforced",
        _h2a_disk == _h2a_live and _h2a_live["enforced_at_verification"] is True and
        _h2a_live["domain_tags_disjoint_from_legacy"] is True and _h2a_live["claimable"] is False,
        "order enforced claimable=False record match")
except Exception as _exc:
    chk("K8 KUN-2000 H2a per-site order lemma enforced", False, str(_exc))

# ---- KUN-10000 profile (floor 10000 quantum bits) ----
try:
    from harmos.lib.kun import profile_kun10000 as _p10k
    from harmos.lib.kun import profile_scale as _pscale
    _r10 = _p10k.record()
    _t10 = _p10k.ledger_terms()
    _g10 = _pscale.profile_for(10000)
    _q10 = int(_r10["config"]["q"])
    _cap10 = 1
    while _cap10 < _q10:
        _cap10 <<= 1
    _deg10 = int(_r10["field"]["degree"])
    _fp10 = int(_r10["field"]["fp"])
    chk("K9 KUN-10000 ledger and required query cap equal profile_for(10000)",
        (abs(_t10["quantum"] - _g10["quantum"]) < 1e-9
         and float(_t10["classical"]) == float(_g10["commit_minus_24"])
         and _q10 == int(_g10["q"])
         and int(_r10["config"]["n0"]) == int(_g10["n0"])
         and _cap10 == int(_r10["config"]["query_cap"])
         and _deg10 >= int(_g10["degree"])
         and _deg10 % 4 == 0
         and (_fp10 - 1) % _deg10 == 0),
        "q=%d required_query_cap=%d quantum=%.1f degree=%d required_degree=%d"
        % (_q10, _cap10, _t10["quantum"], _deg10, _g10["degree"]))
except Exception as _exc:
    chk("K9 KUN-10000 ledger and required query cap equal profile_for(10000)", False, str(_exc))

# ---- KUN-10000 H2a order record (executed in both Rust verifiers) ----
try:
    from harmos.lib.kun import profile_kun10000 as _p10k_b
    _h2a10 = _json.loads((BACKEND / "dev" / "kun" / "h2a_order_10000_record.json").read_text())
    chk("K10 KUN-10000 H2a canonical index guard executed in both Rust verifiers",
        (_h2a10.get("profile_id") == _p10k_b.PROFILE_ID
         and _h2a10.get("enforced_at_verification") is True
         and _h2a10.get("plain_canonical_indices_ok") is True
         and _h2a10.get("plain_swapped_indices_rejected") is True
         and _h2a10.get("compact_canonical_indices_ok") is True
         and _h2a10.get("compact_swapped_indices_rejected") is True
         and _h2a10.get("claimable") is False
         and int(_h2a10.get("q_proof", 0)) == int(_p10k_b.Q_PROOF)
         and int(_h2a10.get("n0", 0)) == int(_p10k_b.N0)),
        "order_enforced=%s q=%s n0=%s"
        % (_h2a10.get("enforced_at_verification"), _h2a10.get("q_proof"), _h2a10.get("n0")))
except Exception as _exc:
    chk("K10 KUN-10000 H2a canonical index guard executed in both Rust verifiers", False, str(_exc))

# ---- KUN-10000 pipeline record ----
try:
    from harmos.lib.kun import kun10000_pipeline as _kp10
    _p10_disk = _json.loads((BACKEND / "dev" / "kun" / "kun10000_pipeline_record.json").read_text())
    _p10_live = _kp10.pipeline_record()
    chk("K11 KUN-10000 pipeline record on disk equals the module, verifier_built true, claimable false",
        (_p10_disk == _p10_live
         and _p10_live["verifier_built"] is True
         and _p10_live["claimable"] is False
         and _p10_live["required_query_cap"] == 4096),
        "verifier_built=%s claimable=%s cap=%s"
        % (_p10_live["verifier_built"], _p10_live["claimable"], _p10_live["required_query_cap"]))
except Exception as _exc:
    chk("K11 KUN-10000 pipeline record on disk equals the module, verifier_built true, claimable false", False, str(_exc))

# ---- KUN-10000 benchmark record ----
try:
    from harmos.lib.kun import kun10000_pipeline as _kp10b
    _b10 = _json.loads((BACKEND / "dev" / "kun" / "kun10000_benchmark_record.json").read_text())
    _p10b = _kp10b.pipeline_record()
    chk("K12 KUN-10000 benchmark record measured and benchmarks_exist true",
        (_b10.get("measured") is True
         and float(_b10.get("verify_s", 0.0)) > 0.0
         and float(_b10.get("prove_s", 0.0)) > 0.0
         and _b10.get("verify_ok") is True
         and _b10.get("verify_compact_ok") is True
         and _p10b["benchmarks_exist"] is True
         and _p10b["claimable"] is False),
        "prove_s=%.1f verify_s=%.1f verify_compact_s=%.1f threads=%s"
        % (float(_b10.get("prove_s", 0.0)), float(_b10.get("verify_s", 0.0)),
           float(_b10.get("verify_compact_s", 0.0)), _b10.get("threads")))
except Exception as _exc:
    chk("K12 KUN-10000 benchmark record measured and benchmarks_exist true", False, str(_exc))

npass = sum(1 for _, ok in res if ok)
print()
print("ADVISOR GATE: %d/%d checks passed" % (npass, len(res)))

if "--sign" in sys.argv and npass == len(res):
    h = hashlib.sha256(DRAFT.read_bytes()).hexdigest()
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with LEDGER.open("a") as fh:
        fh.write("\n## ADVISOR GATE RUN %s - %d/%d checks passed - draft sha256 %s\n"
                 % (stamp, npass, len(res), h))
    print("SIGNED ledger verdict (draft sha256 %s)" % h)

sys.exit(0 if npass == len(res) else 1)
