> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# DOMAIN GLOSSARY — 2027 dossier

| | |
|---|---|
| Compiled | 2026-11-10 |
| Tier | glossary |
| Sources | every definition below is the corpus's own usage, read from disk 2026-11-10: PARAMETERS.md §3/§4/§5/§9; the deck of record (31f08fe); docs/DECISIONS/KUN-CONSTRAINT-SYSTEM.md (v2 + Appendix B); HARMOS_MASTER_LEDGER_v1.6.md — D92, D93, D95, D98, D120, D121, E13, E14, C11, C20, line 826-830 (barzakh); ASK_CONTRACT.md §5/§11-§16; the dossiers 2.1-2.16. One definition per term, cross-referenced to its home; where homes disagree, the homes win. |
| Rule | dated + sourced or it does not exist |

## 1 · Cryptographic primitives

- **ML-DSA-87** — FIPS 204's largest parameter set: a module-lattice
  digital signature whose security is believed-hard (Module-LWE),
  not unconditional. On record: 4,627 B signature, 2,592 B public
  key; forging cost ~2^192 classical / ~2^128 quantum. Rung R1 of
  the PQ-100 ladder. Home: PARAMETERS §3; deck slide 5; D120 §2.
- **SLH-DSA** — FIPS 205's stateless hash-based signature
  (SLH-DSA-SHA2-256s: 29,792 B); security rests on the hash, not a
  believed-hard lattice. The root's second family - decided D83,
  wheel pending; rung R2. Home: PARAMETERS §3; D120 §2.
- **ML-KEM** — FIPS 203's key encapsulation (ML-KEM-768) for PQ
  transport; the only settable inputs are the seed slots d, z and
  the matrix seed - parameter sets fixed by the standard. Rung R5:
  wheel present, wiring pending. Home: KUN App B §10; D120 §2.
- **SHA-256 / SHA-384** — the receipt digest is SHA-256 (32 B; [SUPERSEDED by D140/D162: SHA-512 for every HARMOS digest];
  acceptable while the root is wider); the checkpoint-root target
  is SHA-384 (48 B; decided D85, unbuilt) [SUPERSEDED by D140/D162: SHA-512]; inside KUN-PQ's FRI
  layers, SHA-384 minimum - classical 2^192 collision, quantum
  2^128. Home: PARAMETERS §3; KUN §3.1; D85.
- **BHT collision bound** — the quantum collision bound
  (Brassard-Hoyer-Tapp): an n-bit hash holds 2^(n/3) quantum
  collision resistance - 2^85.3 at 256 bits, 2^128 at 384, 2^170.7
  at 512. The reason 256-bit hashing is not enough for a rung-7
  claim. Home: PARAMETERS §9; D85 §5.

## 2 · Anchoring, logs and standards

- **OP_RETURN** — Bitcoin's data-carrying output; the corpus's
  anchoring convention is its 80-byte form. Home:
  bitcoin-anchors-2027 §3; deck slide 5.
- **OpenTimestamps** — the Bitcoin commitment scheme the deck names
  for permanence: commitments "remain independently verifiable
  forever." Home: deck slide 5; bitcoin-anchors-2027 §4-§5.
- **RFC 6962** — Certificate Transparency's append-only Merkle-log
  standard; D95's alternative to MMR. As a comparator it fails
  R1, R3 and R7 (classical signatures, SHA-256 trees). Home: D95;
  D120 §3.
- **MMR** — the log-structure alternative to RFC 6962 consistency
  proofs; the choice between them is D95's open founder decision,
  free until the first anchored root (row 13: never entered). The
  corpus uses the abbreviation and never spells it out - no
  expansion is invented here. Home: ledger D95, row 13; HANDOFF;
  ROADMAP.
- **SCITT (RFC 9943)** — the IETF supply-chain transparency
  architecture; the project's receipt profile aims to be "a
  profile of an IETF Proposed Standard" (D87); transparency as a
  public log, a spec anyone implements. Home: D87; D120 §4; KUN
  §2.1.
- **CBOM** — the Cryptographic Bill of Materials; enters
  procurement requirements in the PQC transition. Home:
  pqc-market-2027 §3.
- **MLETR** — UNCITRAL's Model Law on Electronic Transferable
  Records; UK and Singapore statutes in force, BIS pilots under
  way. Home: supply-chain-2027 §3.
- **CBAM** — the EU's Carbon Border Adjustment Mechanism;
  definitive phase since 2026; the corpus's export-protection
  frame for Pakistani textiles, surgical and IT exports. Home:
  supply-chain-2027 §4; deck slide 5.

## 3 · Proof systems

- **ZKML** — zero-knowledge machine learning; in the corpus's
  usage: the model is the eigenproblem, "inference" is finding
  (psi, rho, Omega) for a public E_res, and the proof is a
  proof-of-inference revealing neither psi nor rho. Home: KUN
  App B §11.
- **halo2** — the v1 proof system (halo2_proofs over the Pasta
  base field) with KZG commitments; v1 is quarantined-class - no
  receipt validity depends on it - and it goes on trial rather
  than being grandfathered. Home: KUN App B; D92 §8; D120 §5.
