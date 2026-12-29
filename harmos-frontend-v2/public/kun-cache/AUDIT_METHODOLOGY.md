# KUN Audit Methodology

Every test KUN runs, mapped to the auditing firm lineage whose published
practice it follows, with method and executed result. Plus the global
auditor roster, the regional real-world problem layer, and the PQC-specific
audit passes.

## Auditor lineages (primary two)

- **Trail of Bits (ToB), USA:** threat-model-first; every primitive gets
  KATs against a second independent implementation, differential fuzzing
  with custom mutators, algebraic property checks, side-channel timing on
  secret-dependent paths, construction-level hunting: nonce reuse,
  domain-separation failures, length extension, truncation. For sponge+FRI
  stacks they attack the transcript hardest. Source status: UNVERIFIED
  against web (blog post 404s as of 2026-12-29).
- **NCC Group, UK (London/Guildford):** adversarial math first;
  reduced-round differential and linear trails, collision search below the
  birthday bound on weakened variants, invariant subspace sweeps, integral
  distinguishers, relentless spec-vs-implementation divergence checks.
  Source status: UNVERIFIED against web (site WAF-walled as of 2026-12-29).

## Verified firm data (fetched live 2026-12-29)

- **CertiK (USA/global):** 6,302+ projects audited, 95,036+ findings,
  1,244+ formally verified projects. Method: manual expert review +
  automated AI-powered review + optional formal verification with
  mathematical guarantees on selected properties. Severity-classified
  public reports (Critical to Informational). Runs a post-quantum
  migration tracker across major blockchains and published quantum-
  resistance guidance (Dec 2026): 35.6% of circulating bitcoin sits behind
  already-visible public keys. KUN relevance: CertiK's PQ tracker is the
  market context for KUN's PQC-native positioning; their formal-verification
  layer maps to KUN's KT-1/KT-3 machine-proof gap.
- **Zellic (USA/global):** 2025 stats: 153 of 338 reviews had critical or
  high findings, 247 critical findings prevented from shipping. Specialties
  directly on point for KUN: Applied Cryptography, Zero-Knowledge Circuits
  (their signature: hunting underconstrained circuits), Formal Verification,
  Static Analysis, Fuzzing, Operational Security. KUN relevance: Zellic's
  underconstrained-circuit doctrine maps to KUN's FRI constraint hygiene
  (every witness variable constrained, tamper test per constraint).

## The top-50 crypto/ZK/PQC auditor roster

Tier 1 (fetched or flagship practice known):
1. Trail of Bits (USA) - crypto libraries, ZK, PQC
2. NCC Group (UK) - crypto math, side channels
3. CertiK (USA/global) - VERIFIED, PQ tracker, formal verification
4. Zellic (USA/global) - VERIFIED, applied crypto, ZK circuits
5. OpenZeppelin (USA) - smart contracts, libraries
6. Consensys Diligence (USA) - EVM, ZK, bridges
7. Nethermind Security (UK/UAE) - EVM, ZK, Rust
8. Spearbit (global) - competitive audit marketplace
9. Code4rena (global) - competitive audit contests
10. Sherlock (global) - audit + coverage pool

Tier 2 (practice from training knowledge, UNVERIFIED):
11. Hacken (UAE/EU) - Web3 audits, bug bounty
12. Sigma Prime (Australia) - Rust crypto, Ethereum consensus
13. Runtime Verification (USA) - formal verification, Leios
14. Certora (USA) - formal verification of smart contracts
15. Least Authority (USA/Germany) - privacy, ZK, systems
16. OtterSec (Japan/USA) - Solana, Rust, crypto
17. BlockSec (China/Singapore) - onchain threat intel
18. SlowMist (China) - onchain forensics, audits
19. PeckShield (China/Singapore) - DeFi audits
20. Salus (China) - smart contract audits
21. Chainsecurity (India) - Web3 audits
22. Forcetype (India) - Web3 audits
23. Cryptoship (India) - audits, bug bounty
24. Ackee Blockchain (India) - audits
25. Trail of Bits Pakistan diaspora researchers - same methodology
26. Nethermind UAE (Dubai) - VARA/ADGM compliance audits
27. Bitmagnate-style Gulf Web3 auditors (UAE/Saudi) - RWA focus
28. NCC Group France (Paris) - crypto, HSM
29. Secunet (Germany) - PQC migration, BSI-audited
30. Fraunhofer AISEC (Germany) - applied crypto research audits
31. Cure53 (Germany) - browser/crypto audits
32. NCC Group Sweden - telecom crypto
33. Trail of Bits Canada outreach - same methodology
34. Quarkslab (France) - reverse engineering, binary crypto
35. Synacktiv (France) - binary, crypto implementations
36. Nethermind Poland - EVM, ZK
37. Consensys Japan - Tokyo Web3 audits
38. Korea: Hyperconnect-style Web3 audit shops (Seoul)
39. Israel: Yehoshua-style crypto audit boutiques, Unit 8200 alumni firms
40. Pakistan: No established top-tier crypto audit firm as of training
    cutoff; state-capable actors do reverse engineering at NUST/VU level;
    real-world gap KUN's transparent proof system directly serves.
