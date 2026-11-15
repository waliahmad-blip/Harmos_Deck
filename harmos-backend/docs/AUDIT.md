> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# AUDIT SCOPE AND READING ORDER

For an external reviewer. This file exists so your budget goes on what we
missed, not on what we already know.

Status: 2026-11-08. 16 receipts in the log (14 pre-genesis non-canon, 2 canon); zero ASK receipts; zero anchors; no external audit yet.

---

## 1 · Read in this order

| # | File | What it establishes |
|---|---|---|
| 1 | `docs/WIRE_FORMAT.md` | The normative byte format. **Where it and the code disagree, the document wins and the code is defective** |
| 2 | `THREAT_MODEL.md` | 35 rows, each citing a test. `TESTED` / `PARTIAL` / `OPEN` |
| 3 | `docs/AUDIT.md` | This file: scope, known defects, what is out of bounds |
| 4 | `HARMOS_MASTER_LEDGER_v1.6.md` (repo root) | Every decision with its date. The register is append-only |
| 5 | `src/harmos/lib/merkle.py` | Signing, Merkle trees, receipt digest. The crypto core |
| 6 | `src/harmos/lib/epoch.py` | RFC 6962 consistency and inclusion proofs |
| 7 | `src/harmos/lib/anchors_ots.py` | OpenTimestamps submission and completion. Never claims complete without a block height |
| 8 | `src/harmos/api/v1/verify.py` | Router #22. Fail-closed at import on 11 config slots |
| 9 | `scripts/verify_all.py` | Eight gates. `--self-test` proves each detector fires |

Nothing else is on the critical path. Everything else is service surface.

---

## 2 · The one claim to test

> There exist a state, a density matrix, a left dual, and a record size such
> that the discretised operator's residual is below a public threshold.

If that is what you are auditing, read `docs/ASK_CONTRACT.md` and the KUN
sections of the ledger first and tell us early if the statement itself is wrong.
A sound circuit for a meaningless statement is wasted work.

---

## 3 · Known defects — pre-disclosed, in severity order

Do not spend time rediscovering these. Every one is in the ledger with an ID.

| ID | Defect | Severity |
|---|---|---|
| **F22** | The conservation proof is **not zero-knowledge**. `circuits/settings.json` sets `input_visibility` and `output_visibility` to `Public`. It is verifiable computation | HIGH — a claim defect, not a code defect |
| **F24** | `check_mode: "UNSAFE"` relaxes EZKL's circuit checks and is recorded as accepted scope nowhere but T32 | HIGH |
| **F25** | SHA-256 gives ~2^85.3 post-quantum **collision** resistance, not 2^128. Merkle soundness rests on collision. T33 requires SHA-384 for the checkpoint root [SUPERSEDED by D140/D162: SHA-512] | HIGH |
| **T21** | The circuit checks `sum(amounts) - claimed_total == 0` over **two inputs at scale 2^8**. It does not cover fees. The three-flow model is IN BUILD | HIGH |
| **D67 §5** | `circuits/kzg.srs` is 16,777,476 B and **exceeds `HARMOS_VERIFY_MAX_ARTIFACT_BYTES` (8,388,608) by exactly 2.0×**, so the artifact route cannot serve the file the verifier requires | HIGH |
| **F38** | `KeyFingerprint` accepts only 16 lowercase hex, while an ML-DSA-87 public key hashes to 64. Two merkle self-tests fail on it. Proven pre-existing | MEDIUM |
| **T15** | Rate limiting and Merkle counters are per-process across four workers, so every configured limit is 4× and metrics split four ways | MEDIUM |
| **T24** | OpenTimestamps is the only anchor family built. The RFC 3161 second anchor is authorised but sequenced after `v0.4.0-anchored` | MEDIUM |
| **F37** | CLOSED. A second schema authority for `citadel_keys` named columns that did not exist. Deleted in `e8af43b` | closed |

Full list: ledger §4 and `THREAT_MODEL.md`.

---

## 4 · What is genuinely in place

State this as fact only after verifying it yourself. Each line has a command.

| Claim | Verify |
|---|---|
| ML-DSA-87 signatures are 4,627 B and every call asserts it | `grep -n '4627' src/harmos/lib/merkle.py` |
| Exactly one signer class exists in `src/` | `grep -rn 'class PQCSigner' src/` |
| The seed comes from the environment with no string default | `grep -n 'KEY_ENV_VAR' src/harmos/lib/merkle.py` |
| `packages/` is never imported by `src/` | `grep -rn -e 'import.*packages' -e 'from packages' src/harmos` |
| Day-tree and checkpoint-tree families are domain-separated | `grep -rn -e CHECKPOINT_DOMAIN -e LEAF_PREFIX -e NODE_PREFIX src/harmos/lib/` |
| 172 consistency cases pass | `pytest tests/test_epoch_anchor.py -q` |
| Full suite green from a bare shell | `pytest -q` → 1,682 passed (re-gated 2026-11-08) |
| Eight gates self-test their own detectors | `python scripts/verify_all.py --self-test` |

---

## 5 · Out of scope for this audit

- Bitcoin consensus, reorg depth beyond the confirmation policy
- Compromise of the host, the operator, or the environment holding the seed
- Custody procedure — how keys are generated and stored is a policy question
- The conservation proof's *semantics*: whether the two-input model is the right
  statement. That is T21 and it is a design question, not a code question
- Frontend. Separate tree, separate scope

---

## 6 · How to report

One finding per line: **ID · file:line · what is wrong · what a passing version
looks like**. A finding without the third column is a complaint.

Findings against `docs/WIRE_FORMAT.md` are findings against the spec, not the
code. The document governs.

---

## 7 · What this project will not do

- Publish an anchor claim before a block height exists
- Describe the conservation proof as post-quantum or zero-knowledge on any surface
- Claim a superlative ("most advanced", "first", "best") — C14, D109
- Change the proof system after the first anchored root without invalidating
  every receipt, which is why D79/D80/D95 are open and dated now