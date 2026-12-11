# KUN Challenge-Function Discipline

_Generated challenge_sites_inventory.json scan; machine-readable inventory committed alongside._

## Role table (every FS/challenge derivation site in the KUN tree)

| Role | Site | Primitive | Draw | Reduction | Status |
|---|---|---|---|---|---|
| Production FS challenges (rho, alphas) | `batched._challenge` | SHA-512 | 128-bit (`[:16]`) | mod P (31-bit field) | ACTIVE |
| Confidential-profile masking challenges | `zk_blinding.derive_challenge[_stream]` | SHA-512 | full | as-drawn | ACTIVE (KUN-CONF-EXP) |
| Link-7 scaffold binding | `query_binding` FS recompute | SHA-256 | 256-bit | bytes-compare | SCAFFOLD (test-only per Option A) |
| Merkle domain separation | `merkle_auth._apply_domain_separation` | SHA-256 | full digest | purpose/level tags | ACTIVE (Link-8) |
| Poseidon2 | `poseidon2_hb` | blake3-derived round constants | — | — | HASH CANDIDATE ONLY |

## Doctrine

1. **One derivation per role, domain-tagged.** Every challenge site tags its
   inputs (`kun/batch/rho`, `kun/batch/alpha`, `query_binding`,
   `merkle_tree/<purpose>`); cross-role replay is structurally excluded.
2. **Poseidon2 is a candidate, never a deployment.** Per the advisor review:
   an exact instance and mode must be approved — the name "Poseidon2" is not
   a specification. Today Poseidon2 appears in **zero executable
   challenge-derivation lines** (co-occurrence scan: 0; inventory JSON
   records them). It is the inner-hash candidate only (round constants via
   certified blake3).
3. **Entropy ceiling note for the FS budget:** the production challenge draw
   is 128 bits (`sha512[:16]`) reduced into the 31-bit field. Any FS
   soundness term (eps_FS) must assume at most 128-bit draws — a 256-bit
   hash does not buy 256 bits of challenge entropy at this reduction.
4. **Scaffold confinement:** the SHA-256-based binding in `query_binding`
   is confined to the Link-7 scaffold path (test-only stand-in mode per the
   Option A ruling); production proofs derive challenges exclusively via
   `batched._challenge`.

## Answer to the advisor open item

"Challenge-function discipline alignment (sha256 vs Poseidon2 paths)": the
deployed challenge function is **neither** sha256 nor Poseidon2 — it is a
SHA-512-based 128-bit draw reduced mod P (table above). sha256 appears only
in scaffold/merkle roles; Poseidon2 holds zero challenge roles. Alignment
obligation discharged at the inventory level; any future Poseidon2 challenge
role requires the advisor's instance/mode review first.

<!-- M4-HARD-RHO-BINDING-BEGIN -->
## M4 — hard per-query rho binding

Production FS challenge sites remain SHA-512 128-bit draws mod P. The
per-query batching challenge `rho_q` is now recomputed from
`chain_roots[0]` and statement-carried `idx0_be32`; the base rho remains the
2-argument derivation from `outer_roots[0]`. No Poseidon2 challenge role is
introduced.
<!-- M4-HARD-RHO-BINDING-END -->

<!-- A2-NO-CHALLENGE-ROLE-BEGIN -->
## A2 benchmark challenge-role note

The A2 wide-digest benchmark is not a production challenge role and is not
part of the KUN proof wire. No Poseidon2 challenge role is introduced by A2.
Production FS challenge discipline remains SHA-512 128-bit draws mod P.
<!-- A2-NO-CHALLENGE-ROLE-END -->

<!-- Q300-CLOSEOUT-CHALLENGE-BEGIN -->
## Q300 closeout challenge note

The Q300 closeout dossier records challenge sites and FS research questions.
It does not add a Poseidon2 challenge role and does not change production FS
challenge discipline. Production FS challenge sites remain SHA-512 128-bit
draws mod P.
<!-- Q300-CLOSEOUT-CHALLENGE-END -->

<!-- M1-SHARED-DERIVATION-BEGIN -->
## M1 — shared derivation module landed

Production FS challenge sites remain SHA-512 128-bit draws mod P. Python and
Rust now delegate challenge derivation to `challenge_sites` modules, closing
the structural root cause of duplicate named challenge derivations.
No Poseidon2 challenge role is introduced. No Q300 red gate is flipped.
<!-- M1-SHARED-DERIVATION-END -->


<!-- A3-CHALLENGE-ORDER-BEGIN -->
## A3 challenge-order note

The A3 exact transcript specification records the production FS challenge
order and the shared `challenge_sites` derivation roles. No Poseidon2
challenge role is introduced. Production FS challenge discipline remains
SHA-512 128-bit draws mod P.
<!-- A3-CHALLENGE-ORDER-END -->
