# HARMOS.AI — PITCH DECK (v2, Dec 4 2026)

---

## SLIDE 1 — COVER

HARMOS.AI
Post-Quantum Trust Infrastructure for Autonomous Agents & Global Trade

A Court · A Notary · An Escrow · A Receipt

DON'T TRUST US — VERIFY US LIVE.

USPTO Provisional #63/915,788 · HARMOS INC. · ANCHOR LEDGER · DAILY ROOT · BITCOIN ANCHORED

[Design Note: Preserve the Anchor Ledger cover and glass HARMOS mark. One provisional patent only.]

---

## SLIDE 2 — THE PROBLEM: AGENTS CAN ACT. AUTHORITY STILL LEAKS.

A payment can be authorized while the mandate, cargo, or recipient is wrong.

Autonomous commerce is scaling faster than the infrastructure required to prove why value moved.

* AI AGENTS & AUTONOMOUS COMMERCE
  Gartner projects $14.2T in B2B and $2.1T in B2C purchases influenced by AI agents by 2028. Mastercard (Agent Pay) and Visa have executed live agent transactions—but open models and payment rails do not independently prove which mandate governed an action.

* GLOBAL TRADE & PHYSICAL ASSETS
  The DCSA targets 100% electronic bills of lading (eBL) by 2030 (49.2% adoption in ICC DSI's 2025 survey). eBL platforms digitize documents, but they cannot cryptographically prove that this agent, this cargo, and this payment belonged to the same authorized transaction.

* QUANTUM & SETTLEMENT RISK
  NIST finalized FIPS 203, 204, and 205 in Aug 2024; NSA CNSA 2.0 mandates ML-DSA-only signatures by 2035. Long-lived trade records are vulnerable to harvest-now, decrypt-later attacks today. Bitcoin, OpenTimestamps, Ethereum, and XRP Ledger commitments can anchor evidence, but they do not replace post-quantum signatures or prove an agent obeyed its mandate.

THE CONSEQUENCE
Before value moves, systems must cryptographically seal six moments:
Mandate → Policy → Payment → Cargo → Settlement → Dispute

HARMOS seals the transaction across all six.

Footer: External market data: Gartner (Oct 2025), Mastercard (Nov 2025), Visa (2025–26), DCSA, ICC DSI (2025), NIST (Aug 2024), NSA CNSA 2.0. Not HARMOS adoption claims.

---

## SLIDE 3 — THE GAP: FOUR INFRASTRUCTURE SHIFTS. ONE MISSING PROOF LAYER.

Production systems validate each silo. None connect the transaction.

01. POST-QUANTUM CRYPTOGRAPHY
* Market Validation: PQShield (quantum-secure IP licensing); Algorand (FALCON mainnet transaction).
* Unresolved Gap: A post-quantum key does not prove an agent had authority to buy, move, settle, or dispute.

02. VERIFIABLE COMPUTATION
* Market Validation: Starknet (STARK proving at network scale); RISC Zero (production-oriented zkVM).
* Unresolved Gap: A proof of computation does not prove a mandate, cargo condition, or escrow release.

03. AGENT AUTHORITY & PAYMENTS
* Market Validation: Mastercard Agent Pay, Skyfire, Kite (mainnet & Agent Passport, 2026), Outerlimit, Natural, Runlayer, Geordie.
* Unresolved Gap: Payment authority remains disconnected from policy, trade documents, delivery, and dispute evidence.

04. DIGITAL TRADE & CARGO EVIDENCE
* Market Validation: WaveBL, TradeTrust, DCSA carriers.
* Unresolved Gap: An electronic bill of lading is not a post-quantum proof of the complete agent transaction.

HARMOS = THE TRANSACTION PROOF LAYER
Authority + PQ Proof + Governance + Escrow + Cargo + Settlement + Dispute

Footer: Based on publicly reviewed vendor and ecosystem scopes through Dec 4, 2026.

---

## SLIDE 4 — THE PROOF ENGINE: KUN-PQ, NOT ANOTHER SIGNING API

Proprietary post-quantum proof architecture built to bind identity, authority, computation, and evidence.

01. KUN-PQ PROOF CONSTRUCTION
* Architecture: Founder-invented 9-term KUN operator compiled via 6-section R1CS into algebraic constraints.
* Transparent & Zero-Knowledge: FRI commitments (transparent setup, no SRS), SOS certificate proving a verified finite trajectory; the convergence theorem (contraction + encoding) is stated separately, and zero-knowledge blinding for confidential values.
* Performance & Soundness: honest end-to-end soundness is the MINIMUM of the terms, not a single headline — FRI proximity 2^-132 (33 queries, blowup 16, conjectured), folding challenge ~2^124 (F_{p^4} extension of KoalaBear, deployed 2026-12-20), Merkle binding ~2^256 — giving ~124 bits end-to-end for the batched pipeline; the FRI layer alone reaches 131 bits (33 queries + 24-bit grinding). Full derivation: docs/DECISIONS/KUN-SOUNDNESS-LEDGER.md. 7.74x measured recursive proof compression, verified across three independent implementations (Python + Rust + Go). Roadmap to 300 bits: F_{p^10}+ challenge fields and hundreds of FRI queries.
* Deterministic Dual-Core: Executable end-to-end (operator assembly → descent → convergence certificate → circuit verification) across Python + Rust, verified byte-identical by automated differential testing on every commit.

02. CRYPTOGRAPHIC DIVERSITY & HARDENED CORE
* NIST PQ Standards: ML-DSA-87 (FIPS 204), SLH-DSA-SHAKE-256s (FIPS 205), ML-KEM (FIPS 203), SHA-512 (FIPS 180-4), SHAKE256 (FIPS 202).
* Validated: Tested against 1,737 NIST ACVP test vectors (ML-DSA-87, SLH-DSA).
* Zero Key Exposure: Signing isolated in a dedicated hardened Rust microservice; the application layer never holds signing keys in-process.
* Portable & Enforced: Byte-identical sealed evidence across SQLite and PostgreSQL; 50 sealed entity classes across 8 operational planes enforced by a CI registry ratchet.

03. THE STRONGEST PARAMETER SET DEPLOYED — CATEGORY 5 OF 5
* The ML-DSA ladder: ML-DSA-44 (Category 2, ~2^1^ classical) → ML-DSA-65 (Category 3, ~2^128 classical) → ML-DSA-87 (Category 5, ~2^192 classical).
* Where the industry stands: Apple iMessage PQ3, Cloudflare, and Signal deploy ML-DSA-65 — Category 3, the strongest mainstream deployment.
* Where HARMOS stands: ML-DSA-87 — Category 5, the maximum standardized set. An attacker needs ~2^192 classical / ~2^2^ quantum operations against HARMOS versus ~2^128 classical / ~2^96 quantum against Category 3 deployments.
* The price, paid: 40% larger signatures (4,627 vs 3,309 bytes) and 33% larger public keys (2,592 vs 1,952 bytes) — on every sealed event, because the margin is the product.
* Beneath it: SLH-DSA (FIPS 205) — a hash-based second signature family that survives even if the lattice mathematics behind ML-DSA is ever broken. Two independent families, the strongest parameter set of each, on every sealed state transition.

04. OFFLINE, PUBLIC-FIELD VERIFICATION (LIVE TODAY)
Anyone can verify today without server access or secrets: transaction signatures against registered public keys, receipts against Merkle inclusion proofs, and publicly queryable key revocation status + expiry horizons. Daily commitments are timestamped via Bitcoin/OpenTimestamps and additional chains (existence evidence, not proof of creation time).

Footer: Engineering status is founder-reported. ACVP vector testing is not NIST certification; third-party cryptanalysis and external audit are funded milestones of this round — a full audit of a novel FRI variant is a 6-12 week engagement, not a 15-day sprint. Parameter-set comparisons are against publicly documented deployments (Apple, Cloudflare, Signal) as of Dec 2026. Soundness comparisons are against Jolt (~128 bits) and Binius (~128 bits) — neither publishes a derivation. Field lineage: Stone = StarkWare's 252-bit Stark prime; Stwo = M31; HARMOS uses KoalaBear (Plonky3/SP1 lineage, p = 2^31 - 2^24 + 1) with an F_{p^4} challenge extension.

---

## SLIDE 5 — GOVERNANCE: THE SYSTEM STAYS ADVERSARIAL AFTER APPROVAL

HARMOS treats authorization as a continuous, revocable constitutional process—not a one-time API check.

THREE-COUNCIL GOVERNANCE
1. The Adversarial Council (The Challenge): Local inference with local weights (zero external inference APIs required). Actively challenges the mandate, policy, evidence, and proposed action.
2. HARMOS (The Synthesis): Resolves the transaction decision and constructs the cryptographic proof package.
3. The Constitutional Veto: Any invariant violation triggers an unconditional veto, overriding a 2-of-3 quorum.

ONE SEALED TRANSACTION LOOP
Mandate (limits & expiry) → Policy & Simulation (pre-execution check) → Escrow & Evidence (bound to cargo/title) → Settlement & Dispute (release, hold, or reverse on the same proof chain) → Receipt & Revocation (verifiable receipt; signed revocation remains enforceable through the loop with publicly queryable expiry horizons).

AUTONOMOUS, ISOLATED, PRODUCTION-READY ARCHITECTURE
* Cryptographic Multi-Tenancy: Isolated realms per marketplace (separate signers, fees, rules, branding). Cross-tenant isolation is cryptographically proven: a signature valid under Realm A verifies under A's key and is rejected under B's.
* Zero-TOFU Deployment: Fresh enclaves boot sealed—no manual seeding, no trust-on-first-use (TOFU) window. One-call marketplace onboarding where tenant private keys never leave the tenant.
* Built-In Resilience: Autonomous scheduled evidence ingestion, per-tenant rate limiting, HMAC-signed webhooks with dead-letter retry, and automated daily revocation rotation.

Footer: Core engineering complete (founder-reported); commercial launch target: Jan 1, 2027. Roadmap includes formal specification and recursive verifier folding.

---

## SLIDE 6 — USE CASES: HIGH-CONSEQUENCE AUTONOMOUS COMMERCE

Built for transactions where a wrong agent action moves money, title, or physical goods.

01. B2B — SEMICONDUCTOR PROCUREMENT
Flow: Mandate limits → approved supplier → escrow → eBL → cargo inspection → settlement.
Monetization: Enterprise subscription + per-act fee + escrow fee + Digital Product Passport (DPP) fee.

02. B2C — CROSS-BORDER AI DEVICE COMMERCE
Flow: Spending limit → merchant verification → payment hold → delivery proof → receipt or dispute.
Monetization: Wallet/OEM licensing + per-act fee + dispute-evidence fee.

03. C2C — USED-EV TITLE TRANSFER
Flow: Identity → battery report → title & lien check → escrow → inspection → handover → settlement.
Monetization: Marketplace fee + per-act fee + escrow fee + partner data fee.

04. REGULATED & SOVEREIGN ENCLAVES
Flow: Local sovereign inference (local weights) → sovereign policy → offline verification → jurisdiction-controlled evidence retention.
Monetization: Sovereign Enclave subscription ($1M/yr) + OEM license + infrastructure integration.

05. MACHINE-SCALE MICRO-COMMERCE
Flow: Thousands of delegated agents procuring APIs, data, and compute: mandate → metering → usage proof → micropayment → receipt → revocation.
Monetization: Per-act network fee (70% modeled retained share).

Footer: Illustrative target deployments and monetization architecture; pre-revenue.

---

## SLIDE 7 — MARKET VALIDATION: $1.01B+ FUNDED THE SILOS. HARMOS CONNECTS THEM.

$1.01B+ in disclosed private financing across 21 peers validates the layers. HARMOS owns the continuity of proof.

* POST-QUANTUM SECURITY (6 peers · $192.0M)
  PQShield ($65.1M), QNu Labs (~$39.4M), QuSecure ($33M), Project Eleven ($26M · $120M post-money, Jan 2026), QIZ Security ($17M), Q.security ($11.5M).

* VERIFIABLE COMPUTATION (2 peers · $315.0M)
  StarkWare ($261M · $8B Series D, May 2022), RISC Zero ($54M).

* AGENT AUTHORITY & PAYMENTS (12 peers · $452.0M+)
  Ora ($75M · $435M post-money, Dec 2026), Sapiom ($50M), Basis Theory (~$50M), Catena Labs ($48M), Runlayer ($42M), Natural ($40M+), Keycard ($38M), Geordie AI ($36.5M), Kite ($35M), Outerlimit ($16M), Skyfire Systems ($14.5M), Nevermined (~$7M).

* DIGITAL TRADE (1 peer · $52.0M)
  WaveBL ($52M equity & venture debt).

THE SEED ENTRY POINT
While single-layer peers command $120M–$435M+ valuations, HARMOS is raising $5M–$7.5M at a $15M–$20.75M pre-money to bring an already-built, integrated proof core through independent audit and commercial launch.

Footer: Research cut-off Dec 4, 2026. Excludes public companies, Stripe, SandboxAQ, token sales/caps, and government grants. Financing is not valuation.

---

## SLIDE 8 — FINANCIAL MODEL: $296M YEAR-5 EXPANDED MANAGEMENT CASE

High-leverage infrastructure economics: one transaction generates subscription, per-act, escrow, and licensing revenue without owning the payment rail.

1. SUBSCRIPTION INFRASTRUCTURE — $140.4M ARR
   1,200 Team ($18K) · 500 Business ($60K) · 240 Enterprise ($120K) · 60 Sovereign Enclaves ($1M) = 2,000 deployments.

2. PER-ACT NETWORK FEES — $95.8M NET
   1.5M acts/day x 365 x $0.25 gross ($136.9M gross · 70% modeled retained share).

3. OEM & WALLET LICENSING — $30.0M
   120 licenses x $250K.

4. ESCROW FEES — $19.6M NET
   $8.0B volume x 0.35% modeled rate ($28.0M gross · 70% retained share; above current 0.25% production platform fee).

5. DPP, DISPUTE & RISK DATA — $10.2M NET
   50M DPPs ($5.0M) + $400M disputes at 1.5% ($4.2M net at 70% share) + $2.0B covered risk data at 0.05% ($1.0M).

TOTAL YEAR-5 EXPANDED CASE: $296.0M
(vs. Base Management Case: $132.7M · Conservative Baseline: $68.0M)

Footer: Management projections only—not contracted backlog or current revenue. 70% retained share is a modeling assumption subject to partner contracts and accounting review.

---

## SLIDE 9 — THE TEAM & THE SEED ASK

Raising $5M–$7.5M Seed at $15M–$20.75M Pre-Money
Implied Post-Money: $20M–$28.25M · 24-Month Runway · Commercial Launch Target: Jan 1, 2027

FOUNDERS
* Wali Ahmad — Co-Founder & CEO
  Inventor of KUN-PQ and architect of HARMOS's sovereign AI & PQ infrastructure. Postgraduate AI/ML, UT Austin McCombs (4.33 GPA, current); incoming Harvard University Master's in Cyber Security & Ethical Hacking (begins Feb 2027). 26+ A-band credentials across AI, quantum mechanics, cybersecurity, and PQC.

* Noorish Sabah — Co-Founder & President
  14-year public-sector executive (Pakistan Administrative Service) leading land-registry recovery, biometric payroll audits, development portfolios, and multilateral governance frameworks. MIT DEDP Advanced Policy Fellow (2026+); credentials from MIT, Oxford, Harvard, and ADB.

USE OF FUNDS (24-MONTH MILESTONES)
* 50% — Core Engineering & Assurance: Hire 4 planned senior engineers (Cryptography, Security, Protocol, Infrastructure) and complete formal specs.
* 15% — Custody & Go-To-Market: Convert enterprise & sovereign design partners into verifiable pilot deployments.
* 15% — Operating Buffer: Runway protection through Series A readiness.
* 10% — External Audit & IP: Third-party cryptographic & security audit/cryptanalysis + patent prosecution from USPTO #63/915,788.
* 10% — Sovereign Infrastructure: Hardened enclave deployment economics (supplemented by cloud credits).

Footer: Proposed terms and management plan. Engineering status is founder-reported; hires are planned post-seed.

---

## SLIDE 10 — CLOSING: DON'T TRUST US. VERIFY US LIVE.

The core is built. The seed funds independent proof and commercial scale.

* BUILT TODAY
  1 provisional patent · 2 packaged SDKs · Triple-implementation KUN-PQ core (Python + Rust + Go) under CI · 1,737 NIST ACVP vectors validated · Live public verification endpoints · ML-DSA-87 (Category 5) with SLH-DSA second family (F4 signed 2026-12-05).

* NEXT 24 MONTHS
  External cryptographic & security audit · Sovereign & enterprise design partners · Live production transaction volume · Commercial launch Jan 1, 2027.

HARMOS.AI
A Court · A Notary · An Escrow · A Receipt

Live verification: /v1/trees · /v1/verify/revocation-status · /v1/proof/summary (public hostname provisioning in progress) · wali.ahmad@harmos.ai

---

## APPENDIX A — FUTURE ECOSYSTEM APPLICATIONS (POWERED BY HARMOS)

Once HARMOS establishes the trust layer for the machine economy, the same zero-trust, user-owned cryptographic vault unlocks high-trust consumer verticals:

1. Nooriva.ai — Sovereign Bio-Twin ($1.3T Economy)
   Zero-trust biological twin where users hold the cryptographic keys and Nooriva provides local-grade inference. Acts with you, never on you.
   KEYS → VAULT → INFERENCE → BIO-TWIN

2. OurChemistry.ai — Sovereign Compatibility ($19B Market)
   High-barrier compatibility club onboarded via Astrea (sovereign AI) using cryptographically secured voice, gesture, and simulation matching—unreadable even to the platform.
   ASTREA → VOICE + GESTURE → SIMULATIONS → MATCHING
