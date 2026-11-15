> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# Stage 1 — Gate 1 Report (Real PQC)

Branch: stage1-real-pqc
Date: 2026-11-02

## Gate result

gate1_fails(stage1) = 0 — 1068 passed, 0 failed.

Mandatory invocation:
    cd harmos-backend && set -a; . ~/.config/harmos/pqc.env; set +a
    USE_SQLITE=true SQLITE_PATH=/tmp/sentinel_test.db ALLOW_PLAN_SELF_SELECT=1 .venv/bin/python -m pytest tests/ -q

ALLOW_PLAN_SELF_SELECT=1 is required. With the production default of False,
tenant registration silently downgrades to the free plan and two fee-gated
endpoints return 402. Without it the gate number is not reproducible.

## Genesis Epoch 0

genesis_epoch: (0, 1e4f07b9c5944dcf, ML-DSA-87, public key 5184 hex, 14)
execution_receipts: 16 total — 2 canon, 14 pre_genesis_non_canon
First real receipt: rcpt_31c3023375884207, signature 9254 hex
Boot log: harmos.genesis.epoch0 algorithm=ML-DSA-87 fingerprint=1e4f07b9c5944dcf
Alembic head: 0008_genesis_epoch
Snapshot of record: harmos.db.snapshot_1793639594

## Findings closed this stage

F28 MerkleTree API drift — fc77e4c
F29 receipt digest contract — fb93460
F30 reclassified: environment default, not a defect
F31 Merkle proof tuple indexing — b48562b
F32 stale root test duplicates — 1aa683a
F33 sign/verify pairing — fb93460
F34 MerkleTree._hash does not exist — b48562b
F35 boot log genesis fingerprint — 9c0356b
F36 key_fingerprint never populated — 577da2e

## Findings carried forward

F22 waitlist seal path dead (no pqc_attestation_seal column)
F23 execution_receipts has no migration (schema depends on create_all)
F24 RETRACTED: not reproducible on HEAD. config.py has no ENV=production path
    branch; nothing in src/ or migrations/ references harmos_verify.db.
F26 execute_slashing returns two types under one name
F27 containment_receipt_id always None
F33 trap remains: sign pairs with verify_message, sign_payload with
    verify_signature_static. Calling verify_signature on sign output fails silently.
F37 apply_fixes.py doubles CR on CRLF files; its line-ending invariant is false
    for CRLF. Workaround: normalise double-CR after every apply.

## Honest caveat

F31, F34 and F36 were invisible to a green suite — F31/F34 because no test
covered the routes, F36 because no test asserted the column. A zero-failure
count measures coverage, not correctness.

## Addendum — 2026-11-02 22:40

T05 executed: scripts/gate_check.sh reports 5 PASS / 0 FAIL; tag authorized.

F24 CORRECTION: /tmp/harmos_verify.db is the canonical TEST database, exported by
scripts/test_env.sh. It is not debris and must not be deleted. The production half
of the retraction stands: config.py has no ENV=production path branch.

F38 NEW, OPEN: gate_check.sh check 4 is inert. It looks for a column named
"canonical" or "pre_genesis"; migration 0008 created "canon_status". The branch
never fires, flagged stays 0, and the pass criterion greps only latest_len=9, so
the check cannot fail. The genesis split is therefore unverified by the gate.

FINDING IDS COLLIDE: docs/execution-log.md carries two schemes for F22-F32.
Renumbering is required before Stage 2 planning.

STATE.yaml STALE: meta.updated 2026-11-01T17:40Z. T02, T04, T05, T15, T16 are
closed but still listed open; receipts_state still says 14 pre-genesis records.
