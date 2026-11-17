> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS — SESSION RESUME (Stage 1 closed, Stage 2 in progress)

Written 2026-11-03. Read this first. It supersedes chat memory.

## 1. Exact state

Repo root: /data/Omen/AI_Projects/Harmos AI  (single git repo; harmos-backend
and harmos-frontend-v2 are NOT separate repos)
Branch: stage1-real-pqc
HEAD at handoff: see git log -1. The commit that added this file is the tip; 451a8b0 is its parent.
Tags: v0.2.0-real-pqc -> 3861c97, v0.2.1 -> f38508f  (both pushed)
Remote: origin = github.com/waliahmad-blip/Harmos_Deck.git
Everything is committed and pushed as of HEAD. Nothing is local-only.

## 2. Environment facts (verified, not remembered)

Project root: /data/Omen/AI_Projects/Harmos AI
Backend:      /data/Omen/AI_Projects/Harmos AI/harmos-backend
Venv python:  harmos-backend/.venv/bin/python  (Python 3.12.3)
uv binary:    /home/harmos/.local/bin/uv
Live DB:      /data/Omen/AI_Projects/Harmos AI/harmos.db  (project root, NOT backend/)
DB mode:      WAL (harmos.db-wal + harmos.db-shm exist; both gitignored via harmos.db-*)
Tables: 74 (non-sqlite), indexes: 279, alembic head: 0012_waitlist_created_epoch
Receipts: 16 total — 2 canon, 14 pre_genesis_non_canon
genesis_epoch row: (0, 1e4f07b9c5944dcf, ML-DSA-87, public_key 5184 hex, 14)
Service: systemd --user unit harmos-gateway.service, 127.0.0.1:8002
Signing key: HARMOS_PQC_PRIVATE_KEY from ~/.config/harmos/pqc.env
Real signature: 4627 bytes / 9254 hex. Public key: 2592 bytes / 5184 hex.
Fingerprint contract: exactly 16 lowercase hex (merkle.py:628).

## 3. What was done — commit list, oldest first

Stage 1 defect work:
  fc77e4c  F28  MerkleTree API drift: 18 call sites moved to append/leaves_hex/root_hex
  fb93460  F29  receipt digest via receipt_attestation_digest (domain-separated)
          F33  synod used verify_signature on sign() output; now verify_message
  b48562b  F31  merkle proof routes indexed (side, sibling_bytes) as dicts
          F34  routes called MerkleTree._hash, which never existed
  1aa683a  F32  removed stale root-level test duplicates breaking bare pytest
  9c0356b  F35  boot log reads genesis_epoch and prints the real fingerprint
  577da2e  F36  receipt rows now record key_fingerprint (was always empty)

Schema and gate work:
  a9d5498  migration 0008 genesis_epoch + canon_status
  c1c0aac  F23  migration 0009 stage1_baseline — 44 tables, replay-safe 0008
  e617dcb  F38  gate_check genesis check read a column that does not exist
  e4a8c59  F39  live was missing 8 UNIQUE indexes (0002 effects never ran)
          F40  0009 copied tables without indexes; migration 0010 index_parity
  451a8b0  F5   pinned ezkl/torch/onnx; uv.lock refreshed to 101 packages

Tooling and normalisation:
  0528364  T14/F37  apply_fixes stopped doubling CR and accepts n-only anchors
  808c66a  test for the CRLF round-trip
  766ca42  LF normalisation: .gitattributes + renormalise, 83 files
  f38508f  gitignore harmos.db-*

Waitlist (F22, three commits because the first fix was incomplete):
  a393c7b  migration 0011 + persist nine fields + hydrate at startup
  b800921  migration 0012 created_at_epoch REAL — ISO round-trip lost microseconds
           and a hydrated ticket could not reproduce its own seal
  5d3df18  persistence failure now logs at error with ticket id and traceback

Sentinel:
  fe8193f  F27  stopped fabricating rcpt_cnt_ ids; records TripProof.proof_id

Stage 2 (started):
  1cdd7a9  Stage 2 scope written into BLUEPRINT.v2.md (R8: plan before code)
  c48e24f  import-boundary gate (no crypto_core) wired as battery check 6
  a96288d  zk_router.py: EZKL engine #1, post_quantum False, honest unavailability

## 4. Findings register (canonical)

COLLISION WARNING: docs/execution-log.md has two numbering schemes. The older
Phase-A table uses F22-F32 for different defects. Those are retired and must be
cited with a PF prefix (PF22, PF23, ...). Bare F22+ refers only to Stage 1.

