# HARMOS — PQ STATUS & GAP AUDIT · 2026-11-18

Verified state: HEAD f2ac9e8 · 1919 tests passed, 1 skipped (Postgres-gated) ·
verify_all 8/8 exit 0 · ratchets green. Every claim below is labelled.
"Quantum-proof" is used precisely: an algorithm is quantum-RESISTANT at its
NIST category; a SYSTEM is only as PQ as its weakest claimed boundary.

---

## 1. STAGES — DONE vs LEFT

| Stage | Content | State |
|---|---|---|
| 1 | Baseline audit + ledger | DONE |
| 2 | Verify surface (router #22) | DONE (superseded by 5) |
| 3 | Anchoring | BUILT, NOT LIVE — anchored=false everywhere; 5 pre-flight conditions owed |
| 4 | crypto_core deletion | DONE — import gate 151 tests |
| 5 | D15 sub-PQ ZK deletion + signed recomputation | DONE (32e573b) |
| G3 | Revocation enforcement | DONE (eaaa0dd + 4a2a3ed) |
| 8 | DB widening (pulled forward, founder-approved) | DONE (f2ac9e8) — 54 columns, R2 boundary SHA-512, label truth |
| 6 | C3 handshake | NOT STARTED — recon done, advisor-checked blueprint ready, 5 decisions ruled |
| 7 | C4/C5 + closed-gate rebuilds (custodian ×2, conclave ×1) | NOT STARTED |
| 9 | C6 + SLH-DSA + dynamic proof suite + CI + G-fixes | NOT STARTED |
| 10 | Project-wide regen, frontend verifiers, SDKs, docs sync, 1Password, counsel | NOT STARTED |
| R7 | KUN-PQ implementation | spec parallel; implementation after 9 |

Done: 6 waves. Left: 4 stages + R7 + anchor activation.

---

## 2. WHAT IS TRULY QUANTUM-RESISTANT TODAY (implementation verified)

| Boundary | Primitive | Bound (classical / quantum) | Evidence |
|---|---|---|---|
| Receipt signatures | ML-DSA-87 (FIPS 204) | cat-5, ~2^256 / ~2^128 Grover-equiv | real signer, length checks, tamper tests, 31 KATs on conservation |
| Revocation lists | ML-DSA-87, distinct context | same | 22 self-tests + 23 PQ-grade proofs, fresh-process sovereignty |
| Conservation statements | ML-DSA-87 + SHA-512 Merkle + exact int64 | same | 6 gates, 31 known-answer self-tests |
| Validator chain (Genesis→Synod→validators) | ML-DSA-87 per-set contexts | same | chain tests incl. cross-context refusal |
| Internal digests/roots | SHA-512 | 2^256 collision / ~2^171 BHT (impractical memory) | ratchet-enforced |
| KEM engine (citadel) | ML-KEM-1024 (FIPS 203) | cat-5, ~2^256 / ~2^128 | engine real; NOT yet used in any live handshake |
| Password KDF | Argon2id (RFC 9106) | memory-hard; approved exception | in force |
| DB evidence columns | 128-hex SHA-512 fits Postgres | n/a | 64 metadata proofs + boundary controls |

HONEST LIMIT ON ALL OF THE ABOVE: round-trip and tamper tests prove our
implementation fails closed and agrees with itself. Only ACVP known-answer
tests prove it agrees with the NIST standard byte-for-byte. ACVP IS OWED
(stage 9 CI). Until then the claim is "PQ algorithms, fail-closed
implementation" — not "standard-conformance proven".

## 3. WHAT IS NOT QUANTUM-PROOF — AND THE FIX FOR EACH

### 3.1 Conduit session handshake — BROKEN, quarantined (worst item)
- Today: shared secret sent CLEARTEXT on the wire (conduit_service.py:728);
  "HKDF-like" SHA3-256 expansion; hand-rolled SHA3 keystream + HMAC-SHA256.
  Classical-only AND disclosed. Kill switch refuses it in PROD (23 tests).
- Fix (stage 6, blueprint advisor-approved): 3-flight C3 — ephemeral
  ML-KEM-1024, mutual ML-DSA-87 over chained SHA-512 transcripts with role
  labels, identities encrypted, two Finished MACs, HKDF-SHA512 two-stage
  schedule, AES-256-GCM per-direction counters with block-budget rekey
  (min(2^24 frames, 2^32 blocks, 24h)), signed rekey with fresh KEM,
  genesis-signed membership certs in a born-wide Postgres table, conduit-
  plane revocation bundle reusing G3 machinery. Flip gate: C3 proof suite +
  DB widening (done) + genesis PROD ceremony + ACVP KATs.
- Prior traffic: permanently disclosed; session receipts NONE; derived key
  IDs retired.

### 3.2 Checkpoint dual-sign — UNBUILDABLE today
- SLH-DSA-SHA2-256s (FIPS 205) provider absent. Checkpoints require
  ML-DSA-87 AND SLH-DSA under AND-policy, separate offline custody.
- Fix (stage 9): provider decision (founder), install, KATs, co-sign path.
  LAUNCH BLOCKER.

### 3.3 Genesis PROD key — DOES NOT EXIST
- Only a DEV key exists. Everything PROD-labelled refuses DEV roots
  (correct), so no PROD chain can load until the offline witnessed ceremony.
- Fix: ceremony (founder-scheduled), 1Password custody (G39). LAUNCH BLOCKER.

### 3.4 JWT session auth — HS256 shared-secret MAC
- Internal auth only, NEVER PQ-labelled (doctrine). Quantum forgery of
  HS256 needs Grover on the secret — mitigated by 256-bit secrets, but the
  real fix is proof-of-possession request signing: server stores only
  ML-DSA public keys, every request signed. B-wave target.

### 3.5 Edge TLS — classical certificates
- Client-to-API confidentiality is classical until RFC 10024 hybrid KEM
  termination into pure ML-KEM-1024 lands; certificates stay classical
  until PQ chains exist. The edge claim covers confidentiality, NOT
  authentication — stated, never overclaimed. If a CDN terminates TLS,
  client-to-API confidentiality is outside the PQ claim entirely.
- Note: C3's inner PQ tunnel means conduit node-to-node is PQ regardless
  of edge TLS once C3 lands.

### 3.6 External rails — SHA-256/SHA-1/ed25519 by protocol mandate
- Bitcoin double-SHA256/BIP-340, OTS, EVM keccak, Solana ed25519, Cosmos
  ICS-23, Stripe HMAC, SigV4, TOTP SHA-1, carrier webhooks.
- NOT convertible — converting breaks the protocols. Doctrine: labelled
  adapters (EXTERNAL_RECORDED / PROTOCOL_MANDATED), PQ claim rests on the
  ML-DSA-87 signature ABOVE the rail. Permanent, correct, ratchet-ledgered.

### 3.7 Anchoring — not live
- anchored=false, block_number=null, completeness_bound=false everywhere.
  Merkle inclusion proves membership, not omission-exclusion.
- Fix: 5 pre-flight conditions (residue closed; R1 KATs + 24 self-tests;
  E13 second verifier byte-for-byte; E6 clock skew; format frozen
  suite-agile with SLH-DSA co-sign), then the anchor writer + verification.

### 3.8 ZK — no claim exists (correct)
- EZKL/BN254 deleted. Conservation surface is signed recomputation,
  zero_knowledge=false stated. Future: KUN-PQ (FRI+Fiat-Shamir, SHA-512
  inner, exact arithmetic — Term 9 ~10^36× others makes floats fatal).
  Founder-owned; 12-test gate owed; "false until it succeeds".

### 3.9 Machina ed25519 — C5 debt
- One ledgered site; stage 7 conversion to ML-DSA-87.

## 4. PRODUCTION-GRADE GAPS FOUND IN THE DEEP AUDIT (in progress)

Ranked, with fix stage:
1. **Custodian floats in signed chain transcript** (lines 230/690/701:
   round(amount,6) inside the hash input). Exact-arithmetic violation;
   changing the formula breaks existing chains → stage 7 rebuild with
   versioned transcript + migration of chain verification. HIGH.
2. **10 swallow-sites** (except: pass/continue): conclave API ×5 (DB lookup
   fallbacks — G16 class if they mask persistence failure), conclave chunk
   decode, oracle injection-scan (a swallowed decode error weakens the
   security scan), ask, websocket. Each needs classification: cleanup-ok
   vs evidence-swallow. Stage 7/9. MEDIUM-HIGH.
3. **269 in-memory initializers in services** — audit must separate benign
   locals from cross-request state (D99/C12 horizontal-scalability
   violations: rate limiters, caches, registries that don't survive
   multi-worker). Sweep in progress. HIGH where confirmed.
4. **OWNER_PLACEHOLDER bootstrap** (bazar_auth): first-OTP-verify claims
   realm ownership. Must verify this is genesis-realm-only and cannot
   hijack a real realm in PROD. Under review. HIGH if exploitable.
5. **DevUploadSigner** — labelled dev stub; line 500 says it refuses
   outside ENV=development; the refusal path needs a negative-control
   test (G14 class). MEDIUM.
6. **zkml_status="API_PLACEHOLDER"** — honest label, but the column and
   its writes should drop in a labelled migration (deferred from 8). LOW.
7. **G21 golden-image placeholder pin** (sentinel:1082) — deployment must
   pin a real baseline. MEDIUM.
8. **G-items still open:** G1 key-class in envelopes, G2 receipt
   digest_algorithm field, G4 unsigned timestamps, G5 pipe/colon
   transcripts (conclave/receipt_v2/conduit — the receipt binding digest
   still uses colon-joined fields), G6 '=' unblocked, G9 prepare-vote
   digest, G10 sanitizer depth, G11 metric swallow, G13 policy fail-open,
   G14 ERP fixture fallback, G16 escrow log-and-continue, G20 proof
   algorithm unchecked, G23 quote PCR freshness, G24 oracle context,
   G26 genesis quote blob, G27 genesis API untested, G29 ask regression,
   G31/G32 synthetic fields, G33 waitlist MAC→ML-DSA, G38 harness
   ordering, G39 1Password, G40 lib-imports-pull-config.
9. **CI owed:** mypy on crypto modules, Postgres job (the 1 skipped test),
   ACVP KATs. Stage 9. HIGH — this is the standard-conformance gap.
10. **Push HELD:** .env in git history. Never rewrite (anchored roots);
    document, retire derived key IDs, allowlist scanner fingerprints.
    LAUNCH BLOCKER (founder action).

## 5. THE HONEST ONE-PARAGRAPH CLAIM (use this externally)

Harmos signs every receipt, revocation list, and conservation verdict with
ML-DSA-87 (NIST FIPS 204, category 5) over SHA-512 canonical transcripts,
verifiable by anyone from public fields alone. Classical-only primitives
exist solely where external protocols mandate them (labelled, never
PQ-claimed) or inside a quarantined legacy conduit that production refuses
to run. Node-to-node PQ sessions (ML-KEM-1024), SLH-DSA checkpoint co-signing,
the production genesis ceremony, ACVP conformance testing, and live
anchoring are the remaining work — tracked, staged, and never claimed
before they pass their gates.
