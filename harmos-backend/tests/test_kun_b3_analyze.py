"""B3-M1 analyzer tests: role classification, L1/L2 projection math, honest CENSUS-ONLY rendering."""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "dev" / "kun"))

import b3_analyze as ba  # noqa: E402


def _roles():
    return {
        "commitments": 256,
        "auth_paths": 4096,
        "openings": 1024,
        "final_poly": 64,
        "transcript": 96,
    }


def test_classify_routes_components_by_role():
    comps = [
        {"component": "commitments", "bytes": 256},
        {"component": "rounds[0].auth", "bytes": 4096},
        {"component": "openings", "bytes": 1024},
        {"component": "final_poly", "bytes": 64},
        {"component": "fs_challenges", "bytes": 96},
        {"component": "mystery", "bytes": 10},
    ]
    roles = ba.classify(comps)
    assert roles["commitments"] == 256
    assert roles["auth_paths"] == 4096
    assert roles["openings"] == 1024
    assert roles["final_poly"] == 64
    assert roles["transcript"] == 96
    assert roles["other"] == 10


def test_rounds_monotone_in_degree_and_fold():
    assert ba.rounds_for(15, 2) == 4
    assert ba.rounds_for(15, 4) == 2
    assert ba.rounds_for(255, 2) > ba.rounds_for(15, 2)
    assert ba.rounds_for(2, 4) == 1


def test_project_l1_divides_shared_and_counts_kappa():
    p = ba.project_l1(_roles(), trace_count=4)
    shared = 256 + 4096 + 1024
    assert p["shared_before"] == shared
    assert p["shared_after"] == shared // 4
    assert p["kappa_overhead_bytes"] == 128 * 4 // 8
    assert p["total_after"] == shared // 4 + 64 + 96 + 64


def test_project_l1_refuses_zero_traces():
    try:
        ba.project_l1(_roles(), 0)
    except ValueError:
        return
    raise AssertionError("trace_count=0 must raise")


def test_project_l2_halves_rounds_and_doubles_leaf():
    p = ba.project_l2(_roles(), degree=15)
    assert p["rounds_old"] == 4 and p["rounds_new"] == 2
    assert p["commitments_after"] == 128
    assert p["auth_paths_after"] == 2048
    # openings scale by rounds ratio AND leaf doubling: 1024 * 0.5 * 2
    assert p["openings_after"] == 1024
    assert p["total_after"] == 128 + 2048 + 1024 + 64 + 96


def test_render_census_only_states_measurements_pending():
    report = ba.render({"mode": "CENSUS-ONLY"})
    assert "CENSUS-ONLY" in report
    assert "no projections are quoted" in report
    assert "total after" not in report


def test_render_profiled_emits_projection_tables():
    profile = {
        "mode": "PROFILED",
        "proof": {
            "type": "FriProof",
            "total_bytes_estimated": 5546,
            "components": [
                {"component": "commitments", "bytes": 256, "pct": 4.6},
                {"component": "rounds", "bytes": 4096, "pct": 73.9},
                {"component": "openings", "bytes": 1024, "pct": 18.5},
                {"component": "final_poly", "bytes": 64, "pct": 1.2},
                {"component": "fs_challenges", "bytes": 96, "pct": 1.7},
            ],
            "structure": {"leaf_kinds": {}, "max_depth": 3, "byte_leaves": 3},
        },
        "verify_attempt": {"entry": "FriProof.verify", "ok": True},
    }
    report = ba.render(profile)
    assert "PROJECTIONS, not measurements" in report
    assert "| 2 |" in report and "| 8 |" in report
    assert "rounds: 4 -> 2" in report
    assert "Verify round-trip: `FriProof.verify` ok=True" in report
