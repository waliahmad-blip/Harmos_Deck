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
| E2 | the digest is re-derived by a second tool | `sha512sum` vs Python `hashlib.sha512` for every HARMOS digest (D140, D162); `sha256sum` vs Python `hashlib.sha256` only for external SHA-256 values such as Bitcoin's internal hash (D140 item 5) |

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
hashed into the append-only log, and the checker recomputes. The checker is
specified below, in full, so it can be built without archaeology.

---

## ws-check — the enforcement script

**SPECIFICATION. Implementation NOT BUILT** — see the STATUS section. Nothing
below exists as code yet; every claim about its behaviour is design, not fact.

### Location

`scripts/ws_check.py` (specified, NOT BUILT: ROADMAP.md records it as not built; status 2026-11-16). The `scripts/` tree exists (26 scripts); a `workspace/`
tree does not (measured 2026-11-08). `scripts/*.py` are D23-exempt per the
v1.4 register — v1.4 is absent from disk, so the exemption is carried, not
re-verified — and either way this is tooling, not a feature file, so C16 does
not bar it.

### Inputs

| Input | Meaning |
|---|---|
| `tasks/*.yaml` | one task record per file, schema below |
| `evidence/**` | evidence files, convention `evidence/<task_id>/<gate>-<slot>.out` |
| `logs/ws_evidence.jsonl` | the append-only evidence log, one JSON line per accepted evidence |

### Rules

1. **L1 — no forward jump.** A task fails if any task with a lower id, or any
   task in its `depends_on` closure, has state `OPEN` or `BLOCKED`.
2. **L2 — sealed means twelve pointers.** `state: SEALED` requires G0–G5 each
   with non-null `e1` and `e2` whose files exist and whose hashes match the log.
3. **Hash recomputation.** For every pointer on every task, recompute
   `sha256` over the evidence file's **raw bytes** and compare with the LAST
   log line for that `(task_id, gate, slot)`. Earlier lines are history; the
   last line is the current record. A file that matches an earlier line but
   not the last is a mismatch.
4. **Log integrity.** The log must exist, parse as JSONL, and carry strictly
   increasing sequence numbers. A missing or unparseable log is a failure in
   itself, never a pass.

### Log line format

```json
{"seq": 1, "task_id": "TASK-0001", "gate": "G2", "slot": "e1",
 "path": "evidence/TASK-0001/G2-e1.out", "sha256": "<64 hex>",
 "bytes": 1284, "recorded_at": 1793697801, "recorded_by": "harmos"}
```

### Exit codes — distinct per failure, so a caller can branch on the number

| Code | Failure |
|---|---|
| 0 | PASS — every rule held |
| 2 | usage error — bad arguments |
| 3 | `tasks/` missing or empty |
| 4 | `evidence/` missing |
| 5 | task YAML parse or schema error — prints the file and the reason |
| 6 | L1 violation — prints the task id and the blocking dependency |
| 7 | L2 violation — prints the task id and the gate that is short |
| 8 | evidence file missing — prints the pointer |
| 9 | hash mismatch — prints the pointer, recorded hash, recomputed hash |
| 10 | log missing or unparseable |

### Prints

- Success: one line per task, `TASK-0004 SEALED 12/12` or `TASK-0005 OPEN 4/12`,
  then a final `ws-check: PASS tasks=<n> sealed=<m> pointers=<k>`.
- Every failure: `ws-check: FAIL <exit-code> <detail>` on stderr, naming the
  offending task or pointer, nothing else — machine-parseable, no prose.

### Task record schema

```yaml
id: TASK-0001
title: "one line"
state: OPEN | BLOCKED | SEALED
depends_on: []
artifact:
  path: ""
  sha256: ""
gates:
  G0: { e1: "evidence/TASK-0001/G0-e1.out", e2: "evidence/TASK-0001/G0-e2.out" }
  G1: { e1: "", e2: "" }
  G2: { e1: "", e2: "" }
  G3: { e1: "", e2: "" }
  G4: { e1: "", e2: "" }
  G5: { e1: "", e2: "" }
```

---

## STATUS — honest state, 2026-11-08

**Specification complete. Implementation NOT BUILT.** Also absent, by
measurement: `tasks/`, `evidence/`, `logs/ws_evidence.jsonl` — exit codes 3,
4 and 10 are the correct response to that absence, which is the design
behaving properly on an unbuilt programme, not a bug. Do not claim the gate
is enforced until ws-check exists and a pipeline runs it (D74: no verify_all
in CI today either).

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

---

## repo_audit — repository hygiene gate (declared, not built)

Same honesty as ws-check: specified here, implementation not built. A run of
this gate checks, and fails on:

| # | Check |
|---|---|
| 1 | no `.bak*` files in the tree — gitignored is not enough; they accumulate |
| 2 | no untracked contracts (Modelfile.aegis sat untracked for a day) |
| 3 | caches ignored and absent from git |
| 4 | no object over 100 MB in the tree (pk.key is 528 MiB — D102 purge pending) |
| 5 | `.fix_backups/` resolved per D107 |
| 6 | tracked-file count re-measured and recorded (449 today vs the ledger Section 3 row's 416) |
| 7 | every corpus file passes check 6b — no escaped pipes in any table cell |
| 8 | every changed fact dependency-swept: grep the corpus for the stale claim |

Exit codes and prints follow the ws-check pattern. Until built, this table
is the checklist the audit runs by hand — as it did on 2026-11-08.