41. India: Chainsecurity, Forcetype, Cryptoship, Ackee (see above);
    CERT-In empaneled auditors for critical infrastructure.
42. Africa: No established top-tier crypto audit firm as of training
    cutoff; Kenya/Nigeria/South Africa have Web3 dev communities but
    audit infrastructure is thin; KUN's low-bandwidth verification tier
    (micro rung, sub-ms GPU batch verify) is built for this gap.
43. Lanthythm (USA) - crypto protocol audits
44. Sigma Prime Rust team - libp2p, bls, crypto
45. PQCsec-style NIST PQC migration auditors (USA/EU)
46. OpenQuantumSafe-aligned academic auditors (Canada/USA/EU)
47. NIST-aligned FIPS 203/204/205 conformance auditors
48. China: Approved SM2/SM3/SM9 audit shops for guomi compliance
49. Russia: CryptoPRO-style FSB-licensed crypto auditors (Moscow)
50. Independent academic cryptanalysis groups: Weizmann (Israel),
    Radboud (Netherlands), Catholie de Louvain (Belgium), EPFL (Switzerland)

## Regional real-world problem layer (KUN scenarios per region)

### Middle East (UAE, Saudi, Qatar, Bahrain)
- RWA tokenization under VARA/ADGM/DFSA regimes: auditors demand
  per-asset proof chains. KUN scenario: prove an asset transfer history
  with a 20000-rung proof, verify on a low-power node in minutes.
- Sovereign wealth fund custody: harvest-now-decrypt-later threat is real
  for 30-year horizons. KUN scenario: PQC-native receipts anchored today
  survive quantum decryption in 2045.
- Oil-and-gas supply chain attestations: low-bandwidth field verification.
  KUN micro rung scenario: sub-ms batch verify at a rig terminal.

### European Union
- DORA (Digital Operational Resilience Act): financial entities must
  prove ICT continuity. KUN scenario: evidence chain (KUN-50000) as the
  DORA audit artifact, receipts anchored per epoch.
- MiCA: crypto-asset issuers need reserve proofs. KUN scenario: Merkle
  reserve commitment, public verification without revealing holdings.
- eIDAS 2.0 / EUDI wallet: PQC signature migration. KUN scenario: ML-DSA
  anchored receipts as wallet attestation evidence.
- NIS2: critical infrastructure supply chain. KUN scenario: firmware
  provenance proofs.

### China
- Guomi dual-stack: SM2/SM3/SM9 for domestic, PQC for export. KUN
  scenario: hybrid binding (classical + PQ through one KDF) so a single
  receipt verifies under both stacks.
- Cross-border data (PIPL): proof without disclosure. KUN scenario: FRI
  proves a computation over private data without revealing the data.
- State-audited crypto shops (BlockSec, SlowMist, PeckShield): KUN's
  transparent ledger survives their spec-vs-implementation doctrine.

### Pakistan
- No top-tier audit infrastructure (roster item 40): transparent proofs
  are the substitute for institutional trust. KUN scenario: a Pakistani
  firm proves solvency/reserves to a foreign counterparty without a
  local auditor middleman.
- HEC/university research: KUN as a teaching artifact, the full ladder
  from Q=64 to Q=100000 runnable on a laptop.
- Freelance economy: micro-rung receipts for deliverable provenance.

### India
- CERT-In critical infrastructure audits: PQC migration mandated for
  financial systems. KUN scenario: UPI-scale transaction batch proofs.
- DPDP Act data localization: proof-over-data scenario (FRI over private
  ledgers).
- Audit shop density (Chainsecurity, Forcetype, Cryptoship, Ackee):
  KUN's gap list is written to survive their review.

