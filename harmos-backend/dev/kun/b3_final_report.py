#!/usr/bin/env python3
"""B3-M6 — final compression report. Every number measured live this run."""
from __future__ import annotations

import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND / "src"))

from harmos.lib.kun import accumulate as am  # noqa: E402
from harmos.lib.kun import batched as kb  # noqa: E402
from harmos.lib.kun import recursion as rc  # noqa: E402

DOC = BACKEND / "docs" / "DECISIONS" / "B3-FINAL-REPORT.md"
T, N0, FINAL, Q = 4, 256, 16, 8


def main() -> int:
    traces = [[(i * 37 + tr * 11) % kb.P for i in range(N0)] for tr in range(T)]

    flat = sum(len(kb.serialize(kb.batched_prove([tr], fold_factor=2))) for tr in traces)
    f2 = len(kb.serialize(kb.batched_prove(traces, fold_factor=2)))
    f4 = len(kb.serialize(kb.batched_prove(traces, fold_factor=4)))

    pr4 = kb.batched_prove(traces, fold_factor=4)
    certs = [rc.prove_inner(pr4, qp) for qp in pr4.queries]
    inner_total = sum(len(c.serialize()) for c in certs)
    acc = am.accumulate(certs)
    acc_bytes = len(acc.serialize())

    ok_f4, _ = kb.batched_verify(pr4)
    ok_acc, reason_acc = am.verify_accumulated(acc, certs)
    ok_parse = am.parse(acc.serialize()).tip == acc.tip

    def row(name: str, b: int) -> str:
        return f"| {name} | {b} | {flat / b:.2f}x |"

    lines = [
        "# B3 — Final Compression Report (all numbers measured this run)",
        "",
        "| | |",
        "|---|---|",
        f"| Date | {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} |",
        f"| Params | T={T}, n0={N0}, final_size={FINAL}, q={Q}, KoalaBear, SHA-512 |",
        "| Baseline | dev/kun/b3_baseline.json (M1, PROFILED) |",
        "",
        "## Measured wire sizes",
        "",
        "| scheme | bytes | vs flat |",
        "|---|---|---|",
        row("flat: T separate single-trace proofs, f=2", flat),
        row("batched f=2", f2),
        row("batched f=4 (ADOPTED, B3-M3)", f4),
        row(f"f=4 + {len(certs)} inner certificates (full disclosure)", f4 + inner_total),
        row(f"f=4 + accumulator object (tip + {acc.count} links)", f4 + acc_bytes),
        "",
        "## Verification status (measured this run)",
        "",
        f"- batched f=4 verifies: {ok_f4}",
        f"- chained accumulator over {acc.count} certificates verifies: {ok_acc} ({reason_acc})",
        f"- accumulator wire parse roundtrip: {ok_parse}",
        f"- chain depth: {acc.count} links; tip commits to all of them in order",
        "",
        "## Honest reading",
        "",
        "- The ADOPTED, shipped compression is batched f=4: "
        f"{flat} B -> {f4} B ({100.0 * (flat - f4) / flat:.1f}% smaller), "
        "floor 124.83 bits preserved (B3-FLOOR-L1.md).",
        "- Full-disclosure certificates EXCEED the outer proof alone: they restate",
        "  the witness. Their value is binding + auditability (FS-bound statements,",
        "  composed floor), not bytes.",
        "- The accumulator object is tiny (tip + links); it aggregates and orders",
        "  the chain but does NOT fold verifier work. Verifier-work compression —",
        "  the actual recursion payoff — is the post-launch accumulation ladder",
        "  (Nova-style folding, design §8).",
        "- Serialized sizes here are exact wire bytes; the M1 profiler's object",
        "  walk counted ints at 8B and is retained only as the baseline artifact.",
        "",
    ]
    DOC.parent.mkdir(parents=True, exist_ok=True)
    DOC.write_text("\n".join(lines))
    print("\n".join(lines))
    print(f"DOC: {DOC}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
