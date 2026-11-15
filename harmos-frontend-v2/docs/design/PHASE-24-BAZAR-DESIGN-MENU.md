> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS — Phase 24 & Bazar UI Design Menu
**Design-first. Nothing gets built until you pick.** Reply with your choices (e.g. `AskHome: B, AnswerCard: A, Bazar font: Fraunces, Market: B…`) and the build follows exactly that.

---

## PART 0 — Cross-check: your approved plan vs what shipped

| Your spec item | Status |
|---|---|
| 8 backend files / 6 screens, no extra services | ✅ exact |
| Enums, indexes, cache table, metrics event table | ✅ 10 tables incl. `ask_metrics_events`, `ask_query_cache` |
| `privacy_mode`, `cache_scope`, no global cache for personal/zero-retention | ✅ enforced + red-team pinned |
| No public receipt without consent, unguessable `/verify/<id>`, no PII on public page | ✅ |
| High-risk domains cap at CHECK / abstain UNKNOWN | ✅ + hardened (engine floor: no source → no USE, any domain) |
| Repair: evidence-backed only, never a better guess | ✅ `ask_repair.py` + refusal state |
| MetricsEvent logging from first query | ✅ table + emit hooks |
| Red-team suite | ✅ 292 tests green |
| **Watch button user-facing** | ⚠️ **DEVIATION** — your guardrail said Option A (remove) or honest label. Shipped as `WATCH` in the action rail. **Fix queued:** relabel to `SAVE FOR RE-CHECK — alerts arrive in Phase 27`, or hide until Ph 27. Your call below. |
| **Receipt visibility `unlisted`** | ⚠️ schema column exists (`private`/`public`), `unlisted` not validated as a third state. **Fix queued:** one-line validator extension. |
| **Red-team launch GATES** (≤2% false-green, 0 unsafe USE, ≥10% abstention, p50 ≤3s…) | ⚠️ suite exists, gates not codified. **Fix queued:** `tests/redteam/test_gates.py` asserting the thresholds. |
| UI detailing / animation richness | ❌ **your complaint — this menu fixes it** |

---

## PART 1 — Design law (locked, both lanes)

- **Inspiration = the landing page:** deep void `#020406` ground, `#e8ecf1` ink, cyan `#00e5ff` / violet `#a855f7` / amber `#f59e0b` accents, glass panels, `font-display` headers, `mono` labels, spectral gradient text for emphasis only.
- **No-repeat rule:** banned motifs (already designed): aurora, grid-floor, drift motes, orbit chips, triad sigils, moat cards, seal-ring conic, mend-seam stitch, tier spine, calibration ticks + settling bead, ink-settle, spectrum aperture, trust dust, threshold seam glint, hex coin, ChainRiver.
- **Honesty contract:** every number on screen is live or honestly labelled; zero mock layers; UNKNOWN is a designed state, not an error.
- **Motion law:** component-scoped keyframes only, `prefers-reduced-motion` fallback everywhere, canvases pause when tab hidden, 60fps or nothing.
- **Mobile law:** every screen designed mobile-first then expanded; touch targets ≥44px.

---

## PART 2 — Phase 24 screens · 2 options each

### 1 · AskHome — the front door of Lane 2

**Option A — “PRISM GATE”**
- Layout: centered composer card; above it a cut-glass prism (SVG) resting on a hairline baseline. Legend chips (USE/CHECK/DO NOT USE/UNKNOWN) sit as four small glass lozenges under the composer, each with its verdict color.
- Signature motion: as you type, the text beam hits the prism and **splits into 4 faint spectral shards** (one per verdict color) that scatter and recombine — the question is being decomposed live. On submit, the shards **collapse into a single white beam** that fires downward and the answer stage unfolds.
- Ambient: slow caustic light-wobble behind the prism (SVG turbulence filter, subtle).
- Mobile: prism shrinks to a small gem above the composer; shards animate within a fixed 120px band.

