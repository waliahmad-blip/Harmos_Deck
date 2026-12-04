> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# QDECK-CONCLAVE — the triad and the machine court

| | |
|---|---|
| Status | IN BUILD — the design document for the Q-DECK conclave triad; the machinery exists in code, the design lands here (2026-11-08) |
| Authority | the founder's governance claim (resume: 5-agent conclave, three sovereign agents, 2-of-3 quorum, unconditional Aegis veto) + the cross-check finding that no document defines it |
| Machinery, measured | `services/conclave_service.py` 3,544 lines (P1 row) · `api/v1/conclave.py` mounted · `test_conclave_live.py` · the triad's Modelfiles: `Modelfile.harmos`, `Modelfile.aegis` · the noorix fleet and gateway |
| Ledger | §1 planes SYNOD/ORACLE/SENTINEL · D05 Class A/B · C9 · C13 · C16 |
| Open | the founder's five governance answers (§6) — no AI takes them |
| Canon | **harmos-system-prompt.md — tracked, 571 lines — already defines the triad** (CANON CORRECTION: the earlier claim that no document defined it was wrong): weights 45/32/23, AFFIRM / DISSENT / VETO recorded positions, AEGIS unconditional veto, the conclave as the SYNOD tri-agent council |
| Corpus | presenter corpus source — `load_audit.py` tier; cited by qa-bank-wali Q38 |

---

## 1 · The triad — who they are

| Agent | Name | Fleet reality (measured) | Role |
|---|---|---|---|
| The Engineer | **Harmos** | `Modelfile.harmos` + `harmos-system-prompt.md`; the platform's own name | the builder: proposes every act, drafts every seal, owns the build — ENGINEERING, weight 45% (canon) |
| The Intelligence | **Noorix** | the 12-model local fleet + the deployed gateway (OpenAI-compatible base) | the analyst: corroborates, challenges, routes — the mind that checks the hand — INTELLIGENCE, weight 32% (canon) |
| The Watcher | **Aegis** | `aegis:40b` (22 GB), `Modelfile.aegis` tracked (0c42b25), T3-LOCAL canon | the security eye: reviews every act against the contract, holds the veto — VIGILANCE, weight 23% (canon) |

The names are Class A cosmetic-symbolic (D05): load-bearing as identity, never
as security. The security comes from the signatures and the log.

### 1a · The Watcher's operational posture (binding)

Aegis runs T3-LOCAL: aegis:40b on Ollama, tools OFF, no RAG, and the WebUI
preset stays EMPTY — a preset replaces the Modelfile SYSTEM and would drop
the Watcher's whole contract (MODEL_PROMPTS). The Watcher never leaves the
machine, and nothing it reviews leaves with it. No reasoning toggle exists
on this Ollama (0.40.15); if a reasoning block appears, the window moves to
noorix-coder — the recorded fallback.

## 2 · What the conclave is for

The Q-DECK is the zero-trust execution verification gateway: every tool call
an agent makes is reviewed by the conclave before it seals. The triad is the
review bench made legible:

1. an agent requests an act;
2. **Harmos** (the Engineer) formulates it;
3. **Noorix** (the Intelligence) corroborates or challenges it;
4. **Aegis** (the Watcher) checks it against the contract — with veto;
5. agreement seals the act: ML-DSA-87 signature, receipt, day tree, checkpoint,
   Bitcoin anchor (the receipt loop of §0).

### 2z · Scope - the conclave is one pillar, not the product

