# FRI Commitment Layer (rec 7)

## Parameters

| Parameter | Value | Why |
|---|---|---|
| Field | p = 3·2^30 + 1 = 3221225473 | 2-adicity 30 → clean power-of-two domains |
| Generator | 5 | primitive root mod p |
| Hash | SHA-512 (D150) | 64-byte digests; constants generated from first principles; differential-validated vs hashlib |
| Leaf encoding | 4-byte big-endian field element, domain-separated prefix | G5 discipline |
| Rounds | log2(N) − 1 | fold until the layer has 2 elements |
| Queries | Q (caller-chosen, FS-derived indices) | soundness ~ (d/N)^Q |

## Fiat–Shamir derivation (byte-exact, both languages)

    alpha_i   = int(SHA-256("HARMOS-FRI-ALPHA" || round_be4 || root_i)) mod p
    seed      = SHA-256("HARMOS-FRI-QUERY" || roots… || final_be4×2 || N_be4 || Q_be4)
    index_t   = int(SHA-256(seed || t_be4)) mod N

Because alphas bind to committed roots and indices bind to the full
transcript, proofs are deterministic: the same evaluations always yield the
same transcript. The differential test compares complete transcripts
(roots, final values, query indices) between Python and Rust — not just
accept bits.

## Folding rule

    f_{i+1}(x²) = (f_i(x) + f_i(−x))/2 + α_i·(f_i(x) − f_i(−x))/(2x)

The verifier replays the colinearity check per query per round, with both
revealed values authenticated against the round root. The final 2-element
layer is sent in clear and bound by the last round's checks.

## Honest boundary

- The claim proven is "the committed function is a polynomial of degree
  < N over the committed domain" — in the STARK composition this is the
  constraint-bound polynomial; the degree claim is relative to the
  committed domain size, exactly as FRI is used inside a real STARK.
- Soundness is the standard FRI argument: a prover whose function is not
  close to a low-degree polynomial is caught per query with probability
  ≈ 1 − d/N; Q queries amplify this to 1 − (d/N)^Q.
- The hash is an injection point: the hash is an injection point: both languages implement SHA-512
  natively (D150 compliant, 64-byte digests).

## Differential contract

Python (`harmos.lib.kun.fri`) and Rust (`harmos-kun-rs::fri`) agree on:
field arithmetic, domain generation, leaf/node hashing, alpha and query
derivations, fold arithmetic, Merkle orientation (even index = left).
The test suite proves transcript equality for N ∈ {8, 16, 32, 64, 256}
and identical accept/reject decisions under tampering.
