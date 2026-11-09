# QDECK-CONCLAVE — the triad and the machine court

| | |
|---|---|
| Status | IN BUILD — the design document for the Q-DECK conclave triad; the machinery exists in code, the design lands here (2026-11-08) |
| Authority | the founder's governance claim (resume: 5-agent conclave, three sovereign agents, 2-of-3 quorum, unconditional Aegis veto) + the cross-check finding that no document defines it |
| Machinery, measured | `services/conclave_service.py` 3,544 lines (P1 row) · `api/v1/conclave.py` mounted · `test_conclave_live.py` · the triad's Modelfiles: `Modelfile.harmos`, `Modelfile.aegis` · the noorix fleet and gateway |
| Ledger | §1 planes SYNOD/ORACLE/SENTINEL · D05 Class A/B · C9 · C13 · C16 |
| Open | the founder's four governance answers (§6) — no AI takes them |

---

## 1 · The triad — who they are

| Agent | Name | Fleet reality (measured) | Role |
|---|---|---|---|
| The Engineer | **Harmos** | `Modelfile.harmos` + `harmos-system-prompt.md`; the platform's own name | the builder: proposes every act, drafts every seal, owns the build |
| The Intelligence | **Noorix** | the 12-model local fleet + the deployed gateway (OpenAI-compatible base) | the analyst: corroborates, challenges, routes — the mind that checks the hand |
| The Watcher | **Aegis** | `aegis:40b` (22 GB), `Modelfile.aegis` untracked in tree, T3-LOCAL canon | the security eye: reviews every act against the contract, holds the veto |

The names are Class A cosmetic-symbolic (D05): load-bearing as identity, never
as security. The security comes from the signatures and the log.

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

## 3 · The quorum rule

**2-of-3 among the sovereign agents, with the Watcher's veto binding.**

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

## 5 · Why a machine court

The four laws (ledger §2) name the symmetry; the conclave operationalises
them. L1 conservation — the sealed act records value in and out with the
fees; L2 observer-invariance — any stranger re-derives the verdict
(WIRE_FORMAT §9); L3 least action — lying pays less than honesty, and the
conclave's recorded dissent is part of that; L4 entropy priced — observation
is metered. The triad is the machine court a receipts system needs: an act
that was never reviewed by a second mind is an act nobody can trust, and the
receipt makes the review itself verifiable.

## 6 · The founder's four answers — OPEN SLOTS

| # | Question | State |
|---|---|---|
| Q1 | Is the unconditional Aegis veto confirmed as built (measure `conclave_service.py`), or design target? | **UNVERIFIED — founder decision** |
| Q2 | The resume says a 5-agent conclave with three sovereign agents — who are the other two (SYNOD board members? ORACLE? SENTINEL?) | **UNVERIFIED — founder decision** |
| Q3 | Do the three names render on the deck UI today, or is §4 the design for an unbuilt rendering? | **UNVERIFIED — founder decision** |
| Q4 | Is the conclave wired to actual tool calls today (CURRENT) or designed (IN BUILD)? `test_conclave_live.py` exists — does it pass from a bare shell? | **UNVERIFIED — founder decision, or one measured suite run** |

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