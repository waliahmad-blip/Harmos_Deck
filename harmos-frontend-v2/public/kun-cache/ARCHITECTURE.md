# KUN — Architecture

**Papers: separate, but one programme.** KUN-1 is the core paper and the citation root; KUN-12, KUN-313 and KUN-50000 quote its figures; the resubmission is KUN-1.

**The four concerns.** Soundness alone is not the goal. Every figure is published only when it is sound, fast, accurate and secure at the same time, and every claim is backed by an SRE-grade result a third party can reproduce.

## 1. The layers

| layer | package | what it is |
|---|---|---|
| KUN-1 | `kun/` | the proof system |
| KUN-12 | `dev/kun/` | the conformance factory |
| KUN-313 | `kun-attack/` | the attack layer, a sibling that depends on KUN and is never imported by it |
| KUN-50000 | `kun-ledger/` | the evidence chain |

## 2. The sponge

A wide sponge over 64-bit lanes. State is `LANES * 64` bits, rate is 512 bits, capacity is `LANES*64 - 512`. The permutation is quarter rounds on aligned blocks of four lanes, then the stride ladder, then a lane rotation, then a round constant.

The stride ladder is the part that matters. For each doubling stride `h` below `LANES`, every lane XORs a rotated copy of the lane `h` away, in place and forward. The inverse runs the strides in reverse with `j` descending. The invariant is that the backward dependency cone of lane 0 reaches the full state in round 1, and a negative test must fail when the ladder is off.

| sponge | lanes | capacity | output | squeezes |
|---|---|---|---|---|
| W2304 | 44 | 2304 | 2560 bits | 5 |
| W6144 | 104 | 6144 | 6144 bits | 12 |
| W30208 | 480 | 30208 | 30208 bits | 59 |
| W60160 | 948 | 60160 | 60416 bits | 118 |

## 3. The fields

`FP = 3221225473 = 3*2^30 + 1`, a 31-bit prime with 2-adicity 30. Extension fields are built as `F_p[x]/(f)` with `f` certified irreducible.

| degree | modulus | certificate |
|---|---|---|
| 11 | trinomial | SymPy |
| 34 | `x^34 + x + 106` | SymPy |
| 128 | `x^128 + 1630978588*x + 241093507` | SymPy |
| 254 | `x^254 + 59*x + 2` | SymPy |
| 768 | trinomial | SymPy |
| 1536 | `x^1536 - 5` | Capelli, three modular exponentiations |

The degree-1536 field uses a binomial rather than a trinomial because Capelli certifies it exactly in milliseconds, while a trinomial of that degree needs a Frobenius test that is hours in Python. Capelli is a theorem, so the field is proven irreducible either way.

## 4. The Merkle layer

Leaves and nodes are domain-separated. `leaf(v) = H(LEAF_PREFIX || be4(v), DEEP_DOMAIN)` and `node(l, r) = H(NODE_PREFIX || l || r, DEEP_DOMAIN)`. Prefixes are disjoint across rungs and from the legacy profile. A tree refuses an odd level rather than promoting silently.

## 5. FRI

`n0` evaluations, fold factor 2, `log2(n0)` rounds to one value, `q` distinct queries. Full elements are carried at every round, never a coefficient-0 projection. The verifier checks the query count, distinctness, chain length, index order, the Merkle path, the sibling, the fold consistency and the final value.

## 6. The transcript

Canonical order: protocol id, field id, hash parameters, blowup, query count, grinding bits, domain sizes, constraint digest, public inputs, then every commitment in order. Every prover message is absorbed before the challenge that depends on it. Query indices are derived from the committed roots, distinctly, without modulo bias.

## 7. The ledger

published = -log2( 2^-eps_prox + 2^-eps_FS + 2^-eps_commit )
quantum = min( 4*q_p , (FS - L)/2 , min(C,n)/3 )

