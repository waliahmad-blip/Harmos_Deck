# F6 — SOS Certificate Degree Bound

| | |
|---|---|
| Status | **DECIDED** |
| Ruling | **Degree 8. Escalate only if the prover proves it must.** |
| Approved | Wali Ahmad, in session, adopting the engineer's recommendation |
| Date | 2026-12-03 |

## The ruling, verbatim intent

Cap each square term s_k at polynomial degree 4 (so squares carry degree
<= 8). Rationale adopted:

1. The Section 6 R1CS uses plain squares (degree 2) — degree 8 gives
   headroom without changing a single existing constraint. All 12 Rust
   and 29 Python Section 6 tests remain green as-is.
2. B2's prover needs a FINITE search space. Degree 8 provides it;
   unbounded means the prover could hunt forever.
3. Escalation is cheap and one-directional: raising the bound is a
   one-line change plus a ratchet update. Starting high and cutting
   later is painful; starting low and raising is easy.

## Cost anchor (advisor, SS85.4)

At degree 8 the certificate costs 300-800 gates. Beyond that, cost grows
fast. The bound keeps the certificate inside that envelope.

## Enforcement

- section6_sos_r1cs: the range_check_seam and witness helpers assert the
  bound at the door.
- The prover (B2) refuses to emit certificates above the bound.
- Escalation requires: a failed search AT degree 8 on a real residual,
  the failure recorded here, and a new signed ruling.
