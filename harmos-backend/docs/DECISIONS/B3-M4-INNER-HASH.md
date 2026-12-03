# B3-M4 — Inner-Hash Ruling for the Recursive Verifier

| | |
|---|---|
| Status | LANDED — default applied |
| Date | 2026-12-03 |
| Interacts | B3-RECURSION-DESIGN.md §4 L4 · checkpoint recommendation 1 · A7 (Blake3) · D150 (SHA-512) |

## Ruling

**Stay SHA-512** for the recursive verifier's hash checks. The checkpoint
recommendation 1 (Blake3 inner layer for the recursive circuit only) was
offered and NOT adopted — the Founder's directive was a plain "go", so the
documented default stands. SHA-512 is the committed outer layer (D150,
untouched) and remains the inner circuit's hash until a measured ruling
says otherwise.

## Scope of M4's arithmetization

This milestone arithmetizes the ALGEBRAIC core of the batched verifier:
the rho-combination, the alpha-power folds, and the fold-output
equalities — 33 quadratic + 11 linear constraints per queried position at
T=4, f=4, r=2 (pinned, additive-only ratchet rows). The Merkle/hash
binding of claimed values to commitments is deliberately OUT OF SCOPE: it
is M5's cost center, where SHA-512-in-circuit vs Poseidon2-over-KoalaBear
(checkpoint recommendation 2) is decided on MEASURED gate counts, never
projected ones.

## Honest boundary

The M4 circuit proves fold-consistency of the claimed values. It does not
yet prove those values are bound to the committed roots — that binding is
exactly the recursion M5 composes, and its floor appendix (union bound
per design §5) is a hard gate before M5 merges.

## FOUNDER RULING (2026-12-03)

**Option B adopted: Blake3 for the recursive verifier's inner circuit.**
- The OUTER committed layer stays SHA-512 (D150) — untouched, audited.
- The INNER circuit adopts Blake3 (~5-10x fewer gates than SHA-512
  in-circuit) — the WORK lands in K1 (Nova-style verifier folding,
  post-launch), not now.
- Discipline: the change obeys test-14 cross-field differential and
  requires its own composed-floor appendix before K1 merges it.
- Poseidon2-over-KoalaBear remains a post-launch alternative to be
  MEASURED against Blake3 during K1's design phase — the more advanced
  option wins on measured gate counts, not preference.
- Until K1 ships, every committed artifact stays SHA-512; this ruling
  changes the design destination, not today's wire.