Computed in log space with a shift by the minimum, so no term underflows. The minimum is a label, never the published figure. The commit term uses the profile's declared `QUERY_CAP`.

## 8. The module map

| family | python | rust |
|---|---|---|
| profile | `profile_scale.py`, `profile_kun*.py` | `profile_scale.rs`, `profile_kun*.rs` |
| sponge | `wide_digest*.py` | `wide_digest*.rs` |
| field | `ext_field*.py` | `ext_field*.rs` |
| Merkle | `merkle*.py` | `merkle*.rs` |
| challenges | `challenge_sites*.py` | `challenge_sites*.rs` |
| fold | `fold*.py` | `fold*.rs` |
| FRI | `fri*.py` | `fri*.rs` |
| transcript | `transcript*.py` | `transcript*.rs` |
| ledger | `fri_config.py` | `fri_config.rs` |
| factory | `dev/kun/rung_conformance.py` | `bin/gen_rung.rs` |

## 9. The language decision

| language | verdict |
|---|---|
| Rust | the production core: no GC, no data races, constant-time control, SIMD |
| Python | the oracle, the generators and the test vectors, never the production verifier |
| C++ | the CUDA boundary only, with checked lengths |
| Go | differential helpers only, outside the parity claim |

Go is rejected for the core because GC pauses make timing non-deterministic and memory cannot be pinned the way a sponge needs.

## 10. The consumption model

A consumer depends on KUN-1 for proofs and on KUN-50000 for evidence. KUN-12 is for whoever builds a new rung. KUN-313 is for whoever runs the red team. No consumer imports the factory or the attack layer.

## 11. The sponge round, in full

State is `LANES` 64-bit words. One round is four steps, in this order.

**Step 1, quarter rounds.** For every aligned block of four lanes `(a, b, c, d)`:

a += b; d ^= a; d = rotl(d, 16)
c += d; b ^= c; b = rotl(b, 12)
a += b; d ^= a; d = rotl(d, 8)
c += d; b ^= c; b = rotl(b, 7)

All additions are modulo 2^64. This is the ChaCha quarter round, applied to every block independently.

**Step 2, the stride ladder.** For each doubling stride `h` in `LADDER_STRIDES`, in increasing order, and for each lane `j` in increasing order:

s[j] ^= rotl(s[(j + h) mod LANES], 17)

In place and forward. The inverse runs the strides in decreasing order and `j` in decreasing order, which is exact because each step is an involution once the order is reversed.

**Step 3, lane rotation.** `s[j] = s[(j + 11) mod LANES]` for every `j`. The permutation has order `LANES / gcd(11, LANES)`.

**Step 4, round constant.** `s[0] ^= RC[r]`, where `RC[r]` is derived from `0x9E3779B97F4A7C15 * (r+1)` through two xor-shift-multiply steps.

**Why the ladder exists.** Without it, the backward dependency cone of lane 0 grows by four lanes per round, so at 480 lanes it reaches 56 of 480 after twelve rounds. With it, the cone reaches the full state in round 1. The conformance gate refuses a rung whose cone is short, and a negative test must fail when the ladder is off.

## 12. The field reduction, in full

For a binomial modulus `x^D - A`, an element is a `D`-tuple of coefficients in `[0, FP)`. Multiplication is schoolbook, then reduction:

for k from 2D-2 down to D:
c = r[k] mod FP
r[k-D] += A * c

For a trinomial modulus `x^D + c1*x + c0`:

for k from 2D-2 down to D:
c = r[k] mod FP
r[k-D] -= c0 * c
r[k-D+1] -= c1 * c

Inversion is the polynomial extended Euclidean algorithm over `F_p`, normalised by the inverse of the constant gcd. Zero has no inverse and raises, never returns zero.

