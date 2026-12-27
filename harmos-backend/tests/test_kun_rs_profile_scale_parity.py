"""Python-Rust differential parity for the section-23 profile_for(Q) generator."""
import json
import pytest

import harmos_kun_rs

from harmos.lib.kun import profile_scale as ps

Q_TARGETS = (2000, 4000, 8000, 16000, 32000, 50000, 100000)
MAX_U64 = 18446744073709551615


def test_rust_bridge_is_present():
    assert callable(getattr(harmos_kun_rs, "profile_scale_json", None))


@pytest.mark.parametrize("q_target", Q_TARGETS)
def test_profile_for_parity(q_target: int) -> None:
    py = ps.profile_for(q_target)
    ru = json.loads(harmos_kun_rs.profile_scale_json(q_target, 0, 0.0, MAX_U64))
    assert ru["q_target"] == py["Q"], (q_target, "Q")
    for key in ("q", "n0", "degree", "lanes", "capacity", "squeezes", "out_bits"):
        assert ru[key] == py[key], (q_target, key)
    for key in ("prox", "challenge", "fs", "commit_minus_24", "quantum"):
        assert abs(ru[key] - py[key]) < 1e-9, (q_target, key)
    assert ru["required_query_cap"] == py["q"]


@pytest.mark.parametrize("args", [
    (0, 0, 0.0, 4096),
    (2000, 1, 0.0, 4096),
    (2000, 0, -1.0, 4096),
    (2000, 0, float("nan"), 4096),
    (20000, 0, 0.0, 4096),
])
def test_rust_bridge_fails_closed(args: tuple) -> None:
    with pytest.raises(ValueError):
        harmos_kun_rs.profile_scale_json(*args)
