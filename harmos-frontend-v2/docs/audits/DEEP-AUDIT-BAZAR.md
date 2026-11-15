> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS BAZAR — DEEP AUDIT · 2026-10-15

Scope: the entire Bazar plane after Drop 4 — backend (12 service modules,
44 registry routes, engine, migrations 0001–0003), seams (OTP, uploads,
telemetry, notifications), and frontend (deck + the 26 Bazar screens).
Method: static sweep of every bazar file for unwired/placeholder paths,
registry-vs-router drift check, plus THREE live e2e suites against a real
SQLite DB with a stubbed ollama over a real socket (56 checks total).

## VERDICT: backend is whole; the missing half is the frontend (Drop 5) —
plus one route the registry never gave the flags plane

## BUG FOUND BY THIS AUDIT (and already fixed — package v2)

**Appeal-overturn flags never fired.** `bazar_flags.py` looked up the
original ruling with `s.get(BazarDisputeRulingModel, appeal_of)` — but
the table's PK is an autoincrement int; `ruling_id` is a separate unique
string column. The lookup always missed, and the code path was
deliberately silent on a miss. Found by the appeal e2e (9 checks),
fixed to a `WHERE ruling_id =` select, re-verified 9/9, then the full
suite re-run 47/47 with zero regressions. **The v1 package you were
given first contains this bug — use v2 (link in chat).**

## BACKEND COMPLETENESS (every plane, checked)

| Plane | State | Evidence |
|---|---|---|
| Auth (OTP, sessions) | ✅ whole | dev-echo in development, WhatsApp sender armed for Key Day |
| Heralds / Verdict | ✅ whole | STARTING_VERDICT=50, chain-derived, moderation-proof |
| Listings + photos | ✅ whole | R2 presigner coded, env-gated for Key Day |
| Deals (13 routes) | ✅ whole | state machine + merkle chain + sweeps via engine |
| Court (3 tiers) | ✅ whole (Drop 4) | Tier-1 rules, Tier-2 live jury, Tier-3 fog on record |
| Synod (Drop 4) | ✅ whole | 8 wards, quorum 5, deadlock→fog, transcript hash; 15/15 units |
| Flags (Drop 4) | ✅ whole | dedupe merge, severity ladder, 7 actions, observe hooks; 56/56 e2e |
| Appeals | ✅ whole | fresh draw, overturn flag fires (fixed this audit) |
| Reputation / vouch | ✅ whole | 55+ gate, stake arithmetic |
| Realms / console | ✅ whole | fee flip armed-disabled, dashboard aggregates |
| Sentinel | ✅ whole (Drop 4) | ward-health live, hammer routed — but see G1 |
| Engine | ✅ whole | running on your box, failure_count 0 |
| Migrations | ✅ 0003 staged | additive flags table, backup-first README |
| Registry drift | ✅ 44/44 | mounted 48 (44 + 4 seam), drift-free |

## GAPS (honest, ordered by when they bite)

**G1 — the flags plane has no LIST route (the one real miss).**
Registry is 44 routes and frozen; its only flag route is
`POST /sentinel/moderation/{flag_id}/action`. The service can list,
read, and stat flags — but no GET route exposes it. Drop 5's p23
console can act on a flag it cannot see. Fix: additive 45th route
`GET /v1/bazar/sentinel/flags` (+ `GET .../flags/{id}`), registry and
router grow together so drift stays zero. Service code already exists.

**G2 — two realm-owner member actions still 409 by design.**
`set_role` → `role_change_unwired`, `verify_note` → `verify_note_unwired`
(bazar.py member_action). `set_role` is trivially wireable (the role
column exists). `verify_note` needs storage — a `verify_note` column on
`bazar_realm_members`, i.e. migration 0004. Bundle both with Drop 5.

**G3 — no notification dispatcher (launch-critical, post-Key-Day).**
Prefs are stored, the OTP sender exists — but nothing sends a WhatsApp
message when a deal moves (paid, shipped, delivered, disputed, ruled).
A market where the buyer isn't told the seller shipped is a market that
bleeds disputes. Recommend Drop 6: a small dispatcher on the deal-event
chain writer, honoring prefs, reusing the WhatsApp client from Key Day.

**G4 — telemetry is logs only.** Honest by design ("funnel" log lines);
fine for pilot. A durable sink is a scale problem, not a launch problem.

**G5/G6 — uploads + OTP are env-gated for Key Day** (R2_* ×5,
WHATSAPP_* ×4). Coded, tested in dev mode, waiting on keys. Planned.

**G7 — `reinstate_herald` / `remove_member` / `note` are service-only.**
p23's schema admits exactly `dismiss | suspend_herald | remove_listing |
suspend_realm`. A suspended herald currently has no API way back —
one-line service call by ops, or extend the schema Literal in Drop 5
(additive, safe). Recommend extending in Drop 5.

**G8 — two stale docstrings** in bazar.py (lines ~104/~1424) still say
"until the Synod wires in (Drop 4)". Cosmetic; sweep in Drop 5.

**G9 — parked canon fix:** the live prompt still says "Verdict 60",
code says 50. The sed is in DROP-3-README §5. Still waiting on your word.

## FRONTEND — everything that does not exist yet (Drop 5 territory)

**F1 — all 26 Bazar screens.** Zero bazar files exist in the deck today.
Trader surfaces (m00–m15): splash/funnel, OTP onboarding, passport,
listing create/browse/detail, deal room, sealed chat, payment proof,
shipment tracker, digital delivery, dispute room, appeal room, receipts,
prefs. Owner console (o16–o25): dashboard, members, listings, disputes,
treasury projection, rules/branding, fee flip, widgets, telemetry,
settings. Platform sentinel (p22–p25): realm board, treasury river,
ward-health constellation, moderation queue.

**F2 — api.ts has no bazar section.** Additive-only per the freeze;
Drop 5 appends ~45 typed calls.

**F3 — animations/graphics to design (none exist):**
- **The Weighing** for the court room — ruling reveal, ward votes
  landing one by one (the deck's Verdict module already proves the idiom)
- **Ward constellation** for p25 — 8 seats, live health color per seat,
  uplink pulse (circuit-board idiom from phase 9's Oracle)
- **Chain river** for the deal timeline — reuse Explorer's ledger-river
  component shape, fed by deal events
- **Verdict badge** render for the widget route (compact + full)
- Dropzones for proof/photos, sealed-leaf tick animations on state moves

**F4 — stale chip:** "Explain 70 / 20 / 10" in HarmosAgent.svelte still
references the old split copy — parked from an earlier phase, sweep in
Drop 5.

## NOT TESTED HERE (needs your machine, after apply)

- Live ollama deliberation: real per-ward latency, VRAM behavior across
  8 sequential seats, real ballot quality on a real dispute
- cloudflared behavior on long dispute requests (sequential jury =
  tens of seconds inside the HTTP call)
- Appeal flow end-to-end on the live box (sandbox e2e only: 9/9)

## RECOMMENDED ORDER

1. Apply Drop 4 (package v2 — the audit fixed one bug in v1).
2. Verify: drift-free 44/44, ward-health live card, `ollama list` vs
   the 8 ward seats, then open + rule a real dispute.
3. Drop 5: 26 screens + api.ts section + the 45th route (flags list) +
   set_role/verify_note wiring (migration 0004) + docstring sweep +
   the G7 schema extension + the stale chip.
4. Key Day: WhatsApp + R2 keys → env → restart → push on your word.
5. Drop 6: notification dispatcher (G3) once WhatsApp is live.