CLOSED this cycle:
  F5    dependency pins (ezkl/torch/onnx) — bounds match installed versions
  F22   waitlist persistence + hydration + exact created_at. Verified: ticket
        HRM-468FA402 verified is_valid true across a restart.
  F23   execution_receipts and 43 other tables had no migration
  F27   containment audit fabricated receipt ids
  F28   MerkleTree API drift
  F29   receipt digest contract
  F31   merkle proof tuple indexing
  F32   stale root test duplicates
  F33   sign/verify pairing at ALL call sites (the trap itself remains)
  F34   MerkleTree._hash does not exist
  F35   boot log genesis fingerprint
  F36   key_fingerprint never populated
  F37   apply_fixes CRLF corruption
  F38   gate genesis check inert
  F39   8 UNIQUE indexes missing on live
  F40   129 indexes missing on replay

OPEN:
  F26   kernel.execute_slashing returns SlashingCertificate, pipeline returns
        .to_dict(). Only caller uses the pipeline. Naming trap, not a live break.
  F33   trap documented: sign() pairs with verify_message(), sign_payload() with
        verify_signature_static(). verify_signature on sign output fails SILENTLY.
  F47   (F46 intentionally unused) ezkl 23.0.5 installed but onnx and torch
        are not, so no circuit can be compiled and no artefact exists.
  PF23  RESOLVED 555b689 — WAL + foreign_keys enforced on both engines

CORRECTIONS to earlier records:
  F24 is RETRACTED. config.py has no ENV=production path branch. /tmp/harmos_verify.db
      is NOT debris — it is the canonical TEST db, exported by scripts/test_env.sh.
  F22 as originally recorded (a TypeError) was never reproducible.
  F5 as originally recorded (no lockfile) was stale — uv.lock exists.

## 5. Traps that cost time (do not repeat)

1. CRLF. The repo was CRLF; apply_fixes doubled every CR and rewrote whole
   files. Fixed in 0528364, normalised to LF in 766ca42. Sed anchors ending in
   $ matched NOTHING on CRLF files, silently, four separate times.
2. apply_fixes contract NOW: callers always write \n. The tool adapts to the
   file ending before matching and writes verbatim. Never hand-write \r\n.
3. A long printf line can be truncated by the terminal paste, silently leaving
   a 0-byte or half-written file. Keep chunks short; after every file creation
   verify with ls -l plus py_compile. This bit 0011 and migration 0008.
4. The terminal sometimes replays earlier output as commands. If the output
   looks familiar, it is. One writing command per message.
5. git status can show stale M entries. Settle with git show HEAD:path |
   sha256sum against sha256sum path. Equal means run git add -u once.
6. Env is not inherited across shells. Anything touching the signer or DB needs
   set -a; . ~/.config/harmos/pqc.env; set +a
7. The venv is harmos-backend/.venv, not project-root .venv. Piping through
   .venv/bin/python from the project root fails.
8. Never cp the live DB for a snapshot. Use the sqlite3 backup API; it is
   WAL-aware where cp is not.
9. A migration that ALTERs a table must guard on table existence or alembic
   upgrade from zero aborts midway. 0008 shipped without the guard once.
10. hydrating a record demands byte-exact fields: ISO round-trip lost
    microseconds and broke the waitlist seal. Store the float.

## 6. How to resume

First block:
  cd "/data/Omen/AI_Projects/Harmos AI"
  git log --oneline -1 && git status --short
  cat docs/SESSION-RESUME.md
  sed -n "1,45p" STATE.yaml

Then confirm the environment still matches section 2:
  cd harmos-backend
  set -a; . ~/.config/harmos/pqc.env; set +a
  USE_SQLITE=true SQLITE_PATH=/tmp/sentinel_test.db ALLOW_PLAN_SELF_SELECT=1 .venv/bin/python -m pytest tests/ -q -p no:warnings | tail -3
  bash scripts/gate_check.sh | tail -3

Expect 1073 passed and 6 PASS / 0 FAIL. Different means something moved.

ALLOW_PLAN_SELF_SELECT=1 is REQUIRED. Without it registration downgrades to the
free plan and two fee-gated endpoints 402.
scripts/test_env.sh sets the same variables but points SQLITE_PATH at
/tmp/harmos_verify.db, which is the canonical test DB.

## 7. Next step, exactly where we stopped

Stage 2 scope items 1, 3, 4 are DONE (router, contract, boundary gate).
Scope item 2 (artefacts) has NOT started. Blocker is F47.

Next command:
  cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend" && uv sync --extra dev

That installs torch 2.15.0 and onnx 1.23.2 (hundreds of MB, several minutes).
Afterwards EZKL.available flips to True and no code needs editing, because
tests/test_zk_router.py already covers both branches.

Then: generate circuit (.onnx), gen_srs (.srs), gen_vk (vk.key), prove
(proof.json). Commit the vk. Add a gate_check row asserting the artefacts
exist and that a tampered proof is rejected, BEFORE claiming Gate 2.