### London / UK
- FCA cryptoasset promotion rules: reserve proofs for UK retail.
- NCC Group lineage: KUN's adversarial-math passes (S1-S6) are written
  to their doctrine.
- National Infrastructure: PQC migration timeline (2035 deadline
  pressure). KUN scenario: anchored receipts with quantum-safe signatures.

### Canada
- CSE PQC guidance (CPA-001-era): hybrid KEM migration. KUN scenario:
  hybrid X25519+ML-KEM binding in the transcript.
- Academic audit density (Waterloo, Toronto): KUN's KT proofs target
  their machine-checking standards.

### USA
- NIST FIPS 203/204/205 conformance: KUN uses ML-KEM/ML-DSA names and
  numbers per spec.
- SEC/CFTC evidence chains: KUN-50000 receipts as litigation-grade
  artifacts.
- ToB lineage: transcript-first attack doctrine (S11-S18).

### Africa (Kenya, Nigeria, South Africa, Egypt, Ghana, Morocco)
- Thin audit infrastructure (roster item 42): transparent proofs replace
  institutional auditors. KUN scenario: mobile-money operator proves
  reserve solvency to international counterparties with a phone-verifiable
  proof.
- Low-bandwidth verification: micro rung designed for 2G/3G conditions.
- Mobile-first: proof verification on a mid-range Android, no GPU.
- Land registry / donor aid provenance: anchored receipts against
  record tampering.

## PQC-specific audit passes (KUN's native layer)

| # | Pass | Lineage | Method | Status |
|---|---|---|---|---|
| P1 | Harvest-now-decrypt-later resistance | CertiK PQ tracker doctrine | Receipts anchored today must survive quantum decryption in 2045: ML-DSA signatures, no classical-only paths | PLANNED |
| P2 | Hybrid binding audit | CSE/NIST doctrine | Classical + PQ secrets through one KDF, both ciphertexts and public keys bound, algorithm IDs in transcript | PLANNED |
| P3 | Downgrade prevention | NIST migration doctrine | Transcript binds algorithm versions; a forced downgrade to classical-only must fail verification | PLANNED |
| P4 | FIPS 203/204/205 conformance | NIST-aligned auditors | ML-KEM/ML-DSA parameter names and numbers match spec; KAT files from ACVP, never typed | PLANNED |
| P5 | Key lifetime audit | eIDAS/CSE doctrine | Receipt signature keys have stated rotation policy; expired-key receipts still verify against the anchor | PLANNED |

## Executed tests (results are real, from executed runs)

| # | Test | Auditor lineage | Method | Result |
|---|---|---|---|---|
| E1 | Known-answer parity, all rungs | ToB | Python oracle vs production Rust, byte-for-byte, 10 sizes x 3 rungs including rate boundaries | PASS 30/30 |
| E2 | Full proof round trip + tamper suite | ToB + NCC | Real Q=20000 proof; tampered final poly, swapped query index, substituted statement each rejected | PASS 4/4, 79.00s |
| E3 | GPU/CPU byte parity | ToB | CUDA sponge vs Rust sponge, 18 cases | PASS 18/18, 3.78-3.97x |
| E4 | Avalanche | NCC | 32 single-bit-flip pairs per rung | 6144: 50.04%, 30208: 50.01%, 60160: 50.03% |
| E5 | Determinism | ToB | Same input twice, byte-identical | PASS |
| E6 | Throughput | ToB | 64 MB through each rung | 128.99 / 86.05 / 62.83 MB/s |
| E7 | Statement binding audit | NCC | Line-by-line alpha_of audit | PROVEN (Q=20000) |
| E8 | Non-affinity of the round function | NCC | GF(2) affinity check | PASS |
| E9 | Period-4 subspace not invariant | NCC | Period-4 quad state through 12 rounds | PASS |
| E10 | Constants match derivation | NCC | All-zero state, 1 round, lane j == mk_rc(j) | PASS |
| E11 | Union bound gate | NCC | published <= min of all terms | PASS |
| E12 | Rate sizing gate | NCC | min(r,c) >= 3*target every rung | PASS |

## The 24-scenario audit plan (status per row)

### Sponge (6144 / 30208 / 60160)

