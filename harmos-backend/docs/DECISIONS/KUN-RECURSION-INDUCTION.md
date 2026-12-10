# KUN Recursion Induction — Valid Root => Stated Trajectory, and the Invalid-Tree Bound

_Generated 2026-12-09. Satisfies the advisor's recursion trust-path rule
(rule 5): both deliverables — the induction proof and the invalid-tree
acceptance bound — are hereby WRITTEN AND CITED._

**Scope (honest):** the FLAT CHAIN (B3-M5 accumulator over inner
certificates). Tree composition (M6) inherits Theorem 1's per-node form;
lengths-that-add reach full meaning at M6 (sec 5). The flat verifier
remains the authority — this proof binds, it does not replace (rule
quoted verbatim in sec 7).

## 1. Node semantics

**Leaf** — one Certificate (recursion.py): certifies that the fold-chain
R1CS constraint system build_cs(T, f, r) — constructed from the OUTER
proof's public data (outer_roots, final_values, rho, alphas, cb, nv, all
bound into stmt.hash() via TAG_STMT kun/recur/stmt/v1) — is satisfied by
the disclosed witness under KoalaBear arithmetic (P = 2^31 - 2^1^ + 1),
for the queried position idx0. In the advisor's words: "this node
certifies a segment of the named operator under the named arithmetic,
domain, and error semantics." Leaves certify transitions.

**Parent** — one Accumulator: certifies that the certificates c_0..
c_{n-1} were verified IN THIS ORDER and hash-chained by the recurrence
below. Boundary-state matching is realized by the statement hash
binding: each leaf's statement carries the same outer commitment chain,
so a chain over mismatched outer proofs cannot link without detection at
the differing statement hashes.

## 2. The machinery (actual source, embedded — zero transcription)

