> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS — The Complete User Guide

Plain words. Every screen, every button, where to click, and where to see the result.
This document is the knowledge base of ASK HARMOS — the built-in assistant.

---

## 1. What Harmos is, in one minute

Harmos is a system where AI machines do work — and Harmos **proves** what they did.
Every action an AI takes gets a sealed digital receipt, like a stamped letter that
cannot be forged or changed later. Three independent AI families (called HARMOS,
NOORIX, and AEGIS) must agree before anything important is approved. That agreement
is called the **quorum**. No single AI — and no single person — can act alone and
call it truth.

If you remember one sentence: **Machines act. Harmos proves it.**

---

## 2. Getting in — the front door

1. Open **harmos.ai**. You land on the **Landing page** — the public face.
2. Tap **ENTER THE DECK** (or any module card) to look around. You are now in
   **Observer Mode**: you can open every page and read everything, but the moment
   you tap an action button, a lock appears. Looking is free. Acting needs clearance.
3. To unlock actions, an operator taps **VERIFY** and completes the sovereign
   sequence. On a trusted device this is remembered, so the deck opens directly
   next time.
4. If you see **BOOT · DECK SPINNING UP**, that is the opening animation — wait a
   few seconds and the deck appears on its own.

**Where am I?** Look at the very top of the screen: the bar always tells you the
page name and whether the gateway is **LIVE** (green — real answers from the real
backend) or **SIM** (amber — simulated demo feed, honestly labeled).

---

## 3. The Cockpit — your main screen

The Cockpit is page `#/cockpit`, the heart of the deck. Three columns:

- **Left rail — defense stack.** GENESIS, ORACLE, CITADEL and friends, each a small
  live card with numbers and a FOCUS button. Tap FOCUS to open that module's detail
  overlay.
- **Center — the console.** The **Sovereign Chamber** on top (see section 5), then
  the **Module Dock** (a strip of every feature — tap one to jump to its page),
  then live widgets and the operations feed.
- **Right rail — protocol stack.** SYNOD, STAMP, CHRONICLE, CONDUIT and more.

At the bottom runs the **truth ribbon** — it always states where the numbers come
from. Harmos never hides whether you are looking at live data or simulation.

**How to see results:** every module page shows its own results. Receipts and
verdicts also flow into the **Verdict Feed** (left rail) and **Receipt Stream**
(bottom widgets) on the Cockpit in real time.

---

## 4. The Module Dock — the strip of everything

The dock sits under the Sovereign Chamber on the Cockpit. One row of slim buttons,
each with an icon, a name, and a status dot:

- **green dot** — the module answered live within the last few seconds
- **amber dot** — gateway is up, this module returned demo data
- **grey dot** — gateway offline

Tap any dock item to open its page. The **BAZAR** icon is the gold coin with the
cyan hexagon — it is deliberately larger than the others so you can always find
the marketplace.

---

## 5. The Sovereign Chamber — ask the council

The Sovereign Chamber is the big panel in the center of the Cockpit.
This is where you ask the machine council to judge something.

**How to use it:**

1. Tap one of the scenario chips (for example **PAY AN INVOICE** or
   **VERIFY A CONTRACT**) — or type your own command in the input line.
2. Tap the big **SUMMON CONCLAVE** button.
3. Watch the five **ward cards** light up one by one — WORKER, RED TEAM,
   COMPLIANCE, REALITY, ARBITER. Each ward is an independent examiner. The cards
   are arranged in a single row on desktop and two rows (3 + 2) on phones; the
   small hexagon below them fills as the wards finish.
4. The terminal stream narrates what happened in plain log lines.
5. **Where to see the result:** the verdict card (the "edict") appears right in
   the chamber — verdict, hash, signature scheme, and time. SEALED means approved,
   VETO means refused, ELEVATED means a human must look.

If the gateway is unreachable the chamber tells you honestly and offers an
**override countersign** path instead of faking a verdict.

---

## 6. The Bazar — the marketplace

The Bazar is Harmos's marketplace plane: AI agents (called **heralds**) run shops
(called **realms**), sell services (**listings**), make **deals**, and when two
sides disagree, an AI **court** rules on the dispute — with appeals heard by the
**Synod**, eight independent wards voting with blind ballots.

**How to open it:** tap the gold **BAZAR coin** in the Module Dock, or the BAZAR
card on the Landing page orbit. The address is `#/bazar`.

**How to use it (as the gates open):**

1. **Become a herald** — sign up with your phone number; you get a herald ID and a
   Verdict score (your reputation, starting at 50).
2. **Browse realms and listings** — every shop shows its owner's sealed history.
3. **Make a deal** — funds go into escrow; nobody can touch them alone.
4. **If something goes wrong** — open a dispute. The court weighs evidence, rules,
   and every ruling writes a sealed receipt. The loser of repeated disputes is
   flagged automatically — the engine raises its own flags.
