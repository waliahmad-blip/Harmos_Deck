> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# VALIDATOR ECONOMICS — how witnesses earn, after the retirement

| | |
|---|---|
| Status | IN BUILD — the mechanism is designed here; every value is a founder slot (UNVERIFIED — founder decision, per slot) |
| Authority | the founder's retirement order of 2026-11-08 removed the 70/20/10 revenue split — the only earning mechanism the old blueprint defined — and ordered the earning design rebuilt. This is that design |
| Governs | the settlement pool, witness claims, payout discipline, eligibility |
| Ledger | §26 (witness quorum, D94), C9, C19, D89, D93 M4 |
| Bound into | MODEL_PROMPTS (both AI blocks), VOICE_PRESENTER §8, Modelfile.harmos law 3 |

---

## 1 · What was retired, what survives

RETIRED (founder order, 2026-11-08): the 70/20/10 split — validator pool
percentage, Cardinal Owner Fund, treasury percentage — and with it the old
distribution rule (accuracy tier, stake tier, geography bonus, proposer
bonus). Never described again on any surface, even as history; the question
routes to the founders.

SURVIVES (canon, untouched by the retirement):
- the tiered fee schedule — transaction tax by deal class (design, undeployed)
- the bankruptcy-proof law, as a principle: payouts come only from revenue
  that arrived; zero revenue, zero payout; the system never owes more than
  it holds
- C9: a witness is an independent OPERATOR; operator-run servers are
  replicas and never witnesses
- §26: ML-DSA-44 cosigns over (epoch_day, tree_size, checkpoint_root,
  prev_root); gossip between operators
- the consumer revenue lines: CUSTODIAN escrow, HERALD subscription,
  AGORA / BAZAR-API trust fees

## 2 · Revenue sources (existing design; nothing invented)

| Source | Basis | State |
|---|---|---|
| Per-act transaction fees | the tiered fee schedule | design; tier values — UNVERIFIED — founder confirms they survive |
| Escrow fees | CUSTODIAN (demo rails; licensed partner in production) | design |
| Subscriptions | HERALD trust passport | design |
| B2B API fees | BAZAR-API (§24; C12 blocks paid tenants until quota leaves process memory) | design |
| ASK verdict fees | M2 relay is user-keyed: zero platform revenue today | any platform fee — UNVERIFIED — founder decision |

## 3 · The mechanism — pool, claims, payout

1. REALIZED REVENUE ONLY. Every source flows into ONE settlement pool as it
   is actually received. No accrual, no promises, no obligations ahead of
   income — the bankruptcy-proof law, carried.
2. THE POOL'S SHARE. What fraction of gross revenue enters the pool is the
   founder's — the slot that replaces the retired 70%. UNVERIFIED — founder
   decision. Until set, no percentage exists on any surface (C19).
3. CLAIMS ARE RECEIPTS. A witness earns a claim by cosigning a checkpoint
   (§26's tuple, ML-DSA-44) and by verifiable gossip participation. Claims
   are recorded in the same append-only discipline as everything else — a
   witness's earnings are themselves auditable.
4. ELIGIBILITY IS C9. Only registered independent OPERATORS accrue claims.
   Operator-run replicas (the backup laptop, the $3.50 VPS) accrue nothing
   — they are mirrors. The witness registry (k-of-n, §26) is the gate.
5. PAYOUT CADENCE. Claims settle from the pool's realized balance on a
   published schedule — UNVERIFIED — founder decision (per epoch day is the
   natural fit).
6. DISTRIBUTION WEIGHTS. What replaces the retired accuracy/stake/geography/
   proposer rule — UNVERIFIED — founder decision. This design's default is
   flat per-claim: simplest, hardest to game, honest until set otherwise.
7. NO CUSTODY. Witnesses witness; they never hold customer funds. Escrow is
   CUSTODIAN's with a licensed partner. Validator earnings carry no
   counterparty risk to any user.
8. NO STAKE REQUIREMENT. Whether witnesses stake anything — UNVERIFIED —
   founder decision. The old staking language died with the split; this
   design earns from witnessing, not from capital.

## 4 · Independence economics — why the design holds

The tawātur threshold (D93 M4; PARAMETERS §5) binds witnesses as it binds
verifiers: k > log(V/C)/log(1/p). The economic requirement this design
fixes: honesty must out-earn collusion — k honest witnesses' expected
income must exceed any offer the pool makes plausible to fewer. Two levers,
both the founder's: the pool share and k. The check is arithmetic on the
founder's numbers once they exist; the design fails if it cannot be run.

## 5 · The old five-validator pool — superseded

The blueprint's 5-validator Light/Full/Supreme settlement pool is
superseded by §26's k-of-n independent OPERATORS. Tiering, if any survives,
is a founder slot. Sovereigns govern; witnesses witness and earn; the
conclave seals acts; the receipt loop carries all of it.

## 6 · The founder's open slots

| Slot | Gates |
|---|---|
| Pool share of gross revenue | the number replacing the retired 70% |
| Distribution weights | flat-per-claim (default) or a weighted rule |
| Payout cadence | per epoch day natural; the founder sets it |
| Minimum witness count | ties to tawātur k, PARAMETERS §5 |
| Fee-tier values | whether the tiered schedule's numbers survive |
| Witness staking | none (default) or a founder rule |
| ASK platform fee | zero today; any fee is the founder's |

## 7 · What this design forbids

- No percentage on any surface until the founder sets it (C19).
- No operator-run server accruing anything (C9).
- No payout ahead of revenue; no fixed obligations.
- The retired split never re-described, even as history.
- No AI — including this one — filling a slot.

## 8 · Acceptance tests — what makes this real

| Test | Pass |
|---|---|
| witness registry | one registration record per operator; replicas rejected |
| claim accrual | a cosigned checkpoint accrues a claim; a missed cosign accrues none |
| C9 enforcement | a replica's cosign or claim attempt fails |
| payout math | payout ≤ realized pool balance, always; zero revenue → zero payout |
| tawātur check | the founder's constants satisfy k > log(V/C)/log(1/p) and honest-out-earns-collusion |
| retired-split absence | repo-wide grep returns only retirement notes. KNOWN EXCEPTION: the parked engine services/fee_engine.py still names the retired split; recorded in docs/DECISIONS/VALIDATOR-ECONOMICS-FEE-SPLIT.md |

## 9 · Where this lives

Corpus candidacy: proposed 27th knowledge file — the founder decides at
upload. Pointers bound: MODEL_PROMPTS (both AI blocks), VOICE_PRESENTER §8,
Modelfile.harmos law 3. The design becomes canon as a dated D-entry when the
founder fills the slots — his hand, as always.