**Option B — “ORACLE TIDE”**
- Layout: full-width tide-line (thin waveform) runs across the upper third; composer floats on it like a buoy. History entries are small foam-dots trailing the tide's right edge.
- Signature motion: the tide is **alive** — it ripples gently at rest; each keystroke sends a visible ripple; on submit a **pulse travels the full tide-line left→right**, and the verdict arrives as the returning wave that lifts the answer card up from below the waterline.
- Ambient: bioluminescent plankton dots (30 tiny points) drift along the wave, glowing on the pulse's arrival.
- Mobile: tide compresses to a 64px strip; pulse remains full-width.

---

### 2 · AnswerCard — the verdict artifact

**Option A — “LEDGER IMPRINT”**
- Layout: the answer is a heavy ledger page (glass-3, slight paper-grain texture via SVG noise). Verdict sits as a **wax seal** at top-right (dripped wax blob, verdict color, letter-pressed glyph — not the receipt's ring).
- Signature motion: on render, a **stamp arm descends** and the verdict seal *thuds* onto the page with a micro screen-shake (2px) and embossed shadow; paragraphs then **deboss in** (press into the page, shadow-first, then ink).
- Claims ledger: each claim a ledger line with a margin glyph — ✓ cyan / ◐ amber / ✕ red / ? slate.
- Mobile: seal drops to 48px, shake disabled, deboss kept.

**Option B — “CONSTELLATION BRIEF”**
- Layout: dark star-chart card. Each claim is a star; the answer text flows in a glass panel beneath the chart.
- Signature motion: supported claims **ignite and lock into constellation lines** (edges draw between related claims); UNKNOWN claims **flicker slowly**, never connecting — you *see* the weak links. Verdict banner sweeps in as a horizon line under the chart.
- Interaction: tapping a star scrolls to its claim paragraph and flashes its evidence edges.
- Mobile: chart becomes a horizontal strip of stars above the text.

---

### 3 · VerdictStrip — the decision instrument

**Option A — “RADAR VERDICT”**
- Layout: a semicircular radar dial; four verdict zones painted as colored arcs (green/amber/red/slate). Domain + grade readouts in mono beneath.
- Signature motion: a **needle sweeps** the dial once (with a soft echo-ring at each pass), hesitates over the runner-up zone for a beat — then **settles** onto the decided verdict with a hard stop and a single echo pulse. Honesty detail: the hesitation is real (driven by confidence grade), not theater.
- Mobile: dial flattens to a horizontal arc; sweep identical.

**Option B — “FULCRUM SCALE”**
- Layout: a balance beam on a glass fulcrum. Left pan: the answer. Right pan: three weight blocks — EVIDENCE, FRESHNESS, CONSENSUS — sized by their grades.
- Signature motion: weights **drop onto the pan one by one** (with mono labels clunking in); the beam tips, oscillates, and **locks**; the verdict chip slides out of the fulcrum slot. DO_NOT_USE = beam slams left and a red brake-bar slams down.
- Mobile: pans stack vertically, beam rotates 90°.

---

### 4 · EvidenceDrawer — the proof layer

**Option A — “STRATA EXCAVATION”**
- Layout: drawer opens as a **geological cross-section**: T1 sources are bedrock (bottom, deepest color), T5 is topsoil dust (top, faintest). Each source is a sediment band with URL, publisher, freshness fossil-tag.
- Signature motion: on open, a **drill line bores down** through the strata top→bottom, each layer sliding in as the drill passes it. Contradicting sources appear as **fault lines** (cracked, offset bands).
- Mobile: strata become stacked bands, drill becomes a descending highlight bar.

**Option B — “PRISM REFRACTION”**
- Layout: single white beam enters top-left, hits a prism node, **splits into 5 colored rays** (T1 cyan → T5 grey), each ray feeding its source rows.
- Signature motion: rays **draw on** with light-trail easing; hovering a source intensifies its ray and the others dim; stance tags (supports/contradicts) are small +/− lenses on the ray.
- Mobile: rays become a vertical spectrum rail; draw-on preserved.

---

### 5 · RepairBlock — the correction

**Option A — “CORRECTION LOOM”**
- Layout: the flawed answer hangs as woven fabric; the repair is woven below it.
- Signature motion: the wrong sentences **unravel** (threads pull out sideways and vanish), then the corrected text **re-weaves** line by line, shuttle-line crossing left→right per line. Issue banner is a torn selvedge edge.
- Distinct from mend-seam: that was a stitched tear; this is full weave/unweave.
- Mobile: single-column weave, shuttle horizontal.

**Option B — “BLUEPRINT PATCH”**
- Layout: original answer rendered as a drafting blueprint (cyan-line on deep blue-black, gridless — grid-floor is banned). Corrections arrive as **vellum patches** pinned over the wrong sections with dashed cut-lines and pin dots.
- Signature motion: patches **slap down** with a paper-settle flutter; peeling a patch (tap) briefly shows the original underneath in red-line.
- Mobile: patches full-width, peel via tap-and-hold.

---

### 6 · PublicReceipt — the proof anyone can check

**Option A — “OBSIDIAN MONOLITH”**
- Layout: the receipt is a standing black-glass monolith centered on the void. Verdict glyph at crown; hash ledger carved as recessed lines down the body.
- Signature motion: three verification glyphs (SIGNATURE / CHAIN / EVIDENCE ROOT) **ignite in sequence** down the monolith — each a carved symbol filling with molten light. Overturned receipt: monolith cracked, light bleeds red through the crack.
- Mobile: monolith scales, ignition vertical rhythm identical.

**Option B — “VAULT DOOR”**
- Layout: receipt as a circular vault door (brushed dark metal via conic gradients — flat color, not the seal-ring's fill animation). Fields arranged as concentric engraved rings of mono text.
- Signature motion: the three checks are **three locking bolts** that slide home one at a time with a heavy clunk; when all three seat, the door's center hub does a quarter-turn and the verdict plaque flips over from “UNVERIFIED” to the sealed verdict.
- Mobile: door scales to fit; bolts animate along the diameter.

---

## PART 3 — Bazar total redesign (27 screens + shell + widgets)

### 3.1 · Global font — pick one (applies to all Bazar only; deck keeps Space Grotesk)

**Option F1 — “Fraunces + IBM Plex Mono”** — a serif display face (soft, sovereign, bazaar-of-record feel) for headers/numbers, Plex Mono for hashes/labels. Warm, trustworthy, unmistakably different from the deck.
**Option F2 — “Sora + JetBrains Mono”** — geometric sans, closer to the deck family but rounder and friendlier for consumers; lower risk, less distinctive.

Both vendored locally (no CDN calls, no privacy leak).

### 3.2 · Global motion system — pick one

**Option M1 — “SILK PHYSICS”** — every entrance is a spring (overshoot 4%, settle 300ms); lists cascade with 40ms stagger; page transitions are silk-sheet cross-fades. Feel: expensive, calm.
**Option M2 — “INK & EMBER”** — SVG strokes draw themselves on; gold ember particles rise off primary actions; success states send one ember up the screen. Feel: crafted, alive.

### 3.3 · Global color — pick one

**Option C1 — “SOVEREIGN GOLD”** (keep bazar identity): gold `#f59e0b` primary on `#020406`, cyan reserved for verified/trust signals only, violet for court/justice. Bazar stays visually separate from the deck.
**Option C2 — “LANDING ALIGNED”**: full landing palette (cyan primary), gold only for money/escrow. Bazar feels like a district of the same city.

### 3.4 · Screen families — 2 directions each (covers all 27 screens)

**FAMILY 1 — Entry & Veil** (`EnterGate`, `ObserverVeil`)
- A “CURTAIN RISE”: the gate is a heavy theatre curtain of layered glass slats; unlocking lifts the slats in a staggered rise; the Veil renders the market behind frosted rippling glass that clears in patches where you hover.
- B “BAZAAR GATEHOUSE”: two massive doors (SVG) part inward on enter; the Veil is a hanging fabric with embroidered gold sigils, swaying on a breeze curve.

**FAMILY 2 — Market Floor** (`Square`, `ListingCard`, `SellListing`, `EditListing`)
- A “MERCHANT AISLES”: listings as stalls along a receding perspective aisle; scroll = dolly forward; each stall's lantern glows with its trust grade. ListingCard opens like a stall canopy unfolding.
- B “CARAVAN BOARD”: listings as cards on a great caravan board, pinned with wax; hover lifts the card on a string; SellListing is a blank card being scribed in real time as you type the form.

**FAMILY 3 — Deal Flow** (`DealsInbox`, `DealInvite`, `DealRoom`)
- A “SEALED MISSIVES”: deals are wax-stamped letters; inbox rows tilt open on hover; DealRoom is a round table with the deal terms orbiting as a slow carousel, each term locking with a clack when agreed.
- B “HANDSHAKE LEDGER”: the deal as a two-column ledger, buyer column gold / seller column cyan; each agreed term draws a handshake line connecting the columns; DealRoom's milestones are a bridge being plank-built across a gap as steps complete.

**FAMILY 4 — Court & Justice** (`CourtDocket`, `DisputeRoom`, `AppealRoom`, `SynodBench`, `FlagsCabinet`, `FlagDetail`)
- A “VIOLET TRIBUNAL”: justice lane goes full violet-glass; docket rows hang like court files on rods; DisputeRoom presents both parties' evidence as two facing counsel desks with a central evidence scale.
- B “THE BENCH”: one long monolithic bench; cases slide along it on rails; verdicts arrive as gavel-strike pulses (single shockwave ring per ruling); FlagsCabinet is a wall of labeled drawers that slide open.

**FAMILY 5 — Identity & Settings** (`MyPassport`, `HeraldPassport`, `ProfileEdit`, `SettingsPage`)
- A “PASSPORT PRESS”: passport as a physical booklet that flips open; each credential a stamped visa page; stamps rotate in with ink-spread edges.
- B “SIGNET DESK”: identity arranged on a leather desk — passport, signet ring, seal wax; settings are brass toggles with mechanical snap travel.

**FAMILY 6 — Realms** (`FoundRealm`, `RealmPage`, `RealmDashboard`, `RealmStudio`, `RealmRoster`, `RealmWidgets`, `RealmDisputes`)
- A “TERRITORY ATLAS”: each realm is a landmass on a dark atlas; borders etch themselves; members are settlement dots that twinkle in on join; RealmStudio is a cartographer's table with rulers and compass rows.
- B “BANNER HALL”: realms as hanging banners in a great hall; crest weaves itself thread-by-thread on load; roster scrolls on a parchment rail; disputes raise a small red pennant on the banner.

**FAMILY 7 — Oversight** (`SentinelConsole` + `w/` widgets)
- A “WATCHTOWER BEACON”: console dark red-accented; a rotating beacon cone sweeps the threat list; each flag ignites as the cone passes it.
- B “WARDEN'S TABLE”: a tactical table with threat tiles that physically depress when acknowledged; the seven `w/` widgets (MerkleRain, WardConstellation…) keep their logic, get reskinned into the chosen font + color system.

---

## PART 4 — What I need from you

1. **Phase 24:** pick A or B for each of the 6 screens.
2. **Bazar:** pick font (F1/F2), motion (M1/M2), color (C1/C2), and A/B for each of the 7 families.
3. **Watch button:** relabel to honest `SAVE FOR RE-CHECK` — or hide until Phase 27?
4. The three spec fixes (visibility `unlisted`, red-team gates file, watch label) — confirm and I land them with the design build.

Reply like: `A, B, A, A, B, A · F1 M1 C1 · families: A B A B A B A · watch: relabel · fixes: yes`
