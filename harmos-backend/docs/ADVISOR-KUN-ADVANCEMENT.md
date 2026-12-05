# Advisor Prompt — Can the KUN Equation Be Made More Advanced?

**Status:** prompt for an external cryptography advisor. Paste the
"THE PROMPT" section into the advisor's chat.

## Context the advisor needs

Harmos's KUN-PQ is a founder-invented proof construction:

- **Operator:** a 9-term KUN operator (the physics kernel), compiled
  via 6-section R1CS into algebraic constraints.
- **Commitment:** FRI over KoalaBear (transparent, no SRS).
- **Convergence:** an SOS (sum-of-squares) certificate constraining
  the iterative proof.
- **Blinding:** zero-knowledge blinding for confidential values.
- **Soundness:** 124.83 bits, documented in
  `docs/DECISIONS/KUN-SOUNDNESS.md` (the 17-bit grinding correction).
- **Compression:** 7.74x measured recursive proof compression, floor
  preserved.
- **Implementations:** Python + Rust + Go, byte-identical differentials.
- **Formal:** Lean proves the fold's completeness and soundness; the
  transcript binding is an EasyCrypt axiom.

## THE PROMPT (paste this)

> You are a cryptography advisor reviewing a novel proof construction.
> The construction is called KUN-PQ. Here is what it does:
>
> 1. A 9-term operator (the "KUN operator") is compiled into a
>    6-section R1CS constraint system over the KoalaBear field
>    (p = 2^31 - 2^1^ + 1).
> 2. The R1CS is committed with FRI (transparent setup, no SRS).
> 3. An SOS (sum-of-squares) certificate constrains the iterative
>    proof's convergence.
> 4. Zero-knowledge blinding hides confidential witness values.
> 5. The soundness floor is 124.83 bits (17-bit grinding correction
>    documented).
> 6. Recursive proof compression is 7.74x, floor preserved.
> 7. The inner hash is Poseidon2 over KoalaBear (ruled 2026-12-05);
>    the native transcript is Blake3.
> 8. Three implementations (Python, Rust, Go) are byte-identical.
>
> **Question 1:** Is the 9-term operator + 6-section R1CS + SOS
> certificate a sound arithmetization? What are the known attack
> surfaces (algebraic, Gröbner, interpolation)?
>
> **Question 2:** Can the construction be made more advanced? Consider:
> - Replacing the SOS certificate with a stronger convergence proof
>   (e.g., a sumcheck-based convergence argument).
> - Adding a lookup argument (LogUp) for the non-linear terms.
> - Upgrading FRI to WHIR or BaseFold for smaller proofs.
> - Adding a GKR layer for the operator's matrix multiplications.
> - Any 2024–2026 advance that supersedes the current stack.
>
> **Question 3:** What is the honest soundness of the current
> construction? Is 124.83 bits defensible, or is there a gap the
> documentation misses?
>
> **Question 4:** If you were to redesign KUN-PQ today, what would
> change? Be specific — name the primitive, the field, the commitment
> scheme, and the soundness argument.
>
> Answer in order. Be blunt about weaknesses. Do not assume the
> construction is sound because it is documented.

## What to do with the answer

1. Record it in `docs/DECISIONS/KUN-ADVISOR-REVIEW.md`.
2. Any "more advanced" suggestion becomes a K6/K7 candidate.
3. Any soundness gap becomes a K5 audit finding.
