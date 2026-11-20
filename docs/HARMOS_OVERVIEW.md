# HARMOS — Platform Overview

Status date: 2026-11-18 · Branch: main · Stage 5 complete (32e573b), G3 closed (eaaa0dd + follow-up).
Every capability below is labelled BUILT, PARTIAL, or PLANNED. Nothing here claims a check that does not run.

## 1. What Harmos Is

A sovereign receipt platform for the machine economy — the court, the notary, the escrow
for autonomous agents. Every agent action produces a cryptographically sealed execution
receipt a stranger can verify years later from public fields alone: no server, no DB,
no network, no secrets.

- **Court** — Conclave: multi-model deliberation, red-team/compliance risk, reality checks, sealed verdicts.
- **Notary** — receipts, code manifests, Merkle-committed traces, chronicle anchoring.
- **Escrow** — Bazar deals with paused-action escrow; every resolution receipted.

## 2. Post-Quantum Doctrine

| Boundary | Standard | Status |
|---|---|---|
| Signatures | ML-DSA-87 (FIPS 204) | BUILT — one signer, harmos.lib.merkle.PQCSigner |
| Key exchange | ML-KEM-1024 (FIPS 203) | engine BUILT; C3 handshake PLANNED (stage 6) |
| Checkpoint co-sign | SLH-DSA-SHA2-256s (FIPS 205) | PLANNED — provider decision pending |
| Digests | SHA-512, SHA3-512/SHAKE256/KMAC256 | BUILT |
| Password KDF | Argon2id (RFC 9106) exception | BUILT |
| Edge TLS | RFC 10024 hybrid into pure ML-KEM-1024 | PLANNED; confidentiality only, not authentication |

Forbidden on PQ boundaries: RSA/ECDSA/Ed25519/X25519-sole/SHA-1/MD5/SHA-256-primary/KZG-BN254/IPA.
EZKL stack deleted stage 5 (archive/d15-ezkl-final). Fail closed everywhere: required
digest_algorithm, FIPS 204 contexts HARMOS-SIG-V2:<plane>:<object>, length-prefixed
transcripts, versioned NUL-terminated domain tags, no DEV keys in PROD, no silent fallbacks.
Evidence labels: MLDSA87 / SHARED_SECRET_MAC (internal IPC) / EXTERNAL_RECORDED / NONE /
PROTOCOL_MANDATED. Billing and chat permanently outside the PQ claim.
External rails: SHA-256-mandating rails get labelled adapters; the PQ claim rests on the
ML-DSA-87 signature above the rail.

## 3. The Receipt

ExecutionReceipt seals: receipt_id, agent_id, action, conclave_verdict, manifest_hash
(SHA-512 over sorted per-file digests, content rides along), merkle_root (odd-node
promotion, never duplication), nonce, timestamp, ML-DSA-87 signature, v2 assurance_profile
signed inside the message. Anchor status lives in the log, never in signed bytes.

verify_integrity — three computed gates, never claimed:
1. signature_valid — real ML-DSA-87, fails closed.
2. manifest_matches — recomputed from carried content; unverifiable = failure with reason.
3. revocation_clear (G3, BUILT) — checked against an explicitly supplied signed list.
valid = conjunction. A check that cannot run never reports a pass.

### Revocation (G3 — BUILT, commits eaaa0dd + follow-up)
- lib/revocation.py: Genesis-signed ML-DSA-87 lists, context HARMOS-SIG-V2:revocation:list,
  SHA-512 length-prefixed canonical transcript, pinned cross-implementation KAT,
  signed issued_at/expires_at (90-day cap), strict sequence monotonicity per
  (key_class, plane), one-way revocation, explicit signed reinstatement only,
  DEV refused in production at parse and check time. 22 self-tests.
- lib/revocation_store.py: per-plane signed bundle (receipts, ask), required env slots
  HARMOS_REVOCATION_LIST_PATH / HARMOS_REVOCATION_GENESIS_PUBKEY, fail-closed startup,
  freshness re-checked on every read, expiry warning at <=7 days. Restart-only reload.
