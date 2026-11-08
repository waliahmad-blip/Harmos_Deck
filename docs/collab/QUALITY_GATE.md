# QUALITY GATE — the 200% rule

A task does not advance until it is proven twice, independently, with both
outputs on disk. No exceptions, no "looks fine", no verbal confirmation.

Why a percentage is not a control: "200% sure" cannot be measured. Two
independent evidences can.

---

## The rule

> A gate is at 100% with one piece of evidence. It is at 200% when TWO
> independent evidences pass, and both outputs are pasted by the human.

Independence is the whole point. Two runs of the same command in the same
environment are one evidence wearing two names — that is D93's C13 argument
applied to gates.

---

## G0 · INTAKE — the file is what it claims to be

| | Evidence | Independent of |
|---|---|---|
| E1 | file hashes to its stated digest | — |
| E2 | the digest is re-derived by a second tool | `sha256sum` vs Python `hashlib` |

BOTH required. A digest from one tool can be a typo; two tools agreeing cannot.

---

## G1 · DERIVE — the claim is re-derived, not quoted

| | Evidence |
|---|---|
| E1 | the claim restated from first principles, in the task's own words |
| E2 | a second derivation by a different route reaching the same value |

BOTH required. If you cannot derive it in your own words, the claim is not ready
and the task stops here. This is the gate that kills invented numbers.

---

## G2 · EXECUTE — a command ran

| | Evidence | Independent of |
|---|---|---|
| E1 | command ran in the working tree, output pasted | — |
| E2 | command ran in a **clean clone or fresh venv** | the working tree |

BOTH required. This is where most tasks die, and that is the point — D69 existed
because a suite that passed in one shell failed in another.

---

## G3 · REPRODUCE — a second environment agrees

| | Evidence |
|---|---|
| E1 | result reproduced on this machine |
| E2 | reproduced on a second environment, or by a second implementation |

BOTH required for anything security-relevant. The second verifier (D93) is this
gate applied to the verifier itself.

---

## G4 · CLAIM — every rendered string is tagged

| | Evidence |
|---|---|
| E1 | every string carries CURRENT / IN BUILD / RETIRED |
| E2 | the claim render gate run against the BUILT artifact, not the source |

BOTH required. Source-checked tags prove the source; only a built-artifact check
proves what a user sees.

---

## G5 · SIGNOFF — the human signs

| | Evidence |
|---|---|
| E1 | written sign-off, dated, naming what was waived |
| E2 | the gate evidence set hashed into the sign-off |

BOTH required. A sign-off that does not name its evidence is an opinion.

---

## The lock — no forward jump

Two mechanical rules, checkable by one script:

- **L1** A new task cannot be created while any earlier task is OPEN or BLOCKED.
- **L2** `state: SEALED` is rejected unless all six gates carry two non-null
  evidence pointers whose `.out` files exist and whose recorded hashes match.

A gate you can pass by editing a YAML is not a gate. Evidence `.out` files are
hashed into the append-only log, and the checker recomputes.

---

## What a task record holds
id: TASK-0001
title: "one line"
state: OPEN | BLOCKED | SEALED
depends_on: []
artifact:
path:
sha256:
gates:
G0: { e1: , e2: }
...
G5: { e1: , e2: }


---

## What this gate does NOT prove

- It does not prove quality (Section 32 H1–H14 measures completeness, not design).
- It does not prove security (only an audit and adversarial testing do).
- It does not prove the statement is true — only that the work was verified twice.

Recording what a gate cannot do is part of the gate.

---

## The link to the ledger

H1–H14 in `HARMOS_MASTER_LEDGER_v1.6.md` §32 are the mechanical definition of
half-done. A file carrying H2, H4, H8, H9 or H14 at P0 fails G4 and cannot be
SEALED.

C16 bars new feature files while a P0 row is open. That is this gate applied at
project scale.

C17 defines completion: gate evidence, ledger row REPLACED, CR block appended if
a rendered surface changed, PGR row updated, line-count arithmetic checked.