HARMOS is the receipt system for the machine economy - FOUR scopes, never
AI-agent-only: (1) agent acts (the Q-DECK's own); (2) physical goods and the
global supply chain - the patent-pending cargo binding; (3) marketplace
verification - any B2B/B2C/C2C platform via Bazar (ledger §24); (4) AI
answers graded via ASK (ledger §23). The conclave seals agent acts; the same
receipt loop carries cargo, marketplace and ASK receipts. Every "what is
HARMOS" answer carries all four.

### 2a · The two-tier review — the core loop's Check stage

The core loop is Act → Review → Seal → Verify — "Do it. Check it. Lock it.
Prove it." (ledger §0). The conclave owns the Review stage, in two tiers:

| Tier | Machinery | Class |
|---|---|---|
| 1 · scoring | ORACLE — the Safety Check — scores every act | milliseconds, every act |
| 2 · escalation | major decisions escalate to the board — SYNOD, the Review Board, where the triad deliberates | board, major acts |

Minor acts pass on the score; major acts meet the full conclave. The
two-tier shape is the resume's claim; the wiring is Q4's measurement.

NOTE: ORACLE carries two canon descriptions — ledger §1 "The Safety Check";
the system prompt "Perception — semantic intelligence and tier risk routing".
Both recorded; neither is amended here; a future session reconciles them.

### 2b · The plane mapping — where the conclave lives

| Plane | Ledger role (§1) | In the conclave |
|---|---|---|
| SYNOD | The Review Board | the deliberation bench — the 2-of-3 + veto itself |
| ORACLE | The Safety Check | tier-1 millisecond scoring (2a) |
| SENTINEL | The Automatic Safety Guard | the breaker: halt, alarm, trip |
| MACHINA | Agent Banking & Identity | who the agents are — identity, accounts, the DID method (F29) |
| CONDUIT | The Private Network | how the parts talk — in-process WS today |
| CORE / CHRONICLE | Fingerprint / Permanent Record | where the seal lands — the receipt loop |
| VERDICT | Dispute Resolution | where a conclave decision is challenged (§4b) |

The conclave is the productisation of the SYNOD/ORACLE/SENTINEL machinery —
named agents over existing planes, no new plane.

### 2c · Independence — C13 binds the bench

Corroboration is worthless if the corroborator shares a blob with the
proposer. C13 applies inside the triad: Noorix's internal reviews never
route a same-blob pair (noorix-coder and noorix-challenger are one blob,
measured), and the conclave's agents are independent models or the review
is self-review. Independence is the bench's defining property — the same
argument as E13's second verifier, applied to every act.

### 2d · Multi-tenant exposure — the Q-DECK as product

Exposed as a multi-tenant service: zero-trust API governance, metering and
billing, compliance audit (resume). Tenant isolation follows §24 — one log,
per-tenant namespace, per-tenant sub-tree roots — and C12 blocks paid tenants
until quota leaves process memory. The Q-DECK is the BAZAR-API surface for
agent verification.

### 2e · The validator pool — sovereigns govern, validators settle

The canon reconciles the "five-agent" confusion itself: the blueprint speaks
of a 5-validator Light/Full/Supreme pool for settlement rewards; the deck
presents the three-sovereign quorum. The sovereigns govern; the validator
pool settles and earns (paid from the settlement pool). Two different
structures — the resume's "5-agent conclave" conflated them, and the canon's
own reconciliation governs every answer. (Largely answers Q2; founder
confirm.)

## 3 · The quorum rule

**2-of-3 among the sovereign agents, with the Watcher's veto binding.** (canon: "AEGIS holds unconditional veto on unsafe acts… existential decisions require a 2-of-3 conclave with recorded positions — AFFIRM / DISSENT / VETO — and every conclave outcome is sealed into the ledger.")

What this means, precisely:

- two agreeing agents seal an act — the quorum;
- the third's disagreement is recorded in the receipt — the dissent is part
  of the record, not an obstacle to it;
- **an Aegis veto overrides any 2-of-3** — the Watcher can refuse alone, and
  the refusal is final: no act seals against a security finding.

**UNVERIFIED — founder decision (§6 Q1):** whether the unconditional veto
is confirmed as built in `conclave_service.py` today, or is the design target
with the implemented quorum as plain 2-of-3. The resume claims it; the code
is unmeasured against the claim. Until measured or confirmed, the presenter
says "designed with an unconditional veto" — never "has".

### 3a · Fail-closed — the quorum's failure rule

No quorum, no seal. If the conclave cannot reach 2-of-3 — agents down,
gateway unreachable — the act does not seal; it queues or fails visibly,
never silently. The one open policy: Aegis unavailable. Does the Watcher's
absence block sealing (fail-closed, veto-by-absence) or permit 2-of-3
without the veto (availability)? Founder decision — Q5 (§6). Until answered,
the presenter says "fail-closed" — the project doctrine.

## 4 · On the frontend — the Q-DECK rendering

The Q-DECK deck (REALM-adjacent, gate 1 of the four) renders the conclave
beside the acts it sealed:

| Element | Renders |
|---|---|
| the act stream | every sealed act with its receipt id and verdict line |
| the triad | Harmos · Noorix · Aegis beside each act, with each agent's position |
| the veto | an Aegis refusal renders as a blocked act — visible, final, never buried |
| the dissent | the third agent's disagreement renders in the receipt, not hidden |
| the receipt link | from any act to `/verify/:id` — gate 4, the world's door |

**UNVERIFIED — founder decision (§6 Q3):** whether the three names render on
the deck UI as governors today, or this section is the design for a build
not yet wired.

### 4b · Dispute — a conclave verdict is not final

A sealed refusal or veto is disputable like any verdict: the VERDICT plane
carries it — dispute, re-grade, new receipt with `supersedes`, original
never mutated (§23.2 pattern). The machine court has its own appeal path,
and the appeal is itself a receipt.

## 5 · Why a machine court

The four laws (ledger §2) name the symmetry; the conclave operationalises
them. L1 conservation — the sealed act records value in and out with the
fees; L2 observer-invariance — any stranger re-derives the verdict
(WIRE_FORMAT §9); L3 least action — lying pays less than honesty, and the
conclave's recorded dissent is part of that; L4 entropy priced — observation
is metered. The triad is the machine court a receipts system needs: an act
that was never reviewed by a second mind is an act nobody can trust, and the
receipt makes the review itself verifiable.

## 6 · The founder's five answers — OPEN SLOTS

| # | Question | State |
|---|---|---|
| Q1 | Is the unconditional Aegis veto confirmed as built (measure `conclave_service.py`), or design target? | **UNVERIFIED — canon describes the veto; the implementation is unmeasured — founder decision, or one measured run** |
| Q2 | The resume says a 5-agent conclave with three sovereign agents — who are the other two (SYNOD board members? ORACLE? SENTINEL?) | **UNVERIFIED — founder decision** |
| Q3 | Do the three names render on the deck UI today, or is §4 the design for an unbuilt rendering? | **UNVERIFIED — founder decision** |
| Q4 | Is the conclave wired to actual tool calls today (CURRENT) or designed (IN BUILD)? `test_conclave_live.py` exists — does it pass from a bare shell? | **UNVERIFIED — founder decision, or one measured suite run** |
| Q5 | Aegis unavailable: fail-closed (veto-by-absence) or 2-of-3 without the veto (availability)? | **UNVERIFIED — founder decision** |

Q4 has a measurement path: a bare-shell run of the conclave tests would
convert the slot to CURRENT or IN BUILD with evidence, no founder decision
needed. It has not been run this session.

## 7 · What this document is not

- Not a security claim: the triad's security is the signatures and the log,
  never the names (D05, C20).
- Not the conclave's implementation: the code exists (`conclave_service.py`,
  3,544 lines) and this document does not touch it.
- Not permission for a new feature file while P0 rows are open (C16) — this
  is a design document in `docs/collab/`, not a feature.
- Not a substitute for E13: the conclave is machine review of acts; "anyone
  can verify" still requires the second independent verifier (§25, D101).
  The bench reviews; the world verifies; both are needed.