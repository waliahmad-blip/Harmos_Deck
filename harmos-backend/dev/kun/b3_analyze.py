#!/usr/bin/env python3
"""B3-M1 — analyze the measured baseline and project B3 lever wins.

Reads dev/kun/b3_baseline.json, classifies components by role
(commitments / auth paths / openings / final poly / transcript), and
projects the L1 (multi-trace batching) and L2 (folding factor 4)
compression wins from docs/DECISIONS/B3-RECURSION-DESIGN.md §4.

Every projection is labelled a projection. In CENSUS-ONLY mode the
report says measurements are pending and projects nothing.
Writes docs/DECISIONS/B3-BASELINE.md.
"""
from __future__ import annotations

import json
import math
import re
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
BASELINE_PATH = BACKEND / "dev" / "kun" / "b3_baseline.json"
REPORT_PATH = BACKEND / "docs" / "DECISIONS" / "B3-BASELINE.md"

ROLE_PATTERNS = {
    "commitments": re.compile(r"commit", re.I),
    "auth_paths": re.compile(r"path|auth|sibling", re.I),
    "openings": re.compile(r"open|leaf|eval", re.I),
    "final_poly": re.compile(r"final|poly|coeff", re.I),
    "transcript": re.compile(r"transcript|challenge|seed|fs", re.I),
}
DEFAULT_DEGREE = 15
FOLD_OLD = 2
FOLD_NEW = 4
L1_KAPPA_BITS = 128  # combination challenge width, counted in the floor


def classify(components: list[dict]) -> dict[str, int]:
    roles: dict[str, int] = {}
    for comp in components:
        name, nbytes = comp["component"], comp["bytes"]
        for role, pat in ROLE_PATTERNS.items():
            if pat.search(name):
                roles[role] = roles.get(role, 0) + nbytes
                break
        else:
            roles["other"] = roles.get("other", 0) + nbytes
    return roles


def rounds_for(degree: int, fold: int) -> int:
    return max(1, math.ceil(math.log(max(degree, 2), fold)))


def project_l1(roles: dict[str, int], trace_count: int, kappa_bits: int = L1_KAPPA_BITS) -> dict:
    """Batch T traces into one FRI: shared commitment/path/opening overhead
    divided by T; transcript grows by kappa*T bits."""
    shared = roles.get("commitments", 0) + roles.get("auth_paths", 0) + roles.get("openings", 0)
    fixed = roles.get("final_poly", 0) + roles.get("transcript", 0) + roles.get("other", 0)
    if trace_count < 1:
        raise ValueError("trace_count must be >= 1")
    kappa_bytes = kappa_bits * trace_count // 8
    return {
        "shared_before": shared,
        "shared_after": shared // trace_count,
        "fixed": fixed,
        "kappa_overhead_bytes": kappa_bytes,
        "total_after": shared // trace_count + fixed + kappa_bytes,
    }


def project_l2(roles: dict[str, int], degree: int = DEFAULT_DEGREE) -> dict:
    """Folding factor 2 -> 4: rounds halve; per-opening leaf doubles
    (4 evals instead of 2 per fold check)."""
    r_old = rounds_for(degree, FOLD_OLD)
    r_new = rounds_for(degree, FOLD_NEW)
    ratio = r_new / r_old
    commitments = roles.get("commitments", 0)
    paths = roles.get("auth_paths", 0)
    openings = roles.get("openings", 0)
    fixed = roles.get("final_poly", 0) + roles.get("transcript", 0) + roles.get("other", 0)
    comm_after = round(commitments * ratio)
    paths_after = round(paths * ratio)
    openings_after = round(openings * ratio * (FOLD_NEW / FOLD_OLD))
    return {
        "rounds_old": r_old,
        "rounds_new": r_new,
        "commitments_after": comm_after,
        "auth_paths_after": paths_after,
        "openings_after": openings_after,
        "fixed": fixed,
        "total_after": comm_after + paths_after + openings_after + fixed,
    }


def render(profile: dict) -> str:
    lines = [
        "# B3 — Measured Baseline & Compression Projections",
        "",
        "| | |",
        "|---|---|",
        f"| Generated | {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} |",
        f"| Source | `dev/kun/b3_baseline.json` |",
        f"| Mode | {profile.get('mode', 'CENSUS-ONLY')} |",
        "",
    ]
    proof = profile.get("proof")
    if not proof:
        lines += [
            "## Status",
            "",
            "CENSUS-ONLY — no proof measured yet. The pin harness",
            "(`dev/kun/pin_fri_entrypoint.py`) has not produced a proof;",
            "no projections are quoted without measured bytes (design §2).",
            "",
        ]
        return "\n".join(lines) + "\n"

    comps = proof["components"]
    total = proof["total_bytes_estimated"]
    roles = classify(comps)
    lines += [
        "## Measured proof (flat FRI)",
        "",
        f"- type: `{proof['type']}`",
        f"- total (estimated): **{total} bytes** — ints at 8B, conservative",
        "- components:",
        "",
        "| component | bytes | pct |",
        "|---|---|---|",
    ]
    for c in comps:
        lines.append(f"| `{c['component']}` | {c['bytes']} | {c['pct']}% |")
    lines += ["", "### Role classification", "", "| role | bytes |", "|---|---|"]
    for role in sorted(roles):
        lines.append(f"| {role} | {roles[role]} |")

    va = profile.get("verify_attempt", {})
    lines += [
        "",
        f"Verify round-trip: `{va.get('entry')}` ok={va.get('ok')}",
        "",
        "## Projections (PROJECTIONS, not measurements)",
        "",
        "### L1 — multi-trace batching",
        "",
        "| trace count T | shared before | shared after | kappa overhead | total after | saved vs flat |",
        "|---|---|---|---|---|---|",
    ]
    flat_total = total
    for t in (2, 4, 8):
        p = project_l1(roles, t)
        saved = flat_total - p["total_after"]
        lines.append(
            f"| {t} | {p['shared_before']} | {p['shared_after']} "
            f"| {p['kappa_overhead_bytes']} | {p['total_after']} | {saved} |"
        )
    p2 = project_l2(roles)
    saved2 = flat_total - p2["total_after"]
    lines += [
        "",
        "### L2 — folding factor 2 -> 4",
        "",
        f"- rounds: {p2['rounds_old']} -> {p2['rounds_new']}",
        f"- commitments after: {p2['commitments_after']}",
        f"- auth paths after: {p2['auth_paths_after']}",
        f"- openings after (leaf doubles): {p2['openings_after']}",
        f"- total after: **{p2['total_after']}** (saved {saved2})",
        "",
        "## Honest boundaries",
        "",
        "- Projections assume the role classification above is exhaustive;",
        "  the M2/M3 gates re-measure, never trust these numbers.",
        "- L1's kappa overhead is counted in the floor recomputation",
        "(design §5) before any batching code merges.",
        "- Ints at 8B overstate KoalaBear elements (4B); ratios, not",
        "absolute bytes, are the decision inputs.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    if not BASELINE_PATH.exists():
        print(f"NO BASELINE: {BASELINE_PATH} — run profile_fri_proof.py first")
        return 1
    profile = json.loads(BASELINE_PATH.read_text())
    report = render(profile)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report)
    print(f"MODE: {profile.get('mode', 'CENSUS-ONLY')}")
    print(f"REPORT: {REPORT_PATH}")
    print(report.splitlines()[2] if len(report.splitlines()) > 2 else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
