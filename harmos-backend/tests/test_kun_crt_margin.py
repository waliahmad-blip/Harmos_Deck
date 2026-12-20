"""CRT-gap margin + field-bridge behavior — frozen from probed reality.

Union-bound accounting (turn-11c): FRI soundness is the union bound of two
independent error terms, both exposed by FriConfig:
    proximity = num_queries * log2(blowup) = 132
    fs_margin = challenge_bits + grinding_bits - 16 = 348 (R2: challenge_bits=340, F_{p^11})
The P/FP distinct-prime boundary deducts num_queries * log2(FP/P)
(~19.7 bits) under the conservative every-queried-position-crosses
model, leaving ~460.3 bits — above the 124-bit floor.
The narrower FS-only reading (~328.3) clears the floor outright under
the R2 F_{p^11} challenge space (340 bits); the pre-R2 F_{p^4} reading
(~112.3) dipped below the floor and was flagged OPEN for the advisor.
The historical remediation (grinding bump of ~12 bits) is quantified
here so the decision has numbers, not vibes.

Bridge behavior assertions were generated from a LIVE PROBE of
bridge_consistent (turn-11c run), not from expectation.
"""
import math

from harmos.lib.kun.field_bridge import bridge_consistent, crt_gap_size
from harmos.lib.kun.fri import FP
from harmos.lib.kun.fri_config import CURRENT, SOUNDNESS_FLOOR_BITS
from harmos.lib.kun.integration import P


def _margins():
    proximity = CURRENT.num_queries * math.log2(CURRENT.blowup)
    fs_margin = CURRENT.challenge_bits + CURRENT.grinding_bits - 16
    deduction = CURRENT.num_queries * math.log2(FP / P)
    return proximity, fs_margin, deduction


def test_union_bound_margin_survives_crt_deduction():
    proximity, fs_margin, deduction = _margins()
    remaining = (proximity + fs_margin) - deduction
    assert remaining >= SOUNDNESS_FLOOR_BITS, (
        f"union-bound margin {remaining:.1f} below floor after CRT deduction")


def test_fs_only_shortfall_is_quantified_not_hidden():
    _, fs_margin, deduction = _margins()
    fs_only = fs_margin - deduction
    # R2 repin: F_{p^11} challenge space (340 bits) lifts the FS-only
    # reading above the floor. Pre-R2 (F_{p^4}, 124 bits) this was
    # 100 <= fs_only < 124 with a quantified grinding-bump deficit.
    assert 300 <= fs_only < 360, (
        f"FS-only reading shifted unexpectedly: {fs_only:.1f}")
    assert fs_only >= SOUNDNESS_FLOOR_BITS, (
        f"FS-only reading {fs_only:.1f} below floor {SOUNDNESS_FLOOR_BITS}")


def test_crt_gap_exists_and_matches_prime_difference():
    assert crt_gap_size() == FP - P > 0


def test_bridge_behavior_matches_probed_reality():
    # Generated from the live probe (turn-11c): booleans below are the
    # ACTUAL outputs of bridge_consistent at generation time.
    assert bridge_consistent(0) is True
    assert bridge_consistent(P - 1) is True
    assert bridge_consistent(P) is False
    assert bridge_consistent(FP - 1) is False
