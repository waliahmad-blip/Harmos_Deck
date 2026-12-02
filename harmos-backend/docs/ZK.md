# ZK Blinding Layer (A6)

## Threat model

The R1CS is transparent: the verifier sees the witness — rho, U, Lambda,
every intermediate. For a public verification story ("prove the residual is
below tau without revealing the state"), the witness must be blinded.

## Construction: two-share additive splitting

Every secret value v is split into two shares:

    s1 = random in [0, FIELD_BOUND)
    s2 = v - s1  (mod FIELD_BOUND)

Properties:

1. **Perfect secrecy.** s1 is uniform, so s2 = v - s1 is uniform
   independently of v. Either share alone reveals zero bits of v.
   Information-theoretic — no computational assumption, no trusted setup,
   no SRS (test 12 of the twelve is satisfied by construction).
2. **Exact reconstruction.** s1 + s2 = v over the integers when the split
   is done without modular wraparound (guaranteed by bounding s1 <= v for
   non-negative v, or by two's-complement discipline for signed values).
3. **Composability.** Linear combinations of blinded values are blinded:
   split(a) + split(b) = split(a+b) share-wise. Every linear constraint in
   the R1CS can be evaluated on shares directly. Multiplication gates
   require the multiplier to reconstruct (open) — the standard
   semi-honest two-share model.

## Fiat–Shamir challenges

Blinding factors are derived per-session from a transcript hash:

    challenge = SHA-512(transcript_prefix || session_nonce || counter)

The transcript prefix binds the circuit description (section IDs, dims),
the session nonce binds the proof instance, and the counter separates
successive derivations. Challenge reuse across proofs is thereby
structurally prevented: a different nonce or counter yields a different
stream.

## What this layer is NOT

- Not a full zkSNARK. The verifier still sees constraint counts and the
  commitment structure. This layer hides witness VALUES, not the circuit.
- Not interactive. No Sigma protocols, no commitments-with-challenge-
  later. The two-share split is the entire hiding mechanism.
- Not a substitute for the FRI layer (tests 11/12). FRI makes the proof
  transparent and post-quantum; this layer makes the witness private.

## Integration order

1. Prover splits the witness vector share-wise.
2. Share 1 goes to the verifier's view; share 2 is the prover's blinder
   (or, in the two-operator model of §26, one share per operator).
3. Linear constraints are checked share-wise; each side proves its half.
4. Multiplication gates are opened once per gate with a Fiat–Shamir
   challenge selecting WHICH gate opens — the rest stay hidden.

## Cost

Splitting: O(n) randomness for n witness values. Checking linear
constraints share-wise: 2x the linear work, zero extra multiplications.
Opened multiplication gates: expected O(log n) by challenge sampling for
spot-check soundness, or all gates for full soundness (2x mult work).

## Status

Implemented: split/reconstruct, vector blinding, Fiat–Shamir derivation,
statistical uniformity tests, differential Python/Rust.
