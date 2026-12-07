# KUN A6 Blinding Layer - Runtime Audit Notes

Date: 2026-12-07
Status: <!-- HARMOS-STATUS:a6-audit --><span style="color:#b77900"><strong>PARTIAL - Source read, dynamically exercised, design doc read; two doc-vs-code divergences found; no ZK claim made</strong></span><!-- /HARMOS-STATUS:a6-audit -->
Method: every claim below is backed by runtime execution (signatures
introspected via inspect, behaviors exercised) and by the full read of
zk_blinding.py (154 lines) and docs/ZK.md (71 lines). Nothing authored
from guesses.

## Finding 1 - Challenge-domain mismatch (ledger vs implementation)

KUN-SOUNDNESS-LEDGER.md's challenge-sequence table (step 4) records the
ZK blinding challenge as KoalaBear, degree 1, domain p. The
implementation derives challenges as SHA-512(prefix || nonce || counter)
- 512-bit digests over exact integers bounded by 2^251
(zk_blinding.py FIELD_BOUND) - not KoalaBear field elements. The ledger
row does not describe the implemented challenge derivation. Resolution:
either re-derive blinding challenges into KoalaBear elements and pin
the encoding, or correct the ledger row to the SHA-512/2^3^ reality
and account for it in the hash inventory (SHA-512 becomes a THIRD hash
instance alongside BLAKE3 and Poseidon2).

Interpretive correction recorded: an earlier audit note read the "1"
in that row as a masking polynomial degree; it is the challenge degree
in the challenge-sequence table. The misread is superseded by this
finding.

## Finding 2 - Perfect-secrecy divergence (design doc vs code)

docs/ZK.md documents the split as s1 uniform in [0, FIELD_BOUND) with
s2 = v - s1 mod FIELD_BOUND, and claims information-theoretic perfect
secrecy. That claim is TRUE for the documented construction. The
implemented split() instead draws s1 = randint(0, v) - uniform on
[0, v] - to guarantee exact integer reconstruction without wraparound.
Under the implemented variant the share distribution's SUPPORT depends
on v: observing s1 proves v >= s1. Magnitude information leaks. The
code docstring's "perfect secrecy" claim is inaccurate for the
implemented variant. Resolution: either implement the documented
mod-bound split (recovering perfect secrecy, adding wraparound
discipline) or reword both docstrings to claim only magnitude-bounded
leakage; in both cases a ZK distinguisher experiment (recovering v's
magnitude band from shares faster than guessing) must be added -
soundness tests cannot catch this.

## Finding 3 - Threat model is semi-honest only

Both ZK.md and the blind_open_gate docstring state the semi-honest
two-share model. Malicious-model security (a prover choosing
share distributions adaptively) is out of scope of the current design.
Recorded as a named limitation.

## Finding 4 - Integration and test status (better than feared)

A6 is NOT an isolated module: src/harmos/lib/kun/blinded_prover.py
integrates it into the prover path (rec-6 blinding). Test coverage
exists: tests/test_kun_zk_blinding.py and
tests/test_kun_blinded_prover.py, including a Rust differential
(kun_zk_blinding binary, skipped when unbuilt). Whether the blinded
prover is on an ACCEPTING verifier path is unverified - that is the
same class of question as the advisor's decisive FRI-field check
(HARMOS-STATUS:fri-field-binding) and joins its queue.

## What this audit does NOT establish

No ZK property is claimed for the implemented variant (Finding 2
denies it). No soundness contribution is claimed. The A6 layer's
security depends on its Fiat-Shamir derivation, its sharing algebra,
and its transcript integration - each requiring its own review. This
audit records what the code IS, dynamically verified.

## Resolution queue

1. Resolve Finding 1 (challenge domain): re-derive into KoalaBear or
   correct the ledger; add SHA-512 to the K5 hash inventory.
2. Resolve Finding 2 (secrecy divergence): implement the documented
   split or reword the claims; add the distinguisher experiment.
3. Determine whether blinded_prover is on an accepting verifier path
   (joins the fri-field-binding queue).
4. Classify the 28 masking sites (k5_masking_audit) against A6's
   actual mechanism now that the design doc is read.