- **KZG** — the v1 polynomial commitment: pairing-based over
  BN254, trusted setup (16.7 MB SRS), classical; falls to Shor -
  which is why v2 replaces it. Home: KUN §3.1.
- **FRI** — Fast Reed-Solomon Interactive Oracle Proofs:
  hash-Merkle commitments, transparent, no trusted setup; with
  Fiat-Shamir (the BCS transform), unconditionally secure in the
  quantum random oracle model (ePrint 2023/1071). The price:
  ~150 KB proofs at 2^128 without grinding (99-149 KB at 2^112
  with). Home: KUN §3.1-§3.3.
- **STARK** — the transparent proof family built on FRI; the
  corpus's warning: most deployed STARKs hash at 256 bits = only
  2^85.3 PQ collision - moving to STARKs without widening the
  digest moves the problem (D85 §5). StarkWare's circle STARKs
  are the named deployed line. Home: D85 §5; zkml-landscape-2027
  §3.

## 4 · The tradition's instruments (Class B - structural, never consumed)

- **isnad** — the chain rule: no claim without a machine-readable
  chain to a root; artifacts without companion chain files fail
  the build. The two-level chain; E13's two independent
  implementations are its verification form. Home: D93 M1;
  ledger line 829.
- **barzakh** — domain separation (D54): the partition between
  what a receipt attests and what it never touches. Home: ledger
  lines 826-830; D54.
- **jarh wa tadil** — the criticism record: every artifact
  carries accepted_at, criticised_at, status, reason, evidence;
  only keys have it today - extending it discharges T28, SRS
  provenance and F2's residue in one structure. Home: D93 M2.
- **muhkam / mutashabih** — the claim registry: a rendered
  surface declares which of its claims are settled (muhkam) and
  which remain open (mutashabih); the ledger names it "the
  status vocabulary" in the Class B list. Home: D93 M3.
- **tawatur** — the independence threshold (D93 M4): k >
  log(V/C)/log(1/p); V, C, p are founder slots (unset); today
  k=2 is unstated and means nothing. Home: PARAMETERS §5.
- **ijma** — the acceptance gate: two independent implementations
  agree byte for byte (E13, C13); KUN-PQ's final pipeline stage
  carries the name. Home: KUN §3.4; E13.
- **ihsa al-asma** — the counting of the Names (E14): each of the
  99 computed under both circulating conventions (differing by
  exactly 31 per article-bearing name), tested honestly against
  intervals whose endpoints come only from bounds or attacks.
  Status: NOT RUN; landings are coincidence, never relied upon.
  Home: E14; scientific-canon-2027 §2.
- **wakala** — the agency/escrow instrument of Islamic commerce.
  Home: islamic-commerce-2027 §1.
- **tahkim** — the arbitration instrument. Home:
  islamic-commerce-2027 §2.
- **riba** — the boundaries constraint class the corpus records
  as named, never ruled upon: no fiqh ruling from this system.
  Home: islamic-commerce-2027 §3.

## 5 · System vocabulary

- **The status vocabulary** — ASK's verdict system: five
  independently committed signals - S1 corroboration, S2
  grounding, S3 contradiction, S4 calibration, S5 refusal -
  mapped to four verdicts: USE (S1 >= 0.75 with >= 2 lineages),
  CHECK, DO NOT USE, UNKNOWN (S5 refusal is a verdict, not a
  failure). The word "accurate" may not appear on any ASK surface
  (C11, D98 §2); Jabir's balance - qualities on a numerical
  scale in stated ratios - is its method ancestor (D92 §6).
  Home: ASK_CONTRACT §5 and §11-§16; PARAMETERS §4 (ask-v1).
- **The PQ-100 ladder** — seven rungs, one passing test per rung:
  R1 ML-DSA-87 receipts (CURRENT) · R2 SLH-DSA root second
  family (decided D83, wheel pending) · R3 SHA-384 checkpoint
  root (decided D85, unbuilt) [SUPERSEDED by D140/D162: SHA-512] · R4 hash-only permanence
  (CURRENT) · R5 ML-KEM transport (wheel present, wiring
  pending) · R6 HS256-or-better session tokens (unprobed) · R7
  KUN-PQ (FRI-class, this project's own). Measured against
  comparators on the same ladder (Zcash, Certificate
  Transparency, Sigstore/Rekor, Cosmos/IBC, DCS R-Series); the
  7/7 claim is permitted only naming its measure, comparator
  and date (C19, D120). Home: D120 §2-§4; kun-equation-2027
  §11.

## 6 · What this dossier does not say

- No second definition for any term; where home documents
  disagree, the homes win (the ten-vs-twelve test count and the
  D96-vs-PARAMETERS §7 slack stand as recorded in
  kun-equation-2027).
- No expansion of an abbreviation the corpus itself never spells
  out (MMR).
- No name value consumed (C20); no founder slot filled
  (PARAMETERS §11).

## 7 · Refresh contract

- Re-dates when any home document changes; the monthly feed pass
  checks (live-feed-sources.md, 2.14).
- Tier: glossary. Retrieval class: glossary questions ride the
  BM25 side of the hybrid (order 2.1.2).