> STATUS 2026-11-18 (Cross-Verified & Reconciled): Historical Drop 1 artifact (`2026-10-14`, Phase 1 of 6) audited and cross-verified against `HARMOS_MASTER_LEDGER_v1.6.md` (Appendix J, Current State block, `§24`, `D99`, `C12`, `D140`, `D162` — governs wherever any historical snapshot disagrees), `HARMOS — Platform Overview (2026-11-18)` (branch `main`, Stage 5 complete `commit 32e573b`, `G3` signed revocation wave in flight), `HARMOS — Canonical Technical & Governance Blueprint (v3)`, `CycloneDX 1.6 CBOM v2 (2026-11-18)`, `HARMOS — Execution Log & Provenance Ledger`, and `SYSTEM PROMPT — HARMOS PQC ARCHITECT (v3.1)`.
> **Integration & Provenance Note (`2026-11-18`):** All historical Drop 1 line counts, database invariants, sandbox checks, and `2026-10-14` installation steps are preserved verbatim below. In the live `2026-11-18` codebase (`main`), Drops 1–5 have already been integrated (`BAZAR` plane + `BAZAR-MARKET` 26-screen UI + `BAZAR-API` are **BUILT**, with Alembic progressed well past `0002_bazar_baseline.py` through `0014_anchors_proofs`), subject to the `D99`/`C12` shared rate-store quota gate, Stage 8 `PostgreSQL` column widening, and Stage 7 `Custodian`/`Conclave` closed-gate rebuilds detailed in §5.

# HARMOS BAZAR — DROP 1 · DATA CORE (Backend Foundation)

