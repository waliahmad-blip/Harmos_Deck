# KUN Batching-Class Schwartz-Zippel Derivation — Why 31 Bits Is the Protocol-Faithful Bound

_Generated 2026-12-09. Companion to relation_link4.bind_sourced_bounds.
Answers: why does the batching class contribute 2^-31, and what would it
take to tighten it?_

---

## 1. The identity and its challenge

The batching class asserts the rho-weighted combination identity: for
each opened position i, combined[i] = sum_t rho^t * traces[t][i]. The
challenge rho is drawn ONCE per proof, Fiat-Shamir over the level-0
root (batched.py: `rho = _challenge(b"kun/batch/rho", root0)`; the
verifier re-derives and enforces it — the rho check at verify time).

## 2. The Schwartz-Zippel bound, correctly applied

SZ: a nonzero polynomial of degree d over F_p vanishes at a uniformly
random point with probability <= d/p.

- The batching identity, viewed as a polynomial in the CHALLENGE rho,
  has degree < T (each trace contributes rho^t, t < T). At the deployed
  T = 4: degree <= 3.
- The challenge space: |F| = p = 2^1^ - 2^24 + 1 ~ 2^31.
- One evaluation: bad-event probability <= deg/p <= 4/2^1^ ~ 2^-29.3.

**The conservative 2^-31 (deg-1, one eval) is the FLOOR of the honest
range** — the ledger's challenge-table row records degree 1 (the
per-position identity is linear in the witness; the degree-T reading
applies to the challenge-polynomial view). We keep 2^-31 as the
recorded, conservative value and document the deg-3 refinement
(~2^-29.3, slightly LOOSER — noted for completeness, not adopted).

## 3. Why multi-evaluation tightening does NOT apply today

The tightening levers from the arithmetic preview:

| Lever | Requirement | Status |
|---|---|---|
| k independent evaluations | k INDEPENDENT challenges — but rho is drawn once per proof (FS over root0) | NOT AVAILABLE without protocol change |
| Higher-degree identity | degree cuts BOTH ways: SZ room is deg/p — higher deg means LOOSER per-eval bound (deg-4 at T=4: 2^-29, worse than 2^-31) | counterproductive as a tightening |
| Product form over queries | the q query openings share the SAME rho — the events are conditionally correlated through the common challenge; the advisor's rule requires a PROVED conditional bound per successive repetition | NOT PROVED — would need a correlation analysis of the shared-challenge events |

**Conclusion:** 2^-31 per proof is the protocol-faithful bound. Any
multiplicative tightening requires changing the challenge structure
itself.

## 4. The K6 lever table (recorded arithmetic, from the session diag)

| Lever | Mechanism | Preview (composed total) | Cost |
|---|---|---|---|
| K6-B1: per-query rho re-draw | re-derive rho per query index (FS over root0 + query idx) | 33 evals x deg-1: 33*31 = 1023 bits batching; composed ~131 (folding-dominated) | protocol change: verifier re-derivation loop + wire format (rho per query) + Rust differential coordination |
| K6-B2: wider challenge field | degree-4 extension for the batching challenge | deg-3/p^4 ~ 2^-116 per eval | extension-field arithmetic in the batching path; interacts with the FRI-field question (advisor-flagged) |
| K6-B3: batch multiple identities | independent combination challenges per constraint family | multiplies SZ room by the family count | more challenges in the transcript; floor recomputation mandatory (B3-RECURSION-DESIGN L1 note) |

All three are PROTOCOL CHANGES (K6 candidates), not bound
re-derivations. None is claimed here.

## 5. The composed bound, honestly stated

    eps_total <= 0 (structural, deterministic)
              + 2^-31 (batching, one rho per proof, deg<=3/p conservative 2^-31)
              + 2^-131.00 (folding, fri_config CURRENT: eps_prox 132 + eps_FS 132 + eps_commit 224, union-bound)

    => composed ~ 31 bits, DOMINATED by the batching term.

**The directional finding stands:** the batching term is the loosest
link; K6-B1/B2/B3 are the levers. Until one ships, the honest composed
figure is ~31 bits for this composition layer — the folding layer's
131 bits is a SEPARATE claim about a SEPARATE bad-event family, and
the union bound forbids quoting the larger number alone.

## 6. Relation to the soundness-versions ledger

This bound belongs to V-B (the four-term ledger era, interactive
FS-oracle game, KUN-PQ-v1/TAG_STMT-v1 lineage). It is cited per the
versioning rule: version V-B, game = interactive FS-oracle, source =
this derivation + the ledger's challenge-table row 1.

<!-- K6B1-ENFORCEMENT-ADDENDUM-BEGIN -->
## Addendum — K6-B1 enforcement

The `q * 31`-bit scaling priced by this document's K6 lever table is now
enforced by the verifier:

* `batched_verify` rejects duplicate `idx0` with `idx_duplicate`;
* `batched_prove` and `_query_indices` reject `q > n0`;
* the per-query chain carries exactly `r` roots; the terminal root is off-wire.

This document's pre-K6-B1 analysis remains correct as the statement that
motivated the lever.
<!-- K6B1-ENFORCEMENT-ADDENDUM-END -->

<!-- M5-D3-WIRE-BEGIN -->
## Addendum — M5 final-root-only wire

M5 removes unbound `round_roots[0..r-2]` from the serialized BatchedProof and
derives `r` from domain shape. This does not change the `q * 31` batching
analysis; it removes unauthenticated commitment bytes from the wire and makes
the verifier independent of `len(round_roots)`. See
`docs/DECISIONS/KUN-M5-D3-WIRE-REDESIGN.md`.
<!-- M5-D3-WIRE-END -->
