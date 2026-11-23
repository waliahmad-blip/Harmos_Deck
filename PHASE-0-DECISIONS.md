> STATUS 2026-11-18 (Cross-Verified & Reconciled): Historical Phase 0 Decisions Lock (`2026-10-14`, design baseline `d90b1e4`) audited and cross-verified against `HARMOS_MASTER_LEDGER_v1.6.md` (Appendix J, Current State block, `§24`, `D15`, `D99`, `D106`, `D125`, `D140`, `D162`, `C12` — governs wherever any historical snapshot disagrees), `HARMOS — Platform Overview (2026-11-18)` (branch `main`, Stage 5 complete `commit 32e573b`, `G3` signed revocation wave in flight), `HARMOS — Canonical Technical & Governance Blueprint (v3)`, `HARMOS — Master System Prompt (CANON v2.0)`, `HARMOS Bazar — Drop 1 Data Core (Reconciled)`, `CycloneDX 1.6 CBOM v2`, and `HARMOS AI Pitch Deck.pdf` (`01/10–10/10`)[cite: 12, 21].
> **Integration & Canon Reconciliation Note (`2026-11-18`):** All 12 sections of the `2026-10-14` Phase 0 Decisions Lock are preserved in full below and annotated with their `2026-11-18` canonical status (**BUILT**, **PARTIAL**, **PLANNED**, **RETIRED BY FOUNDER ORDER**, or **LAUNCH-GATED**). In the live `2026-11-18` repository (`main`), Drops 1–5 have been integrated (`BAZAR` plane #17 of 18 under `/v1/`, `BAZAR-MARKET` 26-screen UI, `BAZAR-API`, `ChainWriter` per-deal hash ledger, and `MCP` external verification are **BUILT**), subject to the pre-launch gates documented in §12.

# HARMOS BAZAR — PHASE 0 · DECISIONS LOCK

**Original Lock Date:** `2026-10-14` · **Cross-Verified & Reconciled:** `2026-11-18`
**Approval Status:** `APPROVED BY OWNER` (Baseline for all Phase 2+ code; integrated across Drops 1–5)
**Design Baseline:** Gallery version `d90b1e4` (`26` screens, all approved — mounted at `/bazar/*` via `BazarApp`)
**Primary IP:** `USPTO Provisional #63/915,788` *(filed 2025; Filing Confirmation `#5773` · Patent Center Reference `#73142303`; utility patent not yet filed)*[cite: 7, 12]

---

## 1 · What HARMOS Bazar Is

* **Global Multi-Model Market Layer:** A global P2P (plus B2C and B2B) marketplace verification floor built on top of HARMOS (`BAZAR` plane #17 of 18 under `/v1/`), originally seeded from the existing worldwide Facebook group *"Harmos Bazar"*.
* **Market Square vs. Cryptographic Notary (`Ledger §24`):**
  * The Facebook group (or any external marketplace calling `BAZAR-API`) serves as the **Market Square** (discovery, posts, comments).
  * **HARMOS** is the **Notary** (the deal layer): sealed deal rooms, append-only hash-chained evidence (`ChainWriter`), automated dispute arbitration (`Verdict` / `Synod`), and globally portable reputation (`Herald` passports `HLD-XXXX-XXXX-XX`).
* **Zero API Scraping / Link-Based Integration:** Because the Facebook Groups API is dead (deprecated Graph `v19`, all group permissions removed) and scraping violates Terms of Service, HARMOS never reads or posts to groups via API or scrapers. Integration operates exclusively through shareable deal links (`harmos.ai/r/<name>` and `/bazar/*` deal-link funnel `m00`) posted in comments, Messenger, or WhatsApp.
* **What a Bazar Receipt Proves (`Ledger §24`):** Proves that a specific tenant or counterparty submitted a payload with a verified `SHA-512` digest at a recorded timestamp inside an `ML-DSA-87` signed receipt and `ChainWriter` hash chain — **never** that the underlying commercial item or claim is independently lawful or truthful without external attestation.

---

## 2 · Money & Settlement Rails — Option A (Locked for Pilot) vs. Post-Pilot Escrow

* **Option A — Locked for Pilot (`HARMOS Never Touches Money`):**
  * HARMOS holds zero customer funds during the pilot. Counterparties settle directly off-platform via Wise, crypto, PayPal, or bank transfer.
  * The buyer uploads payment proof (`R2` object key + content digest + `masked_meta` only — zero raw financial PII persists in the database), which is cryptographically hash-sealed into the deal's `ChainWriter` Merkle chain.
* **Option B — Post-Pilot True Escrow (`Custodian` Plane):**
  * True escrow via licensed financial/custody partners (e.g., Wise Platform / Stripe Connect) is **POST-PILOT**, following legal consultation (`Deck Slide 09` Series A trigger: *licensed custody rails flowing*)[cite: 20].
  * *`2026-11-18` Engineering Status:* Paused-action escrow (`Custodian` plane & `ResolveEscrowRequest`) is **BUILT** in backend logic on demo rails, with closed-gate rebuilds (`Custodian ×2`) scheduled in **Stage 7** (`Platform Overview §4, §7`).
* **Option C — Autonomous Machine Settlement (`Machina` Plane):**
  * Programmable agent/stablecoin settlement via `Machina` (`Agent Banking & Identity`) is a later phase.
  * *`2026-11-18` Engineering Status Correction:* Whereas the `2026-10-14` snapshot noted `Machina` as simulation-only, in the `2026-11-18` codebase `Machina` is **BUILT** for agent accounts, `DID` verification methods (`F29`), `HS256` `jti`-bound sessions (`SHARED_SECRET_MAC`), hashed API keys, and tenant emergency eviction (`Platform Overview §4`), with zero live production payment volume today.

---

## 3 · Fees & Settlement Economics (`fees_enabled=False` Genesis Rule + `2026-11-08` Canon Update)

> **CRITICAL CANON RECONCILIATION (`Master System Prompt CANON v2.0` Law 3 & §6):** While this `2026-10-14` Phase 0 document and migration `0002_bazar_baseline.py` originally armed an inactive `70/20/10` revenue split (`realm owner 70 / HARMOS treasury 20 / network 10`), **the `70/20/10` revenue-split framing was RETIRED by founder order on `2026-11-08`** and must never be presented as active or historical revenue-sharing canon. Settlement follows `docs/DECISIONS/VALIDATOR-ECONOMICS.md` (single realized-revenue pool; independent witnesses `C9` accrue claims by cosigning checkpoints; **"zero revenue, zero payout"**) and `docs/DECISIONS/BAZAR-AFFILIATE.md` (tiered fee schedule), with every numeric parameter set exclusively by the founders.

* **Pilot Free-Tier Rules (`fees_enabled=False`):**
  * During pilot, **all platform fees = `$0`** (`fees_enabled=False` enforced on the seeded `"bazar"` genesis realm in `0002_bazar_baseline.py`).
  * Deal seals are free up to **5 deals/month** per member.
  * `Verdict` pre-deal trust checks are **free forever** (the core acquisition funnel).
  * A member's **first deal is never taxed**.
* **Flip Conditions (No Silent Price Flips):**
  * Fee activation occurs **per-realm** only after approximately **`50–100` sealed deals** and requires a **cryptographically sealed 30-day advance pricing notice (`fee_flip_notice_at`)** delivered to every realm member. Silent fee flips are prohibited.
* **Pricing Discipline & Deferred Paywall Screens at Flip Time:**
  * At flip time, subscription tiers (`Herald Pro`, `Agora`) are priced from **actual measured unit-cost data** (`WhatsApp OTP` + `R2` storage + local inference compute per user) and set strictly **above cost** so HARMOS never operates at a loss (the Bankruptcy-Proof Law).
  * Paywall UI screens **`m16` (`Herald Pro`)** and **`o22` (`Agora` checkout)** are intentionally deferred until flip time so prices reflect measured cost data rather than placeholders.

---

## 4 · Global by Design & Sanctions Compliance

* **Borderless & Currency-Agnostic:** Country-agnostic across any legal item, transaction value, or currency.
* **Reference FX & Post-Pilot Tracking Integrations:**
  * Foreign-exchange reference display via **Frankfurter** (free, no API key required).
  * Courier-agnostic shipment tracking via **AfterShip / 17track** (free tier, post-pilot).
* **Mandatory `OFAC` Sanctions Exclusion:**
  * The sole hard geographic exclusion is **`OFAC`-sanctioned regions**, enforced fail-closed at both **`OTP`-request / signup** and **`listing-create`** validators (`Drop 1 §2`).
* **Physical vs. Digital Goods Delivery Mechanics:**
  * **Physical Goods:** Tracking-anchored inspection windows (`72h` default window in Drop 1 schema defaults).
  * **Digital Goods:** Sealed delivery — file/link cryptographic digest + timestamp sealed in the deal chain, buyer confirms access, and buyer silence inside the inspection window triggers automatic deal completion.
  * *`2026-11-18` Cryptographic Digest Upgrade (`D140` / `D162`):* Whereas the `2026-10-14` draft specified `SHA-256` digests, all new HARMOS internal objects, manifests, and Merkle leaves now use **`NIST FIPS 180-4 SHA-512` (`64-byte` / `128-hex`)** (`~2^170.7` BHT post-quantum collision bound), with `SHA-256` confined strictly to external existence-rail adapters (`EXTERNAL_RECORDED`).

---

## 5 · Disputes — 3-Tier Automated Court (Zero Human Arbiters)

* **Tier 1 — Deterministic State-Machine Rules (`~60–80%` Expected Resolution):**
  * Tracking confirmed delivered + inspection window expired → auto-complete to seller.
  * No valid tracking submitted within shipping window → auto-refund / rule for buyer.
  * No payment proof uploaded within payment window → auto-cancel deal.
  * Digital delivery sealed + buyer silent through inspection window → auto-complete.
* **Tier 2 — `Synod` Multi-Agent AI Jury (`BUILT`):**
  * Existing `8` `Synod` deliberation wards evaluate the sealed evidence bundle (`Conclave` / `Synod` deliberation pipeline **BUILT** in backend) against quorum and confidence thresholds.
  * Each ward cites specific sealed evidence artifacts, and the deliberation transcript is sealed into the ledger.
  * **Appeals:** Trigger re-deliberation using an independent, freshly drawn set of wards.
  * **Immutable Dispute Receipts (`Ledger §23.2`):** `Verdict` (`BUILT`) never mutates an original receipt; every ruling issues a new `ML-DSA-87` signed receipt carrying a `supersedes` link.
* **Tier 3 — Deterministic Public Fallback & `"Contested"` Status:**
  * Unresolved edge cases fall back to deterministic public rules and mark the transaction/counterparty record as **`"contested"`** on the trust graph.
* **Dispute Safety & Separation of Powers:**
  * Enforces auto-ruling value caps, a default **`$5/side` dispute bond** (realm-configurable), and Terms of Service establishing that automated rulings are final.
  * Platform owner retains **only** the platform moderation hammer (`p23` — access control and abuse enforcement), never verdicts, seals, or rulings. Realm-owner dispute views (`o19`) are strictly **watch-only** by design.

---

## 6 · Realms — Multi-Tenancy & Portable `Herald` Passports

* **Multi-Tenant Realm Architecture:**
  * Every group or external marketplace operates as an isolated **Realm** (`harmos.ai/r/<name>`) with its own branding, rules, fee schedule, and member roster, anchored into a shared global trust graph.
  * **One Engine, Three Presets:** `P2P` (peer-to-peer), `B2C` (merchant storefront), and `B2B` (milestones, invoices, multi-party approval).
* **Portable `Herald` Passport (`HLD-XXXX-XXXX-XX` — The Core Moat):**
  * A member's `Herald` trust passport is globally portable across all realms. When a new marketplace joins `Agora`, it inherits existing members' verified history; removal from a single realm never erases or alters their global passport.
* **`Agora` Console & Embeddable Widgets:**
  * `Agora` (`BUILT` schema; `0` live rows today) provides the realm-owner console plus single-line embeddable `Verdict` badge widgets reading directly from the trust graph.
* **Hard Database Invariant (`realm_id`):**
  * Every realm-scoped Bazar table carries a non-nullable `realm_id` column — enforced by a post-migration invariant check in `migrations/versions/0002_bazar_baseline.py` that aborts migration if violated.

---

## 7 · Reputation & Skin-in-the-Game Vouching

* **Baseline & Progression:** Every `Verdict` reputation score initializes at **`50`** and rises exclusively through completed, cryptographically sealed deals.
* **Asymmetric Vouching (`Skin in the Game`):**
  * Vouching for a new trader yields **`+1`** reputation if their first `3` sealed deals complete cleanly without dispute, and **`−3`** if any of their first `3` deals is lost in a dispute.
* **Portability Boundary:** Both `Verdict` scores and `Vouches` are globally portable on the `Herald` passport; realm membership itself is local to each realm.

---

## 8 · Design System & 26-Screen UI Architecture (`gallery d90b1e4`)

* **Visual Tokens & Typography:**
  * Deep-space dark surface palette; semantic sovereign accents: **Cyan `#00E5FF` (`HARMOS`)**, **Violet `#A855F7` (`NOORIX`)**, and **Amber `#F59E0B` (`AEGIS`)**; frosted glass panels.
  * **Typography:** `JetBrains Mono` for all numbers, `SHA-512` / `ML-DSA-87` hex digests, and timestamps; `Space Grotesk` for display headings.
  * **Geometry & Motion:** Border radii `6 / 10 / 14 / 20 px`; `3px` accent-soft focus rings; glowing semantic status dots; `3px` separator dots; `150ms` staggered reveals.
* **8 Bazar-Exclusive Animations (`M1–M8`):**
  * `M1 seal-stamp` · `M2 merkle-vine` · `M3 passport-orbit` · `M4 otp-waterfall` · `M5 conveyor-drift` · `M6 ward-arcs` · `M7 coin-fall` · `M8 realm-pulse`.
  * *(Deck animations — rotating 32-slogan boot sequence, seal assembly, glyph matrix, and particle glow — remain exclusive to the main `Q-DECK` shell.)*
* **26 Approved Screens (`Mounted in BazarApp` — `Blueprint v3 §5.3`):**
  * **Member (`m00–m15`, Mobile):** `16` screens (`m00` = deal-link funnel; `m10` = dual physical & digital delivery state machine).
  * **Realm Owner (`o16–o21`, Desktop):** `6` screens (`o19` = watch-only dispute console).
  * **Platform Operator (`p22–p25`, Desktop):** `4` screens (`p23` = platform moderation hammer).

---

## 9 · Database Schema (`realm_id` Enforced Across All Tables)

* **Phase 0 Core Entities (`14` Domain Groups Expanded to `18` ORM Tables & `96` Indexes in Drop 1 `src/harmos/models/bazar.py`):**
  * `listings`, `listing_photos`, `deals` (`currency`, `seller_country`, `buyer_country`, `inspection_hours`), `deal_events` *(sealed)*, `deal_messages`, `payment_proofs` *(sealed)*, `disputes`, `dispute_rulings` *(sealed)*, `vouches`, `shipments` (`courier` / `tracking` / `status`), `realms`, `realm_members`, `widgets`, and `notification_prefs` (plus supporting Drop 1 vocabulary/reputation/flag/audit tables).
* **Cryptographic & Migration Rules (`2026-11-18`):**
  * All deal-critical writes are sealed via `ChainWriter` and `FIPS 204 ML-DSA-87` receipts (`HARMOS-SIG-V2:bazar:<object>`).
  * `migrations/versions/0002_bazar_baseline.py` `downgrade()` refuses to drop tables or destroy sealed evidence unless `HARMOS_ALLOW_BAZAR_TEARDOWN=1` is set.
  * **Stage 8 Launch Blocker:** Production `PostgreSQL` requires additive-first column widening across `202` `String(64)` columns in `10` models so `128-hex` `SHA-512` digests persist without truncation (alongside PostgreSQL full-text search parity for SQLite `FTS5`).

---

## 10 · Accounts & External Integrations (`Owner Homework` + `PROTOCOL_MANDATED` Doctrine)

* **Messaging & Identity:**
  * Meta Business account + Meta Developer account.
  * **WhatsApp Business API (Cloud API)** with a dedicated SIM registered in Pakistan (domestic authentication OTP `~$0.015/msg` vs. `$0.075` international; per-delivered-message pricing; from Oct 2026 service messages billable after `1,000` free/month).
  * Optional local SMS fallback, Resend / SendGrid (email), and Sentry error monitoring.
* **Object Storage & Post-Pilot Utilities:**
  * **Cloudflare `R2`** or **Cloudinary** for listing photos and payment proof blobs (`R2` key + content digest + `masked_meta`).
  * Post-pilot free tiers: **AfterShip / 17track** (tracking) and **Frankfurter** (FX reference).
  * Post-pilot + legal counsel: **Wise Platform / Stripe Connect** (Option B licensed custody escrow).
* **`2026-11-18` External Rail Doctrine (`PQC Architect Prompt v3.1`, `CBOM v2`):**
  * External third-party interfaces (`Cloudflare R2 / AWS SigV4`, `Stripe HMAC`, outbound webhook `HMAC-SHA256`, `TOTP SHA-1`) carry the policy-enforced **`PROTOCOL_MANDATED`** evidence label (zero standalone PQ evidence claim); cryptographic integrity rests on HARMOS's own `SHA-512` + `ML-DSA-87` manifest above the rail.

---

## 11 · Build Order & `2026-11-18` Integration Status

| Phase | Historical Scope (`2026-10-14`) | `2026-11-18` Cross-Verified Status (`main`, Stage 5 Complete `32e573b`) |
|---|---|---|
| **Phase 0** | Phase 0 Decisions Lock (`this document`) + external accounts initiated | **DONE** (`2026-10-14`) |
| **Phase 1** | Auth (`WhatsApp OTP`), `Herald` identity (`HLD-XXXX-XXXX-XX`), realm scaffold with `realm_id`, `m00` deal-link funnel | **INTEGRATED / BUILT** (`Drop 1` data core + `BazarApp` entry gates) |
| **Phase 2** | Listings + deal room + payment proofs (`m05–m09`), owner console (`o16–o18`); pilot `15`-screen slice (`m00–m11`, `m15`, `o16–o18`) | **INTEGRATED / BUILT** (`26`-screen `BazarApp` sub-router + `BAZAR-API` **BUILT**) |
| **Phase 3** | Courier tracking, digital sealed delivery, my deals (`m10`, `m11`) | **INTEGRATED / BUILT** (`ChainWriter` per-deal hash ledger **BUILT**) |
| **Phase 4** | 3-tier automated disputes + `Synod` / `Verdict` wiring (`m12`, `o19`) | **INTEGRATED / BUILT** (`Conclave` / `Synod` & `Verdict` `supersedes` receipts **BUILT**) |
| **Phase 5** | Portable `Herald` passport, vouches, settings, embeddable widgets (`m13`, `m14`, `o20`, `o21`) | **INTEGRATED / BUILT** (`bazar_reputation`, `bazar_flags`, `MCP` external chain verifier **BUILT**) |
| **Phase 6** | Platform sentinel (`p22–p25`) & pre-flip readiness review | **BUILT IN ENGINE / PRE-LAUNCH GATED** (gated on `D99`/`C12` shared rate-store, Stage 7 `Custodian` rebuilds, Stage 8 `PostgreSQL` widening, and `0` live Bitcoin anchors until launch pre-flight passes) |

---

## 12 · Standing Constraints — Reconciled with `2026-11-18` Engineering & Capital Canon

1. **Governance & Approval Gate (`Founder Workflow`):**
   * No production code, stage transition, deletion, dependency change, or destructive migration executes without explicit founder approval — silence is never consent.
2. **Repository & Git Discipline (`Reconciled`):**
   * *Historical `2026-10-14` Note:* Referenced `github.com/waliahmad-blip/Harmos_Deck ONLY (frontend main, backend master)`.
   * *`2026-11-18` Canon:* Consolidated monorepo at `/data/Omen/AI_Projects/Harmos AI/` on branch **`main`** (`Harmos_Deck` private per `R15`). **Git push is currently `HELD`** because a historical `.env` exists in git history — never push until resolved by the founder, and **never rewrite git history** (retire derived key IDs and allowlist scanner fingerprints instead so anchored manifest roots are never invalidated).
3. **Runtime Services, Ports & Local Inference Boundary (`Reconciled`):**
   * `harmos-gateway` (`127.0.0.1:8002`), `harmos-presenter` (`:3001`), `noorix-gateway` (`127.0.0.1:8100`, reached exclusively via local shim `http://172.28.0.1:8200/v1` — direct `:11434` Ollama calls forbidden), and `cloudflared-harmos.service` (stopped / `inactive` per `PR-4` until launch readiness).
   * Shared rate-store quota gate (`Ledger D99, C12`) must land before onboarding paid external tenants onto `BAZAR-API`.
4. **Cryptographic & Anchor Honesty (`Reconciled with Stage 5 `32e573b` & `G3` Wave`):**
   * *Historical `2026-10-14` Note:* Stated `"PQC = functional model, zkML = API shape."`
   * *`2026-11-18` Canon:* `NIST FIPS 204 ML-DSA-87` (`PQCSigner`), `FIPS 180-4 SHA-512` manifests and odd-node-promotion Merkle trees (`~2^170.7` BHT PQ collision), `FIPS 203 ML-KEM-1024` engine (`Citadel`), `G3` Genesis-signed revocation lists (`harmos.lib.revocation`), and Router #22 signed conservation recomputation (`POST /v1/verify/conservation`, `zero_knowledge: false`) are **BUILT** (`1,832` passing tests, `285` PQ-grade). The legacy `EZKL/BN254` ZK stack was **deleted in Stage 5 (`32e573b`, `D15`)**. `SLH-DSA-SHA2-256s` (`FIPS 205`) co-signing, `C3` Conduit handshake (`Stage 6`), offline witnessed `Genesis PROD` key ceremony, and live Bitcoin anchoring (`0` live anchors today, `anchored: false`) are **PLANNED / LAUNCH-GATED** ahead of the targeted **`1 January 2027`** global launch (**IN BUILD**)[cite: 6].
5. **Capital Posture & Co-Founder Governance (`Reconciled`):**
   * *Historical `2026-10-14` Note:* Stated *"zero-burn, free tiers, no dependence on angel money."*
   * *`2026-11-18` Canon:* HARMOS was bootstrapped independently to its working `118K+` LoC Python / `55K+` LoC Svelte codebase with zero external capital[cite: 7, 15], and Harmos Inc. (Delaware C-Corp) is now preparing a **`$5.0M` Min / `$7.5M` Max Seed Round** (`$15.0M–$20.75M` Pre-Money, 24-month runway) to fund cryptography engineering, licensed custody rails, audits, and global launch (`Deck Slide 09`)[cite: 20]. Co-Founder & President **Noorish Sabah's** civil-service resolution (`D106`) remains bound to the fixed routing rule (`"That question the founders will answer directly."`).
