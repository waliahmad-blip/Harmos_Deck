"""B3-M0 harness tests: census, walker accounting, top-level aggregation."""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "dev" / "kun"))

import profile_fri_proof as pfp  # noqa: E402


def test_census_lists_the_fri_module_surface():
    mod = pfp.load_module()
    rows = pfp.census(mod)
    assert rows, "census must capture the module surface"
    assert any(("def " in r) or ("class " in r) for r in rows)


def test_walker_accounts_bytes_by_component():
    @dataclasses.dataclass
    class Proof:
        commitment: bytes
        rounds: list

    proof = Proof(b"\x11" * 64, [{"path": [b"\x22" * 64, b"\x33" * 64], "idx": 7}])
    leaves: list[tuple[str, str, int]] = []
    pfp.walk(proof, "", leaves)
    total = sum(b for _, _, b in leaves)
    assert total == 64 + 64 + 64 + 8  # commitment + two siblings + one int
    tops = pfp.aggregate(leaves)
    assert tops["commitment"] == 64
    assert tops["rounds"] == 64 + 64 + 8


def test_aggregate_groups_top_level_only():
    leaves = [
        (".a.b", "bytes", 10),
        (".a.c[0]", "int", 8),
        (".b", "bytes", 5),
    ]
    assert pfp.aggregate(leaves) == {"a": 18, "b": 5}


def test_top_component_handles_root_and_nested_paths():
    assert pfp.top_component("") == "<root>"
    assert pfp.top_component("[0].x") == "<root>"
    assert pfp.top_component(".rounds[0]['path']") == "rounds"
    assert pfp.top_component(".final_poly") == "final_poly"