- Strict gate at every verify site: receipt.verify_integrity, verify_receipt_static
  (v1+v2), batch, conclave API, MCP, ask verifier/assembler/public card.
- validator_chain: missing 'revoked' field = ChainError, never defaults live.
- conduit: revocation sticky, epoch regression refused — stale signed-set replay
  cannot resurrect a revoked key.
- GET /v1/verify/revocation-list serves the bundle as public evidence; declared in
  describe_router; pins tightened to the 2-route contract.
- scripts/issue_revocation_bundle.py: operator issuance, supersede checks, carry-forward.
- 23 PQ-grade proofs incl fresh-process sovereignty, cross-plane refusal, tamper/replay/
  downgrade, gate-firing controls.

Honest caveats: completeness_bound false everywhere (no verified anchor); anchored false,
block_number null; zero_knowledge false on the conservation surface; round-trip tests are
not ACVP — FIPS 204 KATs owed (stage 9 CI).

## 4. Modules

18 product planes under /v1/ (registry test-enforced). Non-plane: agent, auth, billing,
fleet, mcp, presenter, proof, router, trees, verify, waitlist, websocket.

- **Conclave** (BUILT): 5-agent pipeline, fatal verdict exceptions never retried,
  dangerous-action denylist, receipts + batch verify.
- **Bazar** (BUILT): deals, hash-chained deal ledger (ChainWriter.verify_chain via MCP),
  reputation, flags, notifications, escrow resolution.
- **Ask** (BUILT): sealed answer receipts, verification card with per-check facts,
  daily anchor ledger (present-but-unverified until anchoring live).
- **Conduit** (PARTIAL): PBFT 2f+1, view-change replay refusal, CRDTs, validator chain
  Genesis→Synod→validators (A1). Session handshake broken by design, unreachable in PROD;
  kill switch stands (23-test suite); prior traffic disclosed, receipts NONE. C3 = stage 6.
- **Chronicle** (BUILT): hash-chained channels, epoch source, labelled rail serializers.
- **Stamp** (BUILT): PUF silicon tags, tamper status, tag revocation; rebuild stage 7.
- **Citadel** (BUILT): MLKEM1024Engine; custody = seeds (ML-DSA 32B, ML-KEM 64B d||z).
  Genesis PROD ceremony pending; dev key exists.
- **Verify Router #22** (BUILT): POST /v1/verify/conservation — signature + Merkle
  inclusion + exact int64 + recomputed invariant digest; 6 gates, 31 KATs; required env
  slots fail closed at import; GET /v1/verify/revocation-list.
- **Auth** (BUILT): default-deny + reviewed public allowlist (ratchet), refresh token IS
  the credential, JWT HS256 internal never PQ-labelled, Argon2id admin hashes, API keys
  hashed with expiry/IP allowlist. PoP request signing = B-wave.
- **MCP** (BUILT): external-agent receipt + deal-chain verification; membership reported
  separately from signature validity.

## 5. Stack

Python/FastAPI :8002, SQLAlchemy async, pydantic v2, slowapi. Svelte presenter :3001.
Dev SQLite; prod Postgres — 202 String(64) columns reject 128-hex (stage 8, launch blocker).
One crypto tree harmos.lib (crypto_core deleted, import gate 151 tests). Machine
enforcement: PQ ratchet (exact-count, only tightens), tombstone ratchet, auth ratchet,
kill-switch suite, verify_all 8 gates with detector-firing self-test. Green tests ≠ PQ
proof; dynamic proof suite owed (stage 9). Push HELD: .env in git history; never rewrite.

## 6. KUN-PQ (R7 — founder-owned)

