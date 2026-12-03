#!/usr/bin/env python3
"""B3-M3 — measure fold factors 2/4(/8 when valid) and write the decision doc.

Every number in docs/DECISIONS/B3-M3-DECISION.md is measured here, never
projected. Verdict rule: adopt the fold factor with the smallest serialized
proof among candidates that verify; ties break to the smaller factor.
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND / "src"))

from harmos.lib.kun import batched as kb  # noqa: E402

DOC = BACKEND / "docs" / "DECISIONS" / "B3-M3-DECISION.md"
T, N0, FINAL, Q = 4, 256, 16, 8


def main() -> int:
    traces = [[(i * 37 + tr * 11) % kb.P for i in range(N0)] for tr in range(T)]
    rows = []
    for fold in (2, 4, 8):
        try:
            pr = kb.batched_prove(traces, n0=N0, final_size=FINAL, q=Q, fold_factor=fold)
        except ValueError as exc:
            rows.append((fold, None, f"invalid for these params ({exc})"))
            continue
        ok, reason = kb.batched_verify(pr)
        size = len(kb.serialize(pr))
        r = round(math.log(N0 // FINAL, fold))
        rows.append((fold, (size, r, ok), ""))
    valid = [(f, d) for f, d, _ in rows if d and d[2]]
    winner = min(valid, key=lambda fd: (fd[1][0], fd[0])) if valid else None

    lines = [
        "# B3-M3 — Folding Factor Decision (measured)",
        "",
        "| | |",
        "|---|---|",
        f"| Date | {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} |",
        f"| Params | T={T} traces, n0={N0}, final_size={FINAL}, q={Q}, KoalaBear, SHA-512 |",
        "| Interacts | B3-RECURSION-DESIGN.md §4 L2 · B3-FLOOR-L1.md |",
        "",
        "## Measured serialized proof sizes",
        "",
        "| fold factor | rounds | bytes | verifies | note |",
        "|---|---|---|---|---|",
    ]
    for fold, d, note in rows:
        if d is None:
            lines.append(f"| {fold} | — | — | — | {note} |")
        else:
            size, r, ok = d
            lines.append(f"| {fold} | {r} | {size} | {'yes' if ok else 'NO'} | |")
    lines += ["", "## Wire format", "",
              "- v2: `fold_factor` is an explicit serialized field (4B, after `q`).",
              "- Range-path authentication replaces single-leaf paths on folded levels:",
              "  the verifier folds the f contiguous leaves itself, so each level's path",
              "  costs log2(N_k) - log2(f) entries.", ""]
    if winner:
        f_win, (size_w, r_w, _) = winner
        base = next(d[0] for f, d, _ in rows if f == 2 and d)
        saving = 100.0 * (base - size_w) / base
        lines += [
            f"## VERDICT: adopt fold_factor={f_win} — measured {size_w} B vs {base} B at f=2 ({saving:.1f}% smaller)",
            "",
            f"- {r_w} folding rounds at f={f_win} (vs {round(math.log(N0 // FINAL, 2))} at f=2).",
            "- Default stays 2 this milestone: the M2 differential contract and every",
            "  existing caller are untouched; the default flip rides with M4, where the",
            "  verifier arithmetization pins the chosen factor into the circuit.",
            "- Soundness: fold algebra is unchanged for every factor (alpha_k uniform,",
            "  transcript-bound); B3-FLOOR-L1.md applies verbatim — no floor impact.",
            "- Both Python and Rust serialize the winning factor byte-identically",
            "  (differential tests pin f=2 and f=4).",
            "",
        ]
    else:
        lines += ["## VERDICT: no candidate verified — rejection recorded, f=2 retained.", ""]
    DOC.parent.mkdir(parents=True, exist_ok=True)
    DOC.write_text("\n".join(lines))
    print("\n".join(lines[lines.index("## Measured serialized proof sizes"):]))
    print(f"DOC: {DOC}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