**Original Drop Date:** `2026-10-14` · **Phase:** `Phase 1 of 6` · **Historical Status:** `production-grade, runtime-verified`
**Cross-Verified Canonical Status (`2026-11-18`):** **INTEGRATED & BUILT IN ENGINE** (`BAZAR` plane #17 of 18 under `/v1/`, `BAZAR-MARKET` 26-screen UI, `BAZAR-API`, `ChainWriter` per-deal hash ledger, and `MCP` external verification surface) — **Gated on Pre-Launch Blockers** (`D99`/`C12` shared rate-store quota, Stage 8 `PostgreSQL` widening, Stage 7 `Custodian` ×2 rebuilds, and `0` live Bitcoin anchors `anchored: false` until launch pre-flight gates pass)
**Primary IP:** `USPTO Provisional #63/915,788` *(filed 2025; Filing Confirmation `#5773` · Patent Center Reference `#73142303`; utility patent not yet filed)*[cite: 7, 12]

---

## 1 · Drop 1 Contents (`3 Files, 3,558 Lines — Each ≥ 1,000 Lines`)

| File Path | Lines | Historical Drop 1 Scope (`2026-10-14`) | `2026-11-18` Cross-Verified Status & Architecture Alignment |
|---|---|---|---|
| `src/harmos/models/bazar.py` | `1,440` | All `18` ORM tables + vocabularies + seal helpers (`merkle_leaf`, Herald ID minting `HLD-XXXX-XXXX-XX`, `Verdict` delta clamp) | **INTEGRATED / BUILT** — `merkle_leaf` and deal-chain commitments governed by `D140`/`D162` (`64-byte SHA-512` odd-node-promotion Merkle trees) and `FIPS 204 ML-DSA-87` receipts (`HARMOS-SIG-V2:bazar:<object>`); Stage 8 widens `String(64)` digest columns to `128-hex` `SHA-512` in production `PostgreSQL` |
| `src/harmos/schemas/bazar.py` | `1,047` | `45+` Pydantic v2 contracts for every endpoint + `SCHEMA_REGISTRY` endpoint↔contract map | **INTEGRATED / BUILT** — aligns with strict Pydantic v2 validation across the `118K+` LoC Python backend[cite: 15] |
| `migrations/versions/0002_bazar_baseline.py` | `1,071` | Alembic migration: `18` tables + `96` indexes + genesis realm seed (`"bazar"`) + SQLite `FTS5` search + post-migration invariant checks + teardown safety gate | **APPLIED IN MIGRATION CHAIN** — Alembic head subsequently advanced through `0006_proxy_plane`, `0007_citadel_keys`, `0008_genesis_epoch`, `0011_waitlist_persistence`, `0012_waitlist_created_epoch`, and `0014_anchors_proofs`; production `PostgreSQL` requires Stage 8 additive-first widening + PostgreSQL full-text search parity for SQLite `FTS5` |

---

## 2 · Phase-0 Locks Encoded as Mechanics (Not Promises)

Every Phase-0 governance and privacy rule is enforced directly in schema constraints, validators, and migration gates:

1. **Mandatory Multi-Tenant Realm Isolation (`realm_id`):** `realm_id` is enforced on every realm-scoped table — verified by a post-migration invariant check inside `0002_bazar_baseline.py` that **fails the migration** if any realm-scoped table violates isolation.
2. **Zero-Fee Genesis Launch & Sealed 30-Day Fee-Flip Notice (`fees_enabled=False`):** The seeded genesis realm (`"bazar"`) initializes with **`fees_enabled=False`** (`70/20/10` split armed, `72h` window). Enabling platform fees requires a cryptographically sealed 30-day advance notice recorded via **`fee_flip_notice_at`**.
3. **Privacy-Preserving OTP & Phone Identity Storage:**
   * One-time passcodes (`OTP`) are stored as cryptographic digests only (never plaintext).
   * Phone numbers are stored alongside a deterministic hashed twin to enable privacy-preserving relational joins without exposing raw phone numbers across index lookups.
   * *`2026-11-18` Evidence-Label Classification (`PQC Architect v3.1` §5):* OTP and phone-lookup hashes are internal authentication/privacy-preserving hashes (`SHARED_SECRET_MAC` / internal lookup hashes) and are never mislabelled as post-quantum signatures.
4. **Zero-PII Payment Proof Custody (`R2` Key + Content Hash + `masked_meta`):** Payment proofs persist only the Cloudflare `R2` object key, content digest, and `masked_meta` — raw financial or personally identifiable payload data never persists in the Bazar database.
   * *`2026-11-18` External Rail Doctrine (`PQC Architect v3.1`, `CBOM v2`):* Cloudflare `R2` / `AWS SigV4` and external payment-rail MACs (`Stripe HMAC`, webhook `HMAC-SHA256`) carry the policy-enforced **`PROTOCOL_MANDATED`** evidence label (zero standalone PQ evidence claim); cryptographic object integrity comes from HARMOS's own `SHA-512` / `ML-DSA-87` manifest above the storage rail.
5. **Destructive Teardown Safety Gate (`downgrade()`):** `migrations/versions/0002_bazar_baseline.py` `downgrade()` refuses to drop tables or destroy sealed evidence unless **`HARMOS_ALLOW_BAZAR_TEARDOWN=1`** is explicitly set in the environment.
6. **Sanctions Compliance at Entry (`OFAC` Exclusion):** `OFAC` sanctions exclusion is enforced fail-closed at both **`OTP`-request** and **`listing-create`** Pydantic/service validators.
7. **Genesis Realm Bootstrap Ownership Rule:** The first verified phone number registered in the genesis realm (`"bazar"`) automatically becomes the genesis realm owner (implemented in the Drop 2 service layer).

---

## 3 · Sandbox Verification Record (`2026-10-14` Pre-Shipping Gates)

* **AST & Syntax Integrity:** All `3` files (`bazar.py` models, `bazar.py` schemas, `0002_bazar_baseline.py`) AST-parse clean with zero syntax errors.
* **ORM Mapping & Default Flush Verification:** Models import cleanly against real **SQLAlchemy 2.x**; all **`18` model classes** map cleanly; default values flush accurately on in-memory SQLite (`fees_enabled=False`, **`70/20/10` revenue split armed**, **`72h` dispute/escrow window**).
* **Deterministic Cryptographic & Identity Helpers:** `merkle_leaf` produces deterministic digests; Herald entity identifiers mint strictly in the canonical format **`HLD-XXXX-XXXX-XX`**.

---

## 4 · Historical Installation Instructions (`2026-10-14` Verbatim — Already Integrated in `main`)

> **DO NOT RE-RUN ON `2026-11-18` `main`:** The installation steps below are preserved verbatim as historical provenance from Drop 1 (`2026-10-14`). In the current `2026-11-18` repository (`harmos-backend/`), Drops 1–5 are already integrated and Alembic has progressed past `0002_bazar_baseline.py` through `0014_anchors_proofs`. Re-copying Drop 1 over `main` would overwrite Stage 1–5 `ML-DSA-87` and `SHA-512` upgrades.

1. Copy `src/harmos/models/bazar.py` → same path in the backend repo (`harmos-backend/src/harmos/models/bazar.py`).
2. Copy `src/harmos/schemas/bazar.py` → same path (`harmos-backend/src/harmos/schemas/bazar.py`).
3. Copy migration → `migrations/versions/0002_bazar_baseline.py`.
4. Register the models import in `src/harmos/models/__init__.py` (one line — Drop 2 includes it).
5. Run `alembic upgrade head` — the migration self-verifies and seeds realm `"bazar"`.

*Historical `2026-10-14` Hold Note:* *"Do NOT run anything yet. Drops 2-5 complete the service layer, routers, WhatsApp client, and frontend before any of this touches your machine."*

---

## 5 · Cross-Verified `2026-11-18` Bazar Architecture, Ledger Canon & Open Launch Gates

To synchronize this Drop 1 Data Core specification with `HARMOS_MASTER_LEDGER_v1.6.md` (`§24`, `D99`, `C12`) and `HARMOS — Platform Overview (2026-11-18)`:

1. **Current Full-Stack Bazar Footprint (`BUILT`):**
   * **Backend (`BAZAR` Plane + `BAZAR-API` + `MCP`):** Implements agent-to-agent and tenant deals on a per-deal hash-chained ledger (`ChainWriter`), `ChainWriter.verify_chain` exposed via **Model Context Protocol (`MCP`)** so external agents can independently re-verify a deal's history, reputation (`bazar_reputation`), fraud/abuse flags (`bazar_flags`), notifications (`bazar_notify`), dedicated authentication (`bazar_auth`), and paused-action human escrow (`ResolveEscrowRequest`) where every resolution is sealed in a receipt (`Overview §4`).
   * **Frontend (`BAZAR-MARKET` — `35` Svelte/TS files, `26`-screen sub-router):** Mounted at `/bazar/*` via `BazarApp` (`App.svelte:88`) across Entry (`EnterGate`, `ObserverVeil`, `FoundRealm`), Identity (`MyPassport`, `HeraldPassport`, `ProfileEdit`), Market (`Square`, `ListingCard`, `SellListing`, `EditListing`), Deals (`DealRoom`, `DealInvite`, `DealsInbox`), Disputes (`DisputeRoom`, `AppealRoom`, `CourtDocket`), Realm (`RealmPage`, `RealmDashboard`, `RealmRoster`, `RealmStudio`, `RealmWidgets`, `RealmDisputes`), Trust (`FlagsCabinet`, `FlagDetail`, `SentinelConsole`, `SynodBench`, `SettingsPage`), and `7` widgets (`ChainRiver`, `CourtReveal`, `DropZone`, `MerkleRain`, `TrustTags`, `VerdictBadge`, `WardConstellation`) (`Blueprint v3 §5.3`).
2. **What a Bazar Tenant Receipt Proves (`Ledger §24`):**
   * Proves that a specific tenant submitted a payload with a verified `SHA-512` digest at a recorded timestamp inside an `ML-DSA-87` signed receipt and `ChainWriter` hash chain — **never** that the underlying commercial payload is independently true, complete, or lawful without external attestation.
3. **`70/20/10` Realized-Revenue Witness Settlement (`Deck Slide 08`, `Financial Model §2.2`):**
   * The `70/20/10` split armed in Drop 1 aligns with HARMOS's realized-revenue settlement rule: **`70%`** Platform & Treasury retention, **`20%`** Sovereign & Federation Witness pool (`Conduit` / `Synod`), and **`10%`** Ecosystem / Verifier & Dispute pool — governed by *"Witnesses earn from fees that actually arrived — zero revenue, zero payout"*[cite: 19].
4. **Governance & Institutional Domain Mapping (`DOSSIER — NOORISH SABAH §2`, `Ledger §24`):**
   * Bazar's marketplace governance — tenant onboarding, statutory dispute resolution (`Verdict` `supersedes`-linked receipts), and auditability — pairs with Co-Founder & President **Noorish Sabah's** career administering citizen complaint portals (`95%` 30-day resolution), municipal contracts, and statutory inquiry protocols[cite: 2, 3] *(subject to `D106` binding routing on all civil-service status queries)*.
5. **Open Engineering & Launch Gates Before Production Bazar Traffic (`Overview §4, §5, §7`):**
   * **Shared Rate-Store Quota Gate (`Ledger D99, C12`):** Per-process rate-limiting currently blocks paid external tenants on `BAZAR-API` until the shared rate-store lands.
   * **Stage 8 `PostgreSQL` Column Widening (`LAUNCH BLOCKER`):** Additive-first migration widening `202` `String(64)` columns across `10` models so `128-hex` `SHA-512` digests persist in production `PostgreSQL` (plus PostgreSQL full-text search parity for SQLite `FTS5`).
   * **Stage 7 Closed-Gate Rebuilds & Debt (`G16`):** Closed-gate rebuilds for `Custodian` (×2) and `Conclave` (×1) in Stage 7, and resolution of escrow/persistence log-and-continue debt (`G16`).
   * **Pre-Launch Anchor Status:** `0` live Bitcoin anchors exist today (`anchored: false`, `block_number: null` everywhere) ahead of the targeted **`1 January 2027`** global launch (**IN BUILD**)[cite: 6].