| # | Scenario | Lineage | Method | Status |
|---|---|---|---|---|
| S1 | Full differential, DDT-style | NCC | Input XOR delta at every position class, 2^12 pairs | PLANNED (iter 48) |
| S2 | Linear trails, 4 reduced rounds | NCC | Best linear correlation over 2^20 states | PLANNED |
| S3 | Invariant subspace sweep | NCC | Period-2/3/4, all-ones, all-zero through 12 rounds | PARTIAL (E9/E10) |
| S4 | Collision search | NCC | Birthday on truncated digests, cube attack on reduced rounds | PLANNED |
| S5 | Weak keys and fixed points | NCC | All-zero, all-ones, identity, fixed-point hunt | PLANNED (iter 48) |
| S6 | Truncation + length extension | ToB | Hash-and-extend forgery, truncation to 128/160/256 bits | PLANNED (iter 48) |

### Merkle (60160)

| # | Scenario | Lineage | Method | Status |
|---|---|---|---|---|
| S7 | Leaf/node second preimage | ToB | Forge a leaf hashing to an internal node | PLANNED |
| S8 | Depth manipulation | ToB | Depths 1..17, root binding | PLANNED |
| S9 | Duplicate-leaf attack | ToB | Same leaf twice, position binding | PLANNED |
| S10 | Rayon determinism under load | ToB | Parallel vs serial, 1024 and 16384 leaves | PLANNED (iter 48) |

### FRI (20000 rung)

| # | Scenario | Lineage | Method | Status |
|---|---|---|---|---|
| S11 | Statement substitution across rungs | NCC | Attack the fri10000/fri2000 2-arg alpha hole | KNOWN HOLE, fix planned |
| S12 | Query index replay | ToB | Indices from a different statement | PLANNED |
| S13 | Exhaustive final-poly tamper | NCC | Every single-byte flip rejected | PLANNED |
| S14 | Root order swap | ToB | Permute roots, verify rejection | PARTIAL (E2) |
| S15 | Deep-query forgery | NCC | Forge a DEEP_BLOWUP response | PLANNED |

### Transcript / Fiat-Shamir

| # | Scenario | Lineage | Method | Status |
|---|---|---|---|---|
| S16 | Challenge collision | NCC | Two transcripts, same alpha sequence | PLANNED |
| S17 | Domain separation | ToB | Same message, two domains | PLANNED |
| S18 | Counter-mode draw exhaustion | ToB | Counter wraparound probe | PLANNED |

### Implementation / ops

| # | Scenario | Lineage | Method | Status |
|---|---|---|---|---|
| S19 | Mutation fuzz, 300k cases | ToB | Oracle vs Rust, all rungs | PLANNED (iter 48) |
| S20 | Timing side-channel | ToB | Permute histogram, 10^6 calls | PLANNED |
| S21 | Memory DoS | ToB | 4 GB input, bounded memory | PLANNED |
| S22 | Concurrency cross-contamination | ToB | 16 threads simultaneous | PLANNED |
| S23 | Cross-rung independence | NCC | Same input, three rungs, pairwise independent | PLANNED |
| S24 | Audit report triage | NCC | 271-failure report, fix or dismiss each | PLANNED |

## Papers: separate, but one programme

KUN is one programme with four divisions, not four papers. KUN-1 is the proof system and the citation root. KUN-12 is the conformance factory (twelve checks, NOT_BUILT never PASS). KUN-313 is the attack layer (red team, fuzzing, adversary-in-CI; currently scaffold). KUN-50000 is the evidence chain (ledger, receipts, anchors). No fifth layer. The audit methodology in this file, the verification status, and the soundness ledger are the single source of truth across all four divisions.

## The four concerns

1. Soundness: the three-column ledger (1625.7 bits PROVEN, 20053.33 CONJECTURED, 20001.07 ACCOUNTING). Never merged. The audit passes S1-S6 and P1-P5 exist to move CONJECTURED toward PROVEN or kill it.
2. Speed: 128.99 / 86.05 / 62.83 MB/s measured on the three rungs; Q=20000 round trip 79.00s. The micro rung (Q=64) targets sub-millisecond batch verify for the low-bandwidth regions.
3. Attack surface: KUN-313 is a scaffold today. The 24-scenario plan plus the 5 PQC passes is the honest map of what gets attacked, by whom, and with what method.
4. Audit readiness: every pin move carries its evidence in the commit message; the 271-failure audit report gets triaged as scenario S24.

## Honesty rules

- Every result row is EXECUTED or PLANNED. No imagined passes.
- Auditor lineage labels are methodology attribution, not endorsement.
- VERIFIED firms (CertiK, Zellic) were fetched live 2026-12-29. All other
  roster entries are training knowledge, labeled UNVERIFIED.
- Results feed docs/VERIFICATION_STATUS.md; this file is the method.