**Irreducibility.** Every field carries a certificate. Degrees 11 to 768 use SymPy. Degree 1536 uses Capelli: `x^n - a` is irreducible over `F_p` iff `a` is not an `l`-th power for every prime `l | n` and, when `4 | n`, `a` is not in `-4 F_p^4`. For `n = 1536 = 2^9 * 3` that is three modular exponentiations, and the module re-checks them at import.

## 13. The FRI protocol, in full

**Prover.** Given `n0` evaluations of a polynomial of degree below `n0`:

1. Build the Merkle tree over the leaves `leaf(e) = H(LEAF_PREFIX || enc(e), DEEP_DOMAIN)`. Record the root.
2. Fold by two: `cur[i] = cur[2i] + alpha * cur[2i+1]`, where `alpha` is drawn from the last committed root.
3. Repeat until one value remains.
4. Derive `q` distinct query indices from the committed roots.
5. For each index, emit the chain: at each level, the pair `(v0, v1)` at the canonical even position, and the Merkle path to it.

**Verifier.** For each query:

1. Check the query count equals `Q` and the indices are distinct.
2. Recompute the expected indices from the committed roots and compare.
3. At each level, check the index matches, check the Merkle path against the root, check the sibling equals `leaf(v1)`, and check the carried value from the previous fold sits at the right position.
4. Fold the pair with the level's alpha and carry the result.
5. At the end, check the carried value equals the final value.

**What the verifier never does.** It never calls the prover. In Rust the verifier lives in `fri2000_verify.rs`, which does not import `fri2000`, so the compiler enforces it. A test reads the file and asserts the non-test code contains no reference to the prover.

## 14. The transcript, in full

The transcript absorbs, in this order, before any challenge is drawn:

1. protocol identifier and version
2. field identifier and modulus
3. sponge identifier and parameters
4. blowup and deep blowup
5. query count and grinding bits
6. domain sizes
7. the constraint system digest
8. every public input
9. every commitment, in order

Every prover message is absorbed before the challenge that depends on it. This is the Frozen-Heart defence: a challenge drawn before its message is absorbed lets a prover choose the message after seeing the challenge.

Query indices are derived from the committed roots by counter mode over the sponge, rejected if out of range, and deduplicated. The derivation is deterministic, so a verifier recomputes the same indices and rejects any proof whose indices differ.

## 15. The ledger, in full

eps_prox = q_p * (log2(blowup) + log2(deep_blowup))
eps_FS = d * log2(FP) + g - log2(t)
eps_commit = min(C, n)/2 - 2log2(QUERY_CAP)
published = -log2( 2^-eps_prox + 2^-eps_FS + 2^-eps_commit )
quantum = min( 4q_p , (FS - L)/2 , min(C,n)/3 )

The union bound is computed in log space with a shift by the minimum, so no term underflows and none is silently dropped. The minimum is a label, never the published figure.

**The commit term uses the profile's declared `QUERY_CAP`, not a global constant.** `profile_kun2000` declares 4096 and `profile_kun10000` declares 4096; a rung that needs 8192 declares 8192. `profile_scale.profile_for` takes the cap as an argument and computes `hash_bits - 2*log2(cap)`.

**What is proven and what is not.** `eps_commit` and `eps_FS` are proven given their assumptions. `eps_prox` and the deep term rest on up-to-capacity conjectures that Crites and Stewart disproved. The Chai-Fan bound is the proven replacement, and until it is implemented the published figure is not proven. `SECURITY.md` section 4 states this in full.

## 16. The union-bound lemma (KT-4)

The published figure is a valid bound only if it is at least the minimum of the three terms. The lemma:

published = -log2(2^-prox + 2^-fs + 2^-commit) <= min(prox, fs, commit)

**Proof.** All three terms are positive, so `2^-prox + 2^-fs + 2^-commit >= 2^-min`. Taking `-log2` of both sides reverses the inequality, giving `published <= min`. Equality holds only when one term dominates the other two by enough that the sum is indistinguishable from it in the working precision.