FRI + Fiat-Shamir, SHA-512 inner (D162), raw proofs never Groth16-wrapped. Exact arithmetic
mandatory — Term 9 ~10^36x the others; floats annihilate the small terms. dt/m/h + 16
parameters founder-gated, never letter values (C20); ln f slack unbounded. Functions
<=80 lines (D122); 12-test gate owed, enumerated; "false until it succeeds". Spec parallel
now; implementation after stage 9. The equation and parameter values are founder-owned
and deliberately not reproduced here.

## 7. Pipeline

| Stage | Content | State |
|---|---|---|
| 1–4 | baseline, verify surface, crypto_core deletion | done |
| 5 | D15 ZK deletion + signed recomputation | done (32e573b) |
| G3 | revocation wave | done (eaaa0dd + follow-up) |
| 6 | C3 handshake | recon done; 5 founder decisions parked |
| 7 | C4/C5 + closed-gate rebuilds (custodian x2, conclave x1) | 7c signed bazar events done (6ca9622, 4575380, f713614); items 3-6 open |
| 8 | DB widening (additive first) + zkml_status drop | launch blocker |
| 9 | C6 + SLH-DSA + dynamic proofs + CI (mypy/Postgres/ACVP) + G-fixes | pending |
| 10 | project-wide regen, frontend verifiers, SDKs, docs sync, prose, 1Password, counsel, G40 | pending |
| R7 | KUN-PQ implementation | after 9 |

Anchor pre-flight (all five before first anchor): residue closed; R1 KATs + 24 self-tests;
E13 second verifier byte-for-byte; E6 clock skew; format frozen suite-agile.

**Blocking launch:** DB widening · slh_dsa provider · genesis PROD ceremony · push HELD.

**Open debt:** G1–G2, G4–G6, G9–G11, G13–G14, G16, G20–G21, G23–G24, G26–G27, G29,
G31–G33, G38–G40, G44–G49.

**New debt from the 2026-11-19 PQ downgrade X-ray** (full text: master ledger
Appendix X, X6):
G44 conduit kill switch is env-overridable via DEBUG · G45 conduit session
carries a false cipher-suite label · G46 conduit rekey bound and replay window
unenforced · G47 chronicle keccak silent fallback emits wrong EVM hashes ·
G48 envelope KEK uses PBKDF2-HMAC-SHA512, not an approved KDF (founder ruling
owed) · G49 passlib silent bcrypt downgrade. G44–G46 fold into the C3 rebuild;
G47–G49 are independent. B-waves: webhook signing/replay/rotation, TOTP at rest, PoP keys,
presenter registry, ledger drift, revocation hot-reload, patent counsel, prose
overclaims, infra B4.

**New debt from the G3 wave:** G40 — harmos.lib verification imports pull app config
transitively (SECRET_KEY required at import); a pure verifier should import zero app
settings. Stage 10. Revocation bundle hot-reload: B-wave (restart-only today).
Bundle expiry: re-issue before day 30 with scripts/issue_revocation_bundle.py
--sequence N+1 --previous <old bundle>, or the gateway refuses to start/verify.
Startup logs days-until-expiry and warns at <=7 days.

## 7b. G43 — Atomic state transitions

Every value/security state change (custody, bazar deals/listings, moderation,
identity session revocation) is serialized with PostgreSQL SELECT ... FOR UPDATE
row locks and atomic UPDATE ... WHERE compare-and-swap guards; conflicting
transitions fail closed. This is a concurrency-integrity guarantee under a
trusted-database assumption. It is NOT a cryptographic evidence claim and
carries no post-quantum label. Post-quantum evidence (ML-DSA-87, FIPS 204)
attaches to signed transition records where implemented (bazar deal state;
custody via its v2 signed chain), verifiable from public fields alone.

## 8. Governance

Founder approval before every stage transition, deletion, dependency change, destructive
migration, boundary change. Silence is never consent. Complete audit first, all
replacements in one deliverable. One command at a time, full absolute paths, .venv only.
Commit each green wave; never push (held), never rewrite history. Corrections recorded
openly. USPTO #63/915,788 (counsel review B-wave).
