> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS BAZAR — PHASE 0 · DECISIONS LOCK
Date: 2026-10-14 · Status: APPROVED BY OWNER · Baseline for all Phase 2+ code
Design baseline: gallery version d90b1e4 (26 screens, all approved)

---

## 1. WHAT HARMOS BAZAR IS

- A global P2P market layer on top of HARMOS, seeded from the existing
  worldwide Facebook group "Harmos Bazar".
- The FB group remains the MARKET SQUARE (discovery, posts, comments).
  HARMOS is the NOTARY (deal layer): sealed deal rooms, evidence chains,
  automated dispute court, portable reputation.
- Facebook Groups API is dead (deprecated Graph v19, all permissions
  removed). No group reading/posting via API. No scrapers (ToS violation).
  Integration happens via shareable deal links posted in comments /
  Messenger / WhatsApp.

## 2. MONEY — OPTION A (LOCKED FOR PILOT)

- HARMOS NEVER TOUCHES MONEY. Parties pay each other directly via
  Wise / crypto / PayPal / bank transfer.
- Buyer uploads payment proof → hash-sealed into the deal's merkle chain.
- Option B (true escrow via licensed partner: Wise Platform / Stripe
  Connect) is POST-PILOT, after legal consult.
- Option C (stablecoin settlement via Machina) is later; Machina is
  currently SIM-only — crypto honesty rule applies.

## 3. FEES — 70/20/10 ARMED BUT DISABLED

- PILOT: ALL FEES = 0. Deal seals free up to 5/month per member.
  Verdict free forever (the funnel). First deal is never taxed.
- The 70/20/10 split (realm owner 70 / HARMOS treasury 20 / network 10)
  is designed and drawn (o17, p24) but INACTIVE.
- FLIP CONDITIONS: per-realm, after ~50–100 sealed deals, with a sealed
  30-day advance pricing notice to every member. No silent flips.
- AT THE FLIP: subscription prices (Herald Pro, Agora) are set from REAL
  cost data (OTP + storage + AI compute per user) and priced ABOVE COST
  so HARMOS never runs at a loss. Two paywall screens (m16 Herald Pro,
  o22 Agora checkout) are DESIGNED AT FLIP TIME, not now — prices are
  placeholders until cost data exists.

## 4. GLOBAL BY DESIGN

- Country-agnostic. Any item, any value, any currency.
- FX reference display via Frankfurter (free, no key).
- Courier-agnostic tracking (AfterShip/17track free tier, post-pilot).
- ONLY hard exclusion: OFAC-sanctioned regions, enforced automatically
  at signup and listing time.
- Physical goods: tracking-anchored inspection windows.
- Digital goods: sealed delivery (file/link SHA-256 + timestamp sealed,
  buyer confirms access, silence inside window = auto-complete).

## 5. DISPUTES — 3-TIER AUTOMATED COURT (NO HUMAN ARBITERS)

- TIER 1 — state-machine rules (tracking delivered + window expired →
  auto-complete; no tracking in window → buyer; no payment proof →
  cancel; digital sealed + buyer silent → complete). Expected to resolve
  ~60–80% of disputes.
- TIER 2 — Synod AI jury: existing 8 wards deliberate on sealed evidence,
  quorum + confidence threshold, each ward cites evidence, deliberation
  sealed. Appeal = re-deliberation with a different ward draw.
- TIER 3 — deterministic public fallback rules + "contested" reputation
  marks.
- SAFETY: auto-ruling value caps, dispute bond ($5/side default,
  realm-configurable), ToS states rulings are automated and final.
- Owner keeps ONLY the platform moderation hammer (p23) — access control,
  never verdicts, seals, or rulings. Realm-owner dispute view is
  WATCH-ONLY by design (o19).

## 6. REALMS — MULTI-TENANCY

- Every group/marketplace = a Realm: own link (harmos.ai/r/<name>),
  branding, rules, fees, roster. Shared global trust graph.
- One engine, 3 presets: P2P / B2C (merchant storefront) / B2B
  (milestones, invoices, multi-approval).