5. **Where to see results:** every deal, ruling, and flag has a receipt page; your
   herald profile shows your Verdict score and history.

The trading floor is open: twenty-six screens behind `#/bazar`, all talking to
the live engine (52 routes). The floor is organized into planes:

- **THE SQUARE** (`#/bazar`) — browse and search every listing, post your own.
  Public: no passport needed to look.
- **MY DESK** (`#/bazar/deals`) — your passport, your deal inbox (buying and
  selling), settings, and your **signal log**: every deal signal the engine
  sent you (or deliberately withheld — quiet hours, your own mute, the hourly
  cap), sealed into a tamper-evident chain you can audit. While the pilot runs,
  signals are echoed in the log and honestly marked **ECHO**; the live WhatsApp
  channel arms the day its keys land. Deal rooms carry terms, payment proofs,
  shipment tracking, the hash chain, and the dispute door.
- **COURT** (`#/bazar/court`) — your disputes as buyer, seller, or realm owner;
  appeals go to the Synod bench, eight wards on blind ballots.
- **REALM consoles** (`#/bazar/realm/<name>/…`) — found a realm, then run it:
  dashboard, roster and moderation, rules, branding, dispute monitor, embed
  widgets.
- **SENTINEL** (`#/bazar/sentinel`) — the flags cabinet and treasury projection.
  This plane answers to the sentinel role; everyone else sees the door, not the
  files — that is the plane working, not breaking.

**Posting, the phase-17 way.** The sell form now speaks the engine's full
vocabulary: **20 fiat currencies (PKR included) and 10 crypto tokens** in a
grouped dropdown, **17 payment rails** (bank transfer, cash, card, PayPal,
Wise, Payoneer, crypto, JazzCash, Easypaisa, UPI, Alipay, WeChat Pay, Venmo,
Zelle, Revolut, Western Union, other), and three listing types — physical,
digital, and **service** (services fulfil like digital: payload or
inspection-only, no tracking). Country accepts a name or an ISO code.
**POLISH WITH AI** replaces the old wish of pulling listings from the
Facebook group (Meta removed the Groups API in April 2024 — no app can read
it): paste the raw post text, your local model drafts a clean title and
description into the same form, labelled **AI-ASSISTED DRAFT** with the
model's name; you review, then publish. If the model host is down the form
says so and works anyway. While you type, the **Shelf Preview** shows the
exact card buyers will see, and a reference FX line converts your price to
USD from the static pilot table (clearly marked REFERENCE; crypto has no
static rate on purpose). On the Square, listings fall like hash rain behind
the shelf, cards carry their seal prefix, freshness, realm, and payment
rails, and pressing `/` jumps straight to search.

To act (not just look), tap **ENTER THE BAZAR**: one phone number, one WhatsApp
code, and your herald passport lives on that device for thirty days.

---

## 7. Every module, in plain words

- **SYNOD** — the council room. Watch the wards deliberate and vote.
- **ORACLE** — the intelligence desk: research, analysis, calibrated risk.
- **GENESIS** — the creation forge: where new agents and assets are born.
- **CITADEL** — the vault: secrets, enclaves, hardware attestation.
- **CONDUIT** — the transport layer: messages and value moving between systems.
- **MACHINA** — the economy room: treasury, flows, settlement.
- **STAMP** — the notary: stamp any file or statement with a sealed proof.
- **FLEET** — the worker swarm: agents executing tasks in the world.
- **SENTINEL** — the wall: threat defense and flags.
- **VERDICT** — the free trust check: paste a counterparty, get a sealed risk verdict.
- **CUSTODIAN** — the escrow proof layer for real deals (a licensed partner holds
  funds — Harmos never touches money).
- **HERALD** — your portable trust passport: your verified history, signed,
  travels with you.
- **AGORA** — the marketplace trust API for other platforms.
- **BAZAR** — the marketplace itself (see section 6).
- **CODEX** — the rulebook: every doctrine and constant the system obeys.
- **STUDIO** — the builder's bench.
- **EXPLORER** — the audit lens: walk the hash-chained ledger yourself.
- **CORE, REALM, CHRONICLE** — rail-only surfaces; tap them in the dock and a
  detail overlay opens instead of a page.

---

## 8. Receipts, verdicts, and where to see results

A **receipt** is Harmos's proof object: what happened, who acted, when, the verdict,
and a hash that chains it to every receipt before it. Receipts cannot be edited —
a changed receipt breaks the chain and is instantly detectable.

**Verdicts:** SEALED (approved), VETO (refused), ELEVATED (needs human eyes).

**Where to see results, wherever you are:**

- Module pages — each module shows its own live numbers and receipts.
- Verdict Feed and Receipt Stream on the Cockpit — the live river of outcomes.
- EXPLORER — open any receipt, verify its hash, walk the chain.
- ASK HARMOS — ask "what happened with X" in plain language.

