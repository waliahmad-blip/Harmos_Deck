"""Pin the width-34 exact-uniform challenge draw (S47).

34 coefficients in F_FP, each drawn from a 512-bit chunk of HARMOS-W1536 with
rejection at floor(2^512/FP)*FP. Challenge space = 1073.889 bits.
"""
from harmos.lib.kun import challenge_sites as cs


def test_shape_and_range():
    r0 = bytes(range(64))
    d = cs.rho_base_ext34(r0)
    assert len(d) == 34
    assert all(0 <= x < cs._FP34 for x in d)


def test_deterministic_and_domain_separated():
    r0 = bytes(range(64))
    assert cs.rho_base_ext34(r0) == cs.rho_base_ext34(r0)
    assert cs.rho_base_ext34(r0) != cs.alpha_ext34(r0, 1)
    assert cs.rho_q_ext34(r0, 7) != cs.rho_q_ext34(r0, 8)


def test_rejection_limit_identity():
    assert cs.LIMIT_512_FP % cs._FP34 == 0
    assert (1 << 512) - cs.LIMIT_512_FP < cs._FP34


def test_challenge_space_bits():
    import math
    assert abs(cs.challenge_space_bits_ext34() - 34 * math.log2(3221225473)) < 1e-9
    assert abs(cs.challenge_space_bits_ext34() - 1073.888725039747) < 1e-6


def test_record_on_disk_matches_live():
    import json, pathlib
    p = pathlib.Path(__file__).resolve().parents[1] / "dev" / "kun" / "challenge_sites_ext34_record.json"
    rec = json.loads(p.read_text())
    r0 = bytes(range(64))
    assert rec["sample_rho_base_len"] == 34
    assert rec["all_in_range"] is True
    assert rec["deterministic"] is True
    assert abs(rec["challenge_space_bits"] - cs.challenge_space_bits_ext34()) < 1e-6
    assert int(rec["limit_512_fp"]) == cs.LIMIT_512_FP