- Herald passport is globally portable across realms — the moat.
  A realm joining Agora inherits members' records; removal from a realm
  never touches the passport.
- Agora = realm-owner console + embeddable Verdict badge widgets
  (one-line script, live from the trust graph).
- HARD RULE: realm_id column on EVERY bazar table BEFORE Phase 2 code.

## 7. REPUTATION

- Verdict score starts at 50, rises only with sealed deals.
- Vouching: vouch for a new trader → +1 if their first 3 deals stay
  clean, −3 if one is lost in dispute. Skin in the game.
- Vouches and verdicts portable; realm membership is not.

## 8. DESIGN SYSTEM (APPROVED)

- Deep-space dark; cyan #00E5FF (HARMOS) / violet #A855F7 (NOORIX) /
  amber #F59E0B (AEGIS); glass panels; JetBrains Mono for all numbers,
  hashes, timestamps; Space Grotesk display.
- Radii 6/10/14/20 · 3px accent-soft focus rings · glowing semantic
  status dots · 3px separator dots · 150ms staggered reveals.
- 8 NEW animations, none reused from the deck:
  M1 seal-stamp · M2 merkle-vine · M3 passport-orbit · M4 otp-waterfall ·
  M5 conveyor-drift · M6 ward-arcs · M7 coin-fall · M8 realm-pulse.
  Deck animations (boot log, seal assembly, glyph matrix, particle glow)
  stay exclusive to the deck.
- 26 screens approved: member m00–m15 (mobile), owner o16–o21 (desktop),
  platform p22–p25 (desktop). m00 = deal-link funnel; m10 carries both
  physical and digital delivery states.

## 9. DATABASE — NEW TABLES (realm_id ON ALL)

listings, listing_photos, deals (currency, seller_country, buyer_country,
inspection_hours), deal_events (sealed), deal_messages, payment_proofs
(sealed), disputes, dispute_rulings (sealed), vouches, shipments
(courier/tracking/status), realms, realm_members, widgets,
notification_prefs. All deal-critical writes are merkle-sealed.

## 10. ACCOUNTS — OWNER HOMEWORK (can start NOW)

- Meta Business account + Meta Developer account
- WhatsApp Business API (Cloud API) with a dedicated SIM, registered in
  Pakistan (domestic auth OTP ~$0.015/msg vs $0.075 international;
  per-delivered-message pricing; from Oct 2026 service messages billable
  after 1,000 free/month)
- Cloudflare R2 or Cloudinary (listing photos)
- Post-pilot, free: AfterShip/17track (tracking), Frankfurter (FX)
- Optional: local SMS fallback, Resend/SendGrid (email), Sentry
- Post-pilot + legal: Wise Platform / Stripe Connect (Option B escrow)

## 11. BUILD ORDER

- Phase 0: THIS DOCUMENT (done) + accounts started.
- Phase 1: auth (WhatsApp OTP), Herald identity, realm scaffold with
  realm_id, m00 deal-link funnel.
- Phase 2: listings + deal room + payment proofs (screens m05–m09),
  owner console o16–o18. PILOT BUILDS 15 SCREENS: m00–m11, m15, o16–o18.
- Phase 3: tracking, digital delivery, my deals (m10, m11).
- Phase 4: disputes + Synod wiring (m12, o19).
- Phase 5: passport, vouches, settings, widgets (m13, m14, o20, o21).
- Phase 6: platform sentinel (p22–p25). Flip readiness review.

## 12. STANDING CONSTRAINTS (UNCHANGED)

- No production code until owner says go. No pushing until owner says
  push. Repo: github.com/waliahmad-blip/Harmos_Deck ONLY (frontend main,
  backend master). Owner runs all commands on his machine.
- api.ts additive-only frozen contract. systemd restarts only.
- Never touch Noorix (5173), 8080/8090/8188, noorix.harmos.ai tunnel,
  cloudflared-harmos.service. Ollama restart requires explicit approval.
- Crypto honesty: PQC = functional model, zkML = API shape.
- Bootstrap-first doctrine: zero-burn, free tiers, no dependence on
  angel money.