Constraints that still bind:
  - merkle/receipt/serialization paths are T3: manual review only.
  - do not restart harmos-gateway.service without explicit permission
  - do not delete /tmp/harmos_verify.db or the snapshots
  - never point pytest at ../harmos.db; copy first
  - never weaken signature assertions (4627 B/9254 hex, pk 2592 B/5184 hex)
  - packages/crypto_core stays frozen; the boundary gate enforces it

## 8. Session 2026-11-03 — Stage 2 item 2 unblocked (install only)

Start state: HEAD 7fac7dd on stage1-real-pqc, working tree clean, matching handoff.

Checkpoint re-measured, not inherited:
  1073 passed in 4.05s   (expected 1073)
  6 PASS / 0 FAIL        (GATE 1 GREEN, v0.2.0-real-pqc authorized)
Matched, so the install proceeded.

Package gate (PART 3.2): Founder approved; WHAT/WHY/SIZE stated with torch ~2GB
flagged first. Ran `uv sync --frozen --extra dev`, not the plain form in §7 — the
frozen form succeeded, so the lock was already complete for the dev extra.
git status after the sync was empty: uv.lock did not change.

Landed: torch 2.15.0+cu132, onnx 1.23.2, ezkl 23.0.5, triton 3.9.0, sympy 1.14.0,
numpy 2.5.4. The wheel is the cu132 CUDA build, so the real download was multi-GB,
not the "hundreds of MB" §7 claims. EZKL.available imported and evaluated True.

Suite after install: 1073 passed, exit 0. Identical count. tests/test_zk_router.py
forces the unavailable branch instead of relying on genuine absence — a prediction
that it would break once torch landed was wrong; the stronger test won.
pytest-asyncio 1.4.1 -> 0.26.0 (lock pin) moved nothing.

Side effects, unresolved: the sync removed ruff, requests and urllib3 from .venv.
ruff is a D23 hard-gate leg, so no file verdict is battery-complete until that is
settled — PATH binary, or add ruff to the lock with its own commit. requests and
urllib3 absence is only harmless if nothing under src/harmos imports them; not yet
scanned. .venv is also the interpreter harmos-gateway.service runs from, so the
CUDA stack now sits in the serving venv. Service not restarted.

Open before any Gate 2 claim: circuits/conservation.onnx, artifacts/vk.key,
provers/ezkl_engine.py (Ledger path) vs committed src/harmos/services/zk_router.py
(naming decision, Founder), router #22 in api/v1/verify.py, tag v0.3.0-zk, and a
gate_check row proving the artefacts exist and a tampered proof is rejected. §7's
gen_srs step also conflicts with the Ledger's SRS downloaded by pinned SHA-256 —
provenance decision, not an AI call. §7's "Next command" is superseded by the
frozen form above. Ledger version gap (file v1.0 / header 1.2 / standing order
v1.1) still needs a dated Founder entry.

Next: resolve ruff, then Stage 2 item 2 artefacts.

## 8. Stage 2 closed — 2026-11-03

Tag v0.3.0-zk at 308dc56. Battery 7 PASS / 0 FAIL. Suite 1076.

Built: conservation circuit (sum(amounts) - claimed_total, public residual),
ezkl 23.0.5 engine at src/harmos/provers/ezkl_engine.py, router dispatch via
zk_router.engine_module, artefacts committed with manifest hashes.

F50 was the finding that mattered: the first circuit proved only that a sum was
computed. A batch claiming 41.0 against amounts summing to 40.0 verified True
because the claim was never an input. Redesign made the claim an input and the
residual a public output; the verifier enforces residual == 0.

Deferred: api/v1/verify.py and POST /verify/proof/{batch_id} (no consumer yet).
Known gap: test_conservation_zk.py SKIPS in CI because pk.key and kzg.srs are
gitignored. Gate 2 rests partly on local evidence.

Next: Stage 3 (anchoring) not started.
## 9. Session 2026-11-03 (night) — Stage 2 evidence audited
vk.key tracked: ddda5a7, sha256 6756b823 78ca0608 d1051281 c1f7f22c0f ed8670 459774a5 f4fd4618 96fd1dc0. Router #22 absent: no api/v1/verify.py, no /verify/* in 739 routes. F2 closure NOT supported. Also absent: build_conservation_circuit.py, conservation.ezkl, provers/__init__.py. Routes: 739 total, agora 41, conclave 13, synod 25, receipts 8, no /verify. Wire audit: 0 real dead frontend calls (38 raw = artefacts/comment/ws). Ledger stale: head 0006->0012, "version control NONE", "CI none", "13 suites", 2000-line floor (struck by D30). Next: D31 delivery verification, D32 inference policy, then Stage 2 wiring.


---
> **2026-11-17 update:** `packages/crypto_core` was deleted by founder ruling. References above are historical. See `docs/adr/ADR-2026-11-17-crypto-core-deletion.md` (archive tag `archive/crypto_core-final`). Production crypto doctrine: `harmos.lib` single tree.
