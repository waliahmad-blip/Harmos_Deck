> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# BAZAR AFFILIATE — share-and-earn on the receipt loop

| | |
|---|---|
| Status | IN BUILD — the mechanism is designed here; every value is a founder slot (UNVERIFIED — founder decision, per slot) |
| Authority | the founder's order, 2026-11-08: anyone who shares a Bazar listing URL and whose link sells the item earns a commission — "do the math first, then the percentage" |
| Governs | share links, attribution, claims, payout |
| Ledger | §24 (Bazar), C12, C11, D93 M4; VALIDATOR-ECONOMICS §3 (the pool this pays from) |

---

## 1 · The chain — attribution as receipts

    share → click → order → settlement → claim → payout

Every hop is a receipt in the same append-only loop, anchored with everything
else. The share link is committed at generation:
H(affiliate_id || listing_id || salt). The link:
harmos.ai/b/:tenant/:listing?ref=:affiliate_id

WHAT THE CHAIN PROVES: the share happened, the click carried the ref, the
order settled, the claim is unique. WHAT IT DOES NOT PROVE: causation beyond
the attribution rule — attribution is DEFINED as last-touch within the
window (C11 honesty, applied). No other affiliate platform has
receipt-anchored attribution; this one gets it because attribution is an
event chain.

## 2 · The math

| Symbol | Meaning | Rule |
|---|---|---|
| P | settled price | paid, delivered, return window closed |
| f | platform fee rate on the transaction | founder slot — the tiered fee schedule's values, founder-confirmed |
| c | affiliate share OF the fee | founder slot |
| payout | P × f × c | — |

Constraints, binding:
- 0 < c < 1 — the net fee can never go negative.
- The commission splits HARMOS's fee. It is never added to the buyer's price
  and never taken from the merchant's margin beyond the fee already agreed.
- One claim per (affiliate, listing, order) — idempotent, the ASK §13 pattern.
- A return reverses the claim by a NEW receipt (the §23.2 supersedes pattern).
- Payout waits for settlement — claims on orders are provisional until the
  return window closes.
- No money moves before C12's shared rate store exists.

## 3 · The percentage — derivation, then the numbers

c = target effective take ÷ f.

Market bands (published 2026 figures, sourced at design time): physical
e-commerce 1–10% of sale (Amazon's published table runs 1–4.5% in most
categories; large retail 3–10%); digital products 15–50%; SaaS 20–30%
recurring; B2B 10–30% of first contract or flat bounty.

| Listing class | Target effective take | At illustrative f | c (share of fee) |
|---|---|---|---|
| Physical goods — build first | 3–6% of sale | 15% | 20–40% |
| Digital listings | 15–25% of sale | needs its own fee class | or flat bounty |
| B2B / Enterprise | flat bounty per settled contract | — | the SaaS/finance pattern |

ALL ILLUSTRATIVE. The effective take is the founder's call per listing
class; c follows from it by division. At f=15% and c=30%, a $100 settled
sale pays the affiliate $4.50 and HARMOS keeps $10.50 before the pool share
— competitive with the largest physical-goods programs on earth.

## 4 · Fraud rules — mechanism fixed, values founder slots

| Rule | State |
|---|---|
| Attribution window (last-touch) | UNVERIFIED — founder decision |
| Self-purchase (ban or allow) | UNVERIFIED — founder decision |
| Per-affiliate cap per period | UNVERIFIED — founder decision |
| Eligibility (invite / reputation / KYC-lite — receipts prove events, not humans) | UNVERIFIED — founder decision |
| Click-spam | mitigated structurally: claims pay on SETTLED orders only — clicks are free, sales are not |
| Return reversal | automatic — payout waits for settlement |

## 5 · Where it plugs in

- Affiliate claims settle from the same realized-revenue pool, on the same
  cadence, as VALIDATOR-ECONOMICS §3 — one pool, three earner classes:
  witnesses, affiliates, the platform.
- Per-tenant sub-tree roots (§24) keep each tenant's attribution slice
  private to the tenant; affiliates see their own claims only.
- The presenter routes every percentage question to the founders (§8) and
  describes the mechanism only.

## 6 · Acceptance tests

| Test | Pass |
|---|---|
| share receipt | link generation commits H(a‖l‖salt); anchored |
| attribution | order references the click; click references the share |
| idempotence | resubmitting the same order's claim returns the first claim |
| settlement gate | a claim before the return window closes is provisional; payout refused |
| return | reversal receipt issued; original claim never mutated |
| C12 gate | no claim accrues while quota is per-process |
| fee floor | platform net fee never negative at any c |

## 7 · What this design forbids

- No percentage on any surface until the founder sets it (C19).
- No surcharge to the buyer, ever.
- No claim without a settled order — the system never owes ahead of income.
- The receipt never claims causation beyond the attribution rule (C11).
- No AI fills a slot.

## 8 · Status

Corpus candidacy: proposed 28th knowledge file — the founder decides at
upload. Becomes canon as a dated D-entry when the slots are filled.