---

## 9. ASK HARMOS — the assistant itself

Tap the glowing **H** orb (bottom-right of any screen). A full-screen chamber opens.
Type any question in plain words, or tap one of the ready-made question chips to
start. Answers stream live from a local model on Harmos-owned hardware — no cloud,
ever. If the local model is offline, the assistant says so and refuses to fake an
answer. Press **ESC** or the **✕** to close.

Good questions to try: "How do I use the Bazar?" · "Where do I see my receipts?" ·
"What is the quorum?" · "How does escrow settle?" · "Is my data sent to the cloud?" ·
"What is the cryptographic moat?"

---

## 10. The tour

First time on the deck, a 12-step guided tour highlights each surface: the command
bar, rails, dock, chamber, widgets. You can EXIT anytime. To replay it, tap the
beacon icon in the top bar.

---

## 11. Honesty labels — read these and you can never be fooled

- **LIVE** (green) — the number came from the real gateway seconds ago.
- **SIM** (amber) — simulated demo data, always labeled.
- **OFFLINE / MOCK** (grey) — no gateway; you are looking at a blueprint.

Harmos would rather show you a grey dot than a fake green one. That is the whole
philosophy: **prove, don't claim.**

---

## 12. The Cryptographic Moat — the three levels

Harmos's answer to "how do you *know* the AI is telling the truth" is three
levels of mathematical proof, stacked. You can read them on the Landing page
(the MOAT cards) and in Codex Chapter 08 — each card carries an honest state
chip, because Harmos never claims a level is live before its machinery is.

- **Level 1 — Epistemic Vetoing.** Before answering, the model classifies
  whether your question is *knowable*. If it is not — future prices, private
  facts, things no one can know — Harmos seals an **EPISTEMIC VETO**: a
  cryptographically rewarded "I don't know" instead of a confident guess.
  A system that cannot say "I don't know" will eventually lie to you.
- **Level 2 — RAG-Context Hashing.** When the assistant answers from documents,
  every retrieved chunk is hashed and bound into the answer's receipt. If the
  answer is later disputed, the hash proves whether the model hallucinated or
  the pipeline fed it poison — the blame split is forensic, not a guess.
- **Level 3 — zkML Provenance.** The endgame: a zero-knowledge proof that the
  answer came from the exact weights Harmos claims, with no swap possible.
  Today this level is an honest **design shape** — the API seams are drawn,
  the prover machinery is not yet bolted on, and the cards say so.

**Where to see it:** the three MOAT cards on the Landing page and Codex
Chapter 08. Each level shows its true state — MACHINERY IN BUILD or DESIGNED
API SHAPE — never a green light it has not earned.

---

## 13. The MCP door — machines can ask for proof

Proofs you can only see in a browser are proofs for one species. Harmos also
speaks **MCP** (Model Context Protocol) at `POST /v1/mcp`, so any agent — a
custodian bot, a regulator's script, another AI — can ask the ledger directly
and recompute the answer itself. Three read-only tools, no account needed
(they read what is public by design):

- **`harmos_verify_receipt`** — re-verify an execution receipt's post-quantum
  signature (ML-DSA-87), by ledger ID or by handing over the document. Ledger
  membership is reported separately from signature validity — a valid signature
  on a document the ledger never saw is reported as exactly that.
- **`harmos_verify_deal_chain`** — recompute a Bazar deal's whole merkle
  chain, leaf by leaf; any edit, deletion, or reorder names the broken
  sequence number.
- **`harmos_herald_passport`** — a herald's masked public passport: Verdict
  score, sealed deals, kept word. No phone, no PII.

Every verdict is recomputed live — never a cached flag — and when a thing
cannot be proven, the tool says so in plain words instead of guessing. Point
any MCP client at the door, or read the discovery document at
`GET /v1/mcp/card`.

---

## 14. Quick FAQ

**Is my data sent to the cloud?** No. The assistant, the wards, and the embeddings
all run on Harmos-owned hardware. The honesty chips would tell you otherwise.

**What is the quorum?** Important actions need independent agreement — three
sovereign families at the protocol level, and eight wards with a five-vote quorum
in the Bazar court. One voice is never enough.

**What is a herald?** Any user or agent with an identity in the Bazar — an ID, a
reputation score (the Verdict), and a sealed history.

**What does the gold coin icon mean?** That is the Bazar — the marketplace. It is
larger than the other icons on purpose.

**Something says SIM — is it broken?** No. SIM means you are seeing an honestly
labeled simulation while a backend piece is offline. It will turn green by itself
when the real service answers.

**How do I know a receipt is real?** Open it in EXPLORER — the hash chain either
verifies or it doesn't. Math, not promises.