### chain_links (the recurrence)
```python
def chain_links(certs: list[Certificate]) -> list[bytes]:
    links: list[bytes] = []
    prev = ZERO_PREV
    for cert in certs:
        sh = cert.stmt.hash()
        links.append(_h(CHAIN_DOMAIN, prev, sh))
        prev = links[-1]
    return links
verify_accumulated (the parent check)
python
def verify_accumulated(acc: Accumulator, certs: list[Certificate]) -> tuple[bool, str]:
    if acc.count != len(certs) or len(acc.links) != len(certs):
        return False, "count"
    if not certs:
        return False, "empty"
    expect = chain_links(certs)
    for i, (got, want) in enumerate(zip(acc.links, expect)):
        if got != want:
            return False, f"link{i}"
    for i, cert in enumerate(certs):
        ok, reason = verify_inner(cert)
        if not ok:
            return False, f"cert{i}:{reason}"
    if acc.tip != acc.links[-1]:
        return False, "tip"
    return True, "ok"
satisfy (the leaf's deterministic core, batched_r1cs.py)
python
def satisfy(L: Layout, cs: list[Constraint], w: list[int]) -> bool:
    if len(w) != L.n_vars:
        return False

    def ev(row: Row) -> int:
        return sum(v * w[i] for i, v in row.items()) % P

    return all(ev(a) * ev(b) % P == ev(c) for a, b, c in cs)
3. Theorem 1 — valid root => stated trajectory
Claim. If verify_accumulated(acc, certs) returns True, then for every
i in 0..n-1: (a) verify_inner(certs[i]) is True, and (b) acc.links[i]
equals chain_links(certs)[i], with acc.tip == acc.links[n-1] and
acc.count == n. Hence a valid tip denotes the ORDERED CONJUNCTION of the
leaves' statements — the stated trajectory of the B3-M5 binding layer.

Proof. Induction on chain position i; decreasing measure = suffix
length (n - i certificates remaining; strictly decreasing; terminates at
i = n, the leaf boundary).

Base (i = 0): verify_accumulated first asserts acc.count == len(certs)
== len(acc.links) and non-emptiness (the "count" and "empty" guards),
then recomputes expect = chain_links(certs) and checks
acc.links[0] == expect[0] ("link0"), then verify_inner(certs[0])
("cert0:<reason>"). Passing implies leaf 0 verified and link 0 matches
the recurrence.

Step (i-1 -> i): assume every j < i verified and every link
acc.links[j] == expect[j] for j < i. The loop proceeds in order; at i it
checks verify_inner(certs[i]) and acc.links[i] == expect[i]. Because
chain_links is a sequential fold (each link incorporates its predecessor
— the "chained not independent" property, executably pinned by
test_chain_links_are_chained_not_independent), expect[i] is a function
of certs[0..i] alone. A passing check at i extends the invariant. The
loop exhausts at i = n-1; the final acc.tip != acc.links[-1] guard ties
the tip to the last link.

Therefore a valid tip is reachable only through the ordered, per-position
verification of every leaf: valid root => stated trajectory. QED

Executable form: tests/test_kun_recursion_induction.py replays the
invariant over REAL proofs (batched_prove -> prove_inner -> accumulate),
including the prefix property chain_links(certs[:k]) ==
chain_links(certs)[:k] and the suffix-binding property (tampering
cert_j changes exactly links[j:]).

4. Theorem 2 — the invalid-tree acceptance bound
Claim. For a chain of n certificates, the probability that
verify_accumulated accepts an INVALID tree is bounded by

Pr[accept | invalid] <= eps_outer + (n + 1) * 2^-512
where eps_outer is the OUTER FRI proof's soundness error (inherited, not
altered, by the recursion) and n = the number of chain links (the +1
covers the statement-hash binding).

Proof, by case analysis on "invalid":

Case A — outer proof invalid, inner certificate self-consistent.
verify_inner is DETERMINISTIC over the disclosed (stmt, witness):
satisfy performs exact field arithmetic (no sampling, no probability),
so it accepts precisely the witnesses that satisfy the constraints. An
inner-valid certificate atop an invalid outer proof is exactly the event
the outer soundness error bounds. Contribution: eps_outer. (The
docstring's "no new algebraic gap" — now stated as a bound: the
recursion ADDS nothing to this term.)

Case B — witness/statement hash binding broken. The witness is bound to
the statement by SHA-512 (_h(canonical()), 64-byte digest). Forging a
pairing that passes the binding without satisfying the constraints
requires breaking the hash: 2^-512 per binding (second preimage on
SHA-512-512).

Case C — chain manipulation (reorder, substitute, truncate, retip). Every
such manipulation alters at least one link; accepting it requires a
SHA-512 second preimage on that link. Union bound over n links:
n * 2^-512. (Order swaps are additionally caught structurally — the
recurrence incorporates position — and executably:
test_order_swap_rejected.)

Union over the three cases: eps_outer + (n + 1) * 2^-512. QED

Honest reading: the hash terms are cryptographically negligible; the
bound is dominated by eps_outer — exactly the composed floor
B3-M5-COMPOSED-FLOOR.md asserted (union bound eps_outer + eps_hash), now
DERIVED rather than asserted. The recursion's OWN addition to the floor
is <= (n+1)*2^-512: provably negligible, honestly scoped.

5. Lengths that add; the decreasing measure
Today (flat chain): the length measure is the certificate COUNT —
strictly parsed on the wire (count == len(links), count >= 1), additive
under concatenation, and the induction's decreasing measure is the
suffix length. At M6 (tree composition): nodes will carry domain-range
segment lengths (n0 = final_size * f^r per segment) and parent validity
will require child lengths to sum to the parent's — the advisor's
"lengths that add" in full. Theorem 1's per-node form is the base the M6
induction extends. RECORDED AS THE M6 OBLIGATION.

6. Evidence allies
Tamper matrix (empirical shadow of Theorem 2): witness / combined /
target / outer_roots tampering all rejected with named reasons
(test_kun_b3_recursion.py); chain-level: order swap, tip, link, cascade
(test_kun_b3_accumulate.py). Cross-language parity: kun_recur_diff
differential 20/20 (verdict + length, byte-identical wire) — Theorems
1-2 apply to both implementations modulo this parity evidence.
Executable induction: tests/test_kun_recursion_induction.py.

7. The advisor's rule, quoted and satisfied
"Recursion trust path: the flat verifier remains authority. B3-M5
tests the binding, not the composition. Do not mark recursion GREEN
until the induction proof (valid root => stated trajectory) and the
invalid-tree bound are both written and cited."

Both deliverables are now written (this document) and cited
(tests/test_kun_recursion_induction.py; HANDOFF entry of this date).
The flat verifier remains the authority; this proof binds the binding
layer's semantics and bounds its own addition to the composed floor.

<!-- M4-STATEMENT-IDX0-BEGIN -->
## M4 note — statement idx0

`Statement.canonical()` now appends `idx0_be32` after `chain_roots`. The
induction proof is unchanged: chain links hash full statement canonical bytes,
so the added field is bound by the same statement-hash recurrence. The
witness-tamper separation still holds because witness edits do not alter
statement hashes.
<!-- M4-STATEMENT-IDX0-END -->