**The log-space computation.** A direct sum underflows once a term exceeds about 1074 bits, which is why the commit term was silently dropped in the first implementation. The fix is to shift by the minimum:

m = min(prox, fs, commit)
published = m - log2( 2^-(prox-m) + 2^-(fs-m) + 2^-(commit-m) )

Every shifted exponent is at most zero, so every term is at most one, so the sum is between one and three, and the logarithm is between zero and 1.585. Nothing underflows and nothing is dropped.

**What the lemma does not say.** It does not say the terms are valid bounds. It says that if they are, the published figure is a valid bound. The validity of each term is KT-1, KT-2 and the sponge bound, and those are separate.

## 17. The statement hash

The first transcript element is the hash of the statement. Without it, a proof produced for one statement verifies for another, which is the statement-substitution threat in `SECURITY.md` section 14.

The statement hash covers:

1. the profile identifier and version
2. the public inputs, in canonical order
3. the constraint system digest
4. the digest identifier and the field identifier

The hash is absorbed before any commitment, so a prover cannot choose a statement after seeing a challenge. A verifier recomputes it and rejects any proof whose first element differs.

## 18. The verifier as a total function

Any byte string yields accept or a typed rejection. Never a panic, never a hang, never an allocation larger than a stated bound. This is the property that answers the machine fuzzer, and it is the one most implementations get wrong.

The rules:

1. Every claimed length is checked against the remaining input and a profile cap before any allocation.
2. Every index is range-checked before use.
3. Every arithmetic operation on untrusted values is checked.
4. Every loop has a bound derived from the profile, not from the input.
5. Every parse rejects trailing bytes.
6. Every rejection carries a stable code, so a defender can alert on it without learning the witness.

The Rust verifier lives in `fri2000_verify.rs`, which does not import the prover, so the compiler enforces the separation. The test `verifier_module_does_not_import_the_prover` reads the file and asserts the non-test code contains no reference to the prover.

## 19. The ladder evaluation order

The ladder is a serial in-place chain: for each stride h, for j ascending,
s[j] ^= rotl64(s[(j + h) mod 948], 17). It is invertible by construction and it
diffuses fully, but it is serial, so a GPU kernel that runs it in one thread is
slow.

The same function can be evaluated as a level schedule. Within one stride, lanes
j < 948 - h read a source lane j + h that the pass has not touched yet, so they
depend only on pre-stride values. Lanes j >= 948 - h read a lane j + h - 948
that the pass has already updated. For every stride up to 474 the stride has
depth two: 948 - h parallel updates, then h. For h = 512 alone the second group
splits once more at j = 872, giving depth three. The ladder is therefore a
schedule of 21 wide levels, not a chain of 9480 steps, and it computes exactly
the same function.

The level schedule needs a snapshot for the first level, because lane j reads
lane j + h and lane j + h is also written in the same level. The snapshot is the
t buffer. Level one reads t, level two reads the updated s. The parity tests
FIRST_DIFF and ONE_ROUND_FIRST_DIFF are the guard, and both are None.

The simultaneous double-buffered step is a different function and a singular
one: the all-ones state is fixed by every rotation and every lane shift, so it
lies in the kernel of I + R P_h for every h. That is why the level schedule uses
a snapshot for level one and the updated state for level two, not a simultaneous
double buffer.

## 20. The nonlinear step and the cone

The round has two parts: the quarter-round mixing, which mixes four lanes, and
the ladder, which is the linear diffusion. The ladder induction (KT-3) proves
the cone of the ladder alone. It does not prove the cone of the round, because
the quarter-round is not pointwise per lane: it reads and writes four lanes at a
time.

If the quarter-round were pointwise per lane, the ladder's cone would be the
cone of the whole round and KT-3 would settle it. It is not pointwise. So KT-3
must be extended to the round, or the quarter-round must be shown not to widen
the cone beyond the ladder's. That is an open obligation, and it is the first
item of the KT-3 work.
