# KUN Confidential Layer — Encryption Composition Decision

**Date:** 2026-12-07
**Status:** <!-- HARMOS-STATUS:confidential-layer --><span style="color:#b77900"><strong>🟡 PARTIAL — Direction recorded; first prototype landed; advisor review 4 pending</strong></span><!-- /HARMOS-STATUS:confidential-layer -->
**Supersedes:** nothing. **Depends on:** KUN-ADVISOR-REVIEW-3 (standing findings), KUN-ADVISOR-REVIEW-4 (pending — this doc's interlock section is a placeholder until it lands).

## The founding distinction

KUN does not become an encryption scheme. Encryption protects data from
being read; KUN lets a verifier check a precisely defined claim about a
computation. The confidential layer is their **composition**: encrypt and
commit first, then prove properties about the committed form — with the
zero-knowledge property (witness hiding) implemented and proved
separately, never assumed.

## The three tiers

| Tier | Scope | Status | Hard dependency |
|---|---|---|---|
| 1 — Hiding commitments + witness privacy | Hiding commitment over the field; masking degrees promoted from K5 audit item to product feature | Prototype landed (`dev/kun/k6_confidential_commitment.py`); masking accounting still open | I300 statement + FRI gates close FIRST; hiding swap designed now, enabled after |
| 2 — Proofs over ciphertexts | In-circuit symmetric cipher (ZK-friendly), key-commitment binding, F1-rooted key hierarchy | Not started | Tier 1 + approved hash/cipher instance and mode (advisor standing finding) |
| 3 — FHE + SNARK composition | Compute on ciphertexts, prove the evaluation | Out of 12-month scope | Research frontier; revisit after I300 |

## The dependency chain (rigid)

1. Close `KUN-I300-STATEMENT-GATE` and `KUN-I300-FRI-THEOREM-GATE`
   (transparent soundness first — a private proof of an unproven
   statement is worthless).
2. Land the masking-degree accounting (existing K5 open item).
3. Swap transparent commitments for hiding ones; soundness argument
   largely unchanged (binding and hiding are independent properties),
   but the zero-knowledge claim needs its own proof and review.
4. Tier 2 if the market wants it.

## What the first prototype establishes — and does not

`k6_confidential_commitment.py` provides a hash-based hiding commitment
with canonical framing and a mandatory 256-bit randomness floor.
Binding is computational (hash collision resistance). Hiding is
computational in the random-oracle model. It does NOT provide
statistical hiding, Pedersen-style structure, or zero knowledge, and it
is wired into no statement or verifier. The in-circuit hash
instantiation is deliberately open, gated on the hash-instance/mode
review.

## Interlock with the soundness track (PLACEHOLDER)

Pending KUN-ADVISOR-REVIEW-4 (question Q8). Working rule until then:
when the tracks conflict, soundness wins; no confidential-layer
component deploys before its named review gate; transcript randomness
is never reused across tracks.

## Founder action items

1. Return the KUN-ADVISOR-REVIEW-4 answer (prompt issued 2026-12-07).
2. Obtain the Theorem 1.2 paper text (blocks the FRI gate, not this
   track).
