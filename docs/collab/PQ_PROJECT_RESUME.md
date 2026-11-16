# HARMOS end-to-end post-quantum project: resume file

> Facts below the START HERE block and in the branch table are a 2026-11-15 snapshot. Current facts: `docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md` section 2. This file is a snapshot.

> LATEST CLOSE-OUT (2026-11-16): `docs/collab/PROJECT_ROADMAP_AND_STAGES_2026-11-16.md`
> holds the roadmap, stage map, verified state, and resume commands.
>
> CANONICAL RESUME (founder decision 13, 2026-11-16). This is the single resume file.
> `docs/collab/HANDOFF.md` remains as a historical record. `docs/SESSION-RESUME.md`
> moved to `docs/archive/SESSION-RESUME-2026-11-03.md`. Start from
> `docs/collab/RESUME_2026-11-16_ARCHITECTURE.md` for the repository state and the Phase B log.
>
> Authority: `HARMOS_MASTER_LEDGER_v1.6.md` wins over this file. Where this file and the
> ledger disagree, the ledger governs. Every statement here is either measured (with the
> command or the commit that measured it), decided (with the ledger entry or the founder's
> words), or marked UNVERIFIED. Nothing here is a claim to the outside world.

Recorded: 2026-11-15 UTC by the system clock. The session note says 2026-11-16. Record the
clock source explicitly in any ledger entry (decision 24: ISO 8601, Z suffix).

### START HERE (read this block first, then section 11)

1. Branch `pq-receipt-v2` at `2f6e7bf`. Full suite: 1734 passed.
2. Receipts from `ExecutionReceipt.create_and_sign` are now v2. **That includes Ask and Proxy
   receipts, and the Ask verifier cannot check them** (section 11, finding 1 and 2). Fix this
   before any further wiring or any merge to a shared branch.
3. The Ask signature check has been broken since before this work. It is a defect in the
   current code, not a regression from v2 (section 11, finding 1).
4. Canon receipts re-verified after wiring: both `True` through `verify_receipt_static`.
5. Founder items in section 6 are still open. Do not infer them from the repo.

---

## 1. Goal and scope

**Goal (founder):** the whole project is end-to-end post-quantum. Every signature is ML-DSA-87,
or SLH-DSA-SHA2-256s on checkpoints. Every HARMOS digest is SHA-512, except Bitcoin's own
SHA-256. Every claim is labelled by its evidence.

**Out of the post-quantum claim (founder):** billing and chat. They stay outside the claim.
They are not cryptographic objects, and nothing in them may be described as post-quantum.

**Scope of the product (unchanged):** the full scope stays. No split into "core" and
"experimental" tiers. Labels and default-deny do the work a split would have done.

**Deployment:** sovereign. Dual-GPU server, one reverse proxy on 443, default-deny firewall,
admin over VPN (target state from the founder's facts; the current state is UNVERIFIED until
the production `docker ps` is read). No third party may be needed to check an object's
integrity. The one exception is text-to-speech through Fish Audio, limited to public text by
an allowlist (decision 21, to be built).

---

## 2. Decisions

### 2.1 Founder decisions, recorded from the founder's own answers

| # | Decision | Status |
|---|---|---|
| A | The installed `cryptography` is replaced by an OpenSSL-backed provider, or another beta programme closer to completion. Every signature is ML-DSA-87, or SLH-DSA on checkpoints. | Decided. Provider not yet chosen or qualified. |
| B | Every HARMOS digest is SHA-512, except Bitcoin's own SHA-256. | Decided (ledger D140, D162). Implementation partial. |
| C | Every claim is labelled by its evidence. | Decided. Labels chosen (section 2.3). Built for receipts only. |
| D | Billing and chat stay outside the post-quantum claim. | Decided. Not yet written into the public claim text. |
| E | Use the chosen label names (section 2.3). | Decided and recorded in the ledger. |
| F | Decision set 9–24 (below). | Approved by the founder in full ("all approved"). |

### 2.2 Decision set 9–24 (approved; status shown)

| # | Decision | Status |
|---|---|---|
| 9 | Close the four forgeable or unauthenticated paths: Stamp sign and arbitrate, Conclave co-sign, Custodian withdrawal approval. | Done (closed, HTTP 503 and refuse in service). Fix not done. |
| 10 | Stamp rebuilt on ML-DSA-87 with party keys and no keyed hash. | Not started. Blocked on enrolled party keys. |
| 11 | Conduit node IDs move to SHA-512 and are derived from the node's public key. | Not started. |
| 12 | Citadel quotes: no old-quote path. | Not started. |
| 13 | `pcr_10` stays SHA-256 as a ledgered exception (TPM bank format). The other 17 test expectations are regenerated from an outside reference. | Not started. |
| 14 | Anchor: SHA-256 of a file that contains the whole checkpoint (root, format version, signatures). The timestamp's strength is bounded by SHA-256. | Decided. Not built. |
| 15 | Key-ID domain tag `HARMOS-KEYID-V2`, added before any new key. | Decided. Not yet in code or ledger D151. |
| 16 | Production genesis key generated offline and witnessed before the first anchor, with its public key published outside HARMOS's control. The laptop key stays a development key. | Decided. Not done. |
| 17 | Every signing call takes a required context from one registry. | Partly done: receipt v2 uses a fixed context. Manifest, batch and Synod still unlabelled. |
| 18 | SLH-DSA: find a provider first; do not amend D151 yet. | Decided, and superseded in part by A. |
| 19 | Re-issue the two canon receipts if nobody relies on them. | OPEN. Needs the founder's answer to "does anyone rely on them?" |
| 20 | ezkl stays in the code, labelled not post-quantum. zkML claim UNWRITTEN until a prover covers the inference. | Decided. Labels not yet applied in code. |
| 21 | Fish Audio text-to-speech only for public text, enforced by an allowlist in code. | Decided. Not built. |
| 22 | Day-one scope: manifests, mirror statements and signed delivery records, each labelled by evidence class. PUF enrolment open but labelled modelled. Escrow and FX locks stay closed until they pass the gate. | Decided. Not built. |
| 23 | The evidence label sits inside the signed record. | Done for receipts (v2). |
| 24 | Timestamps: ISO 8601 with Z, and record the clock source. | Decided. Not applied to older ledger entries (not required). |

### 2.3 Label names (founder's choice, ledger entry "ASSURANCE LABEL NAMES")

- `signature_scheme`: `MLDSA87` | `SHARED_SECRET_MAC` | `NONE`
- `attestation_backing`: `SOFTWARE_MODELLED` | `PARTY_ATTESTED` | `HARDWARE_ATTESTED` (reserved, unused)
- `anchor_status`: `UNANCHORED` | `OTS_PENDING` | `OTS_BITCOIN_CONFIRMED`

`anchor_status` is NOT part of the signed bytes. It changes after an anchor is confirmed, so it
is recorded in the log. The other two labels are in the signed message.

### 2.4 Earlier decisions still in force

- D140, D162: SHA-512 for every HARMOS digest. Bitcoin's internal SHA-256 stays.
- D149: RFC 6962 Merkle hashing for all three trees.
- D151: SLH-DSA-SHA2-256s required as a second signature on checkpoints. Blocked: no qualified
  provider. The installed `cryptography` 50.0.2 has no SLH-DSA module (measured).
- D133: the calendar is a convenience, not a trust anchor.
- F54: the two canon receipts (`rcpt_31c3023375884207`, `rcpt_f24d2464fee342f1`) verify against
  the genesis key stored in `harmos.db`. Measured read-only, including the signed preimage.
- G-1: anchor format. Option B (canonical manifest, RFC 8785) was the recommendation; the
  founder's decision 14 selects the checkpoint-file form. Final byte format still to be written.

---

## 3. Design methodology (how each path is built)

1. **Classify the path by sink.** For each place a digest or signature is produced: is it
   signed, stored, placed in a Merkle leaf, returned as a proof, or used only locally? Only
   the first four need the post-quantum treatment. Local lookup keys and non-object identifiers
   are classified as such, with the reason written down.
2. **Ledger first.** A path gets a ledger entry (decision or finding) before code. The ledger
   is append-only: corrections are new entries, never edits.
3. **Build the post-quantum version in a sandbox copy**, never in the live tree. Write the
   negative tests first: wrong key, mutated field, truncated signature, unknown label,
   extra field, replayed object, signature from another key, wrong context.
4. **Fail closed.** Unknown format versions, unknown labels, unknown fields and wrong-width
   values are refused with a distinct error. No length inference: the version and the algorithm
   are explicit. A signing call without a context is a defect.
5. **Labelled message.** The signed message is a fixed, newline-delimited, ordered list of
   `key=value` fields, and it refuses any value that contains a newline or is empty. Labels that
   describe the evidence are inside the signed bytes.
6. **Context registry.** Each signing purpose has its own fixed context string. Receipt v2 uses
   `harmos/receipt/v2`. The anchor uses `harmos/anchor/v1` (existing). Manifest, batch root and
   Synod leaf still need contexts (decision 17).
7. **Promote on a branch, then wire.** Copy the module and its tests to a branch, run the full
   suite, then wire the module into issuance and verification, with a dispatch on
   `format_version`. Old formats keep their old path unchanged.
8. **Close or retire the old path**, and record the result in the ledger.
9. **Re-verify the old evidence.** The canon receipts are re-checked after each wire change.

---

## 4. Evidence methodology (how claims are checked)

- **Measure, do not assume.** Every count and every behaviour in this file comes from a command
  or a test. The command is recorded in the commit message or the ledger entry.
- **Negative tests first.** A verifier with only positive tests proves nothing. Every verifier
  needs rejects for the forgery classes in 3.3.
- **Canary runs.** Replace a verifier with accept-everything and then with reject-everything, and
  run the whole suite. A positive test that still passes under accept-everything is not
  exercising the verifier. A negative test that still passes under reject-everything is not
  exercising the verifier.
- **Route sweep and contract tests.** Walk every mounted route, and classify each state-changing
  route by its auth. Send an anonymous request to each non-public route and require a 401.
- **Probes.** Live responses are checked with a test client against the app object (closed
  routes return 503, a bad body returns 422 after the auth check, and so on).
- **Test counts are two numbers.** Function count (`def test_` lines) and collected items
  (includes parametrised cases). Report both, with the name.
- **Labels follow evidence.** A `SOFTWARE_MODELLED` label is never presented as hardware-backed.
  A `SHARED_SECRET_MAC` is never presented as third-party verifiable. No label is a post-quantum
  claim for a path that has no ML-DSA-87 verifier behind it.
- **No superlatives** without a measure, a comparator and a date (ledger rule). "Most secure"
  and "world-class" are not used.
- **Founder-only facts are not assumed.** Reachability, exports, reliance on keys, server
  logs and the production compose state are the founder's to state. The repo cannot show them.

---

## 5. State of the work

### 5.1 Commits and branches (durable state)

| Branch | Head | Where | Contents |
|---|---|---|---|
| `docs/sha512-sync-2026-11-16` | `09fcb4f` | local | Docs sync to the ledger (104 files), SHA-512 status, historical banners |
| `p0-close-escrow-routes` | `750c168` | **pushed to origin** | P0 closures: stamp sign and arbitrate, Conclave co-sign, Custodian withdrawal, Conduit stub |
| `default-deny-auth` | `25795a0` | local | Default deny with a 20-route public allowlist; compose and config credentials; test credentials |
| `pq-receipt-v2` | `2f6e7bf` | local | Receipt v2 module (`aade455`), then wiring into issuance and verification (`2f6e7bf`) |
| `stage1-real-pqc` | (existing) | origin | Pre-existing branch; not changed by this work |

Chain: `docs/sha512-sync-2026-11-16` → `p0-close-escrow-routes` → `default-deny-auth` → `pq-receipt-v2`.
Each later branch was created from the earlier one. The P0 branch is the only one on origin.

Uncommitted in the working tree and deliberately NOT committed: `harmos-presenter/voice/tts.py`
(held by decision D157 for a separate founder decision), `harmos-backend/status/`, and deleted
`.jpg` files. Check with `git status`.

### 5.2 Current measured state (2026-11-15, system clock)

- Full suite: **1734 passed** on `pq-receipt-v2` (`2f6e7bf`). Collected items.
- Function count across test files: 831 (`def test_` lines). Collected: 1,734 at this head.
- Route inventory (measured before default deny): 407 state-changing routes. 69 required
  `require_auth`. 114 accepted anonymous callers through `get_current_tenant`. 224 had no
  dependency. After default deny: 387 non-public state-changing routes return 401 to an anonymous
  request (measured probe, 0 accepted).
- Verifier canary, central ML-DSA path (`lib/merkle.py` `_verify_core`): accept-all gives 23
  failures (Sentinel 10, Citadel 12, Conclave 1, in the earlier run); reject-all gives 28 failures.
- ezkl verifier canary: the verify-router tests (183 items) still pass under accept-all, so they
  cannot detect a broken verifier. Two of three real-engine tests in `test_conservation_zk.py` fail
  under accept-all, so those are genuine negatives.
- Digest sites in `src/harmos` (fixed-string count, unchanged tree at the time): `hashlib.sha256(`
  209 (includes some comment and docstring text), `hashlib.sha3_256(` 35 (stamp 27, conduit 6,
  sentinel 1, chronicle 1), `hashlib.sha1(` 2 (conduit `hash_key` at line 980, `node_id` at line 1935).
  MD5, SHA-384, BLAKE2 and SHA3-512: none found.
- Dependency: `cryptography` 50.0.2, bundled OpenSSL 4.0.3 (measured). ML-DSA module present,
  `from_seed_bytes` present, `sign(data, context)` with no deterministic option (measured). SLH-DSA
  module absent (measured).
- Database: `POSTGRES_PASSWORD` is no longer a literal in the repo; the app config default has no
  password. The compose file publishes no Postgres or Redis ports. The app keeps 8002.
- Postgres: the compose file pins `postgres:16-alpine`. CI (`.github/workflows/ci.yml`) runs
  pytest on ubuntu-latest, Python 3.12, with SQLite. No Postgres job exists.

### 5.3 Path status (one by one; the same method for each)

| Order | Path | Status | Next action | Blocker |
|---|---|---|---|---|
| 1 | Execution receipt | **Done**: v2 module, labelled, context-bound, wired into issuance and both verifiers | Re-verify the canon pair after each wire change | None |
| 2 | Manifest (`lib/merkle.py` ~1665) and batch root (~2620) | No context; signs `manifest_payload_bytes` and a root without a labelled message | Add a labelled v2 message and a context for each, with negatives | None |
| 3 | Synod leaf (`services/synod_service.py` ~1882) | No context | Same method as 2 | None |
| 4 | Sentinel artefact | Real ML-DSA signing with a context tag; evidence is modelled PCR | Add evidence label; negatives on the signing path | Label names (done) |
| 5 | Citadel quote | Signing path not yet traced in full | Trace, then the same method | Trace |
| 6 | Stamp escrow (`services/stamp_service.py` 863–873, routes at `api/v1/stamp.py` 541, 565) | Closed (503). Forgeable substring check remains behind the closure | ML-DSA-87 verifier with enrolled party keys; negatives first | Enrolled party keys (decision 10) |
| 7 | Conclave co-sign (`api/v1/conclave.py` ~815) | Closed (503). Tokens stored, not verified | Defined signed message, enrolled signers | Signer design |
| 8 | Custodian withdrawal (`api/v1/custodian.py` ~949, `services/custodian_service.py` ~941) | Closed (503). Identity string only | Enrolled approvers, signed approval | Signer design |
| 9 | Conduit votes (`api/v1/conduit.py` 736; `services/conduit_service.py` 1184, 1293–1364) | Default-denied (needs login). Votes counted by voter ID the caller states; verifier stub raises | Enrolled voter keys, signed vote over proposal, round and value | Signer design; node IDs (decision 11) |
| 10 | Anchor and checkpoint | Not built | Checkpoint file with root, format version and signatures; ML-DSA-87 and SLH-DSA-SHA2-256s; OTS on the file; decision 14 | SLH-DSA provider (A) and D151 |
| 11 | Digests across the codebase | 209 SHA-256 and 35 SHA3-256 sites, 2 SHA-1 | Classify by sink, then migrate one module at a time | Classification pass |
| 12 | Key identity | D151 says raw SHA-512 of the public key; decision 15 adds `HARMOS-KEYID-V2` | Amend D151 in the ledger; implement the tag before any new key | Ledger amendment |
| 13 | Database widths | `String(64)` on `identity.py` 244, 247, `core.py` 39, `proxy.py` 156; `String(40)` on `proxy.py` 130 | Widen to 128 for digests and key IDs; add a Postgres job to CI | Postgres job |
| 14 | Test suite taxonomy | Not started | One class per test (`kat`, `verifier_negative`, `cross_impl`, `protocol`, `schema`, `api_contract`, `model`, `static_guard`) | None |
| 15 | Cross-implementation checks | Not started | OpenSSL check for each signature path, with the same bytes and context | Provider (A) |
| 16 | Known-answer vectors | Only the ML-DSA verification vectors exist (`tests/test_pq_kats.py`, 22 tests) | Add signing-side vectors for the chosen provider; add SLH-DSA vectors (ACVP FIPS 205 sets) | Provider (A) |
| 17 | Assurance labels on the other paths | Receipts only | Sentinel, Citadel, Stamp attestations, manifests, anchors | Path work above |
| 18 | Billing and chat | Out of the claim (decision D) | Keep out of the claim text; no PQ label | None |

### 5.4 Provider (decision A)

The founder chose "OpenSSL or any other beta programme closer to completion". Working plan:

1. Choose the provider. OpenSSL 3.5 or later implements ML-DSA and SLH-DSA with context strings
   (claimed in the advisor's reply, UNVERIFIED for this repo's build). Measure the bundled
   OpenSSL of the chosen binding before relying on it.
2. Pin the version. Record the backend and version in the ledger, and add a startup self-test
   (sign, verify, reject a mutated message) so a wrong backend fails loudly.
3. Qualify with NIST ACVP vectors (`ML-DSA-sigVer-FIPS204`, `ML-DSA-sigGen-FIPS204`,
   `SLH-DSA-sigVer-FIPS205` and `SLH-DSA-sigGen-FIPS205`) for the chosen parameter set. Wycheproof
   seed-based ML-DSA-87 signing vectors give exact signing tests.
4. Cross-check: the same message and context must verify in OpenSSL and in HARMOS. A cross-check
   against the same OpenSSL build catches HARMOS-level errors (message bytes, context, encoding).
   It is not a second implementation; say so.
5. Only after the above: point the signing paths at the provider.

### 5.5 Known gaps, not yet closed (honest list)

- Receipt v2 does not enforce 128-hex digest width. Manifest and root fields are checked for
  presence only. Enforce width and format in the next pass.
- The v2 receipt default backing is `SOFTWARE_MODELLED`. Correct for software-issued receipts,
  but a receipt from a party with an enrolled key should carry `PARTY_ATTESTED`.
- `anchor_status` is not in the log yet.
- Stamp, Conclave co-sign, Custodian approval and the Conduit vote are behind closures or a login,
  and their verifiers are still broken. Closures are not fixes.
- The Conduit vote identity is stated by the caller. A login alone does not fix it.
- The canon receipts' signed preimage is recovered (F54). Their genesis key identity rests on the
  same database (no external anchor). Decision 19 is open.
- The route canary for Synod and Chronicle negatives is thin: both fail under reject-all but have no
  accept-all test that catches a broken verifier.
- Anchor path: no epoch-anchor test checks its signature (no positive or negative test fails under
  reject-all).
- Compose: an existing Postgres volume keeps the old password until `ALTER ROLE` is run inside it.
  The environment variable alone does not change it. Rotate after that.
- The git history still contains the old literal password. Treat it as exposed.
- Other unauthenticated routes outside the 387: none known. The sweep used the app object, so a
  route mounted outside it would not be seen (UNVERIFIED that none exists).
- Clock: system clock 2026-11-15 UTC; session note 2026-11-16. Resolve before ledger dates are
  final.

---

## 6. Founder-only items (the repo cannot answer these)

1. **Production reachability.** Run on the production server: `docker ps --format '{{.Names}} {{.Ports}}'`.
   Check the port column. Then probe from outside the network.
2. **Production compose.** Did production run `harmos-backend/docker-compose.yml`? If yes, the
   Postgres password is still `harmos` until `ALTER ROLE` runs inside the database, and the database
   and Redis ports were published. Treat that as an exposure period. Check connection logs. If there
   are none, write "exposure unknown" in the ledger.
3. **Waiting-list PATCH route.** `PATCH /v1/waitlist/ticket/{ticket_id}` is protected by default deny
   and is not on the public list. Decide whether it stays protected.
4. **Canon receipts.** Does anyone outside rely on `rcpt_31c3023375884207` or `rcpt_f24d2464fee342f1`?
   Decision 19 depends on it.
5. **Genesis key.** Where has the private key been stored, and is it on a networked machine? Decision
   16 generates a new one offline before the first anchor.
6. **Exports.** Has any Citadel quote, or any key, been exported or shared outside the system?
7. **Vote traffic.** Is any Conduit peer outside this repository speaking to the DHT?
8. **Ask and Proxy receipts (section 11, finding 2). DECIDED by the founder: option (b).**
   Migrate their storage and verifiers together, in one reviewed step, after the positive
   tests exist. Ask test: written (strict expected failure). Proxy test: TODO.
   Ledger: "ASK AND PROXY RECEIPTS, DECISIONS 8 AND 9".
9. **Proxy label (section 11, finding 2). DECIDED by the founder: `EXTERNAL_RECORDED`.**
   Defined in `src/harmos/lib/receipt_v2.py` with a test. Meaning: the receipt records a call to
   an external provider; the output was not checked. Proxy receipts are not yet issued with it.
   The name was chosen by the agent at the founder's delegation.

---

## 7. How to resume (step by step)

Run every command from the repository root unless it says otherwise. The Python tests use the
project's own virtual environment at `harmos-backend/.venv`.

1. **Confirm where you are.**
   ```bash
   cd "/data/Omen/AI_Projects/Harmos AI"
   git status --short
   git branch -vv
   git log --oneline -5 pq-receipt-v2
   ```
   Expect `pq-receipt-v2` at `2f6e7bf`. Some untracked and held files will show; they are expected
   (section 5.1).

2. **Confirm the tests.**
   ```bash
   cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
   .venv/bin/python -I -m pytest -q -p no:cacheprovider
   ```
   Expect `1734 passed`. If it differs, stop and read why before changing anything.

3. **Read the ledger tail.** The ledger is long; read the newest entries first.
   ```bash
   cd "/data/Omen/AI_Projects/Harmos AI"
   grep -n "^====\|^[A-Z][A-Z0-9 -]* (\|^[A-Z][A-Z ,()/-]*\$" HARMOS_MASTER_LEDGER_v1.6.md | tail -60
   tail -n 220 HARMOS_MASTER_LEDGER_v1.6.md
   ```
   The newest entries to read: "RECEIPT FORMAT V2 WIRED", "ASSURANCE LABEL NAMES", "DEFAULT DENY",
   "P0 CLOSURE AND FOUNDER AGREEMENT", "U-1 CORRECTION 1", "UNWRITTEN RECORD U-1".

4. **Recreate the sandbox if you need one.** `/tmp` is scratch space and may not survive a restart.
   ```bash
   S=/tmp/pq-sandbox
   rm -rf "$S"; mkdir -p "$S"
   cd "/data/Omen/AI_Projects/Harmos AI"
   tar --exclude='harmos-backend/.venv' --exclude='__pycache__' -cf - harmos-backend | tar -xf - -C "$S"
   ```
   Run tests in the sandbox with `PYTHONPATH="$S/harmos-backend/src"`, and do not use `-I` (it
   ignores `PYTHONPATH`). The venv's editable install points at the production `src`; that is why
   `PYTHONPATH` must come first.

5. **Pick the next path.** Section 5.3, row 2: manifests and batch roots. Method:
   1. Ledger entry for the path (append only).
   2. Labelled v2 message and a fixed context per purpose, in the sandbox.
   3. Negative tests first (section 4).
   4. Full suite green in the sandbox.
   5. Promote to a branch (`git switch -c <name>` from `pq-receipt-v2`) with explicit paths, founder
      name only in the commit message, no co-author line.
   6. Wire behind a `format_version` dispatch. Re-check the canon pair.
   7. Ledger entry with the result and the measured counts.

6. **Ask the founder before** anything that changes production behaviour, touches the live
   database, pushes to a remote, or changes a wire format. Founder approval is recorded in the
   ledger in the founder's own words.

7. **Do not commit** `harmos-presenter/voice/tts.py` (held, decision D157), `harmos-backend/status/`,
   or the deleted `.jpg` files.

8. **Remote.** `origin` is `https://github.com/waliahmad-blip/Harmos_Deck.git`. Only
   `p0-close-escrow-routes` is pushed. Push new branches only after the founder approves, and
   never force-push. The CI workflow runs pytest on GitHub-hosted runners and does not use Postgres.

9. **Restart the app** (founder's terminal, with the password typed at a hidden prompt):
   ```bash
   cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
   read -rs POSTGRES_PASSWORD && export POSTGRES_PASSWORD
   docker compose up -d backend
   ```
   Check with `docker compose ps` and `docker compose logs --tail=50 backend`. Paste output
   without passwords.

---

## 8. Ledger entries relevant to this work (search by title)

- "DECISION ENTRY D158 (recorded after implementation, 2026-11-16)": frontend and presentation
  sections 5–10 recorded from code, with OPEN items C1–C4.
- "FINDING ENTRY F54": canon receipt signatures measured; D160 clause 3 corrected.
- "UNWRITTEN RECORD U-1": SHA-512 code change marked UNWRITTEN after the founder's three-attempt rule.
- "U-1 CORRECTION 1": scope counts corrected; sentinel and citadel digests identified.
- "P0 CLOSURE AND FOUNDER AGREEMENT": four paths closed; decisions 9–24 agreed; exposure unknown
  until logs are checked.
- "DEFAULT DENY, COMPOSE CREDENTIALS, TEST CREDENTIALS": 407 routes measured; allowlist of 20; compose
  change; 387 non-public routes refused anonymously.
- "ASSURANCE LABEL NAMES, FOUNDER'S CHOICE": names recorded.
- "RECEIPT FORMAT V2 WIRED INTO ISSUANCE AND VERIFICATION": receipt v2 live for new receipts.

---

## 9. Files of this work

- `harmos-backend/src/harmos/lib/receipt_v2.py`: labelled receipt v2 (sign, verify, labels).
- `harmos-backend/src/harmos/lib/receipt.py`: issuance (`create_and_sign`) and `verify_integrity`
  dispatch on format version.
- `harmos-backend/src/harmos/services/conclave_service.py`: `verify_receipt_static` dispatch.
- `harmos-backend/src/harmos/default_deny.py`: default-deny with the 20-route public allowlist.
- `harmos-backend/src/harmos/main.py`: installs default deny on the app.
- `harmos-backend/src/harmos/config.py`: database default with no password.
- `harmos-backend/docker-compose.yml`: no literal password, no Postgres or Redis ports.
- `harmos-backend/tests/test_receipt_v2.py`, `tests/test_receipt_v2_wiring.py`: receipt tests.
- `harmos-backend/tests/test_route_auth_ratchet.py`: default-deny contract tests.
- `harmos-backend/tests/auth_helper.py`: issues credentials for test classes.
- `harmos-backend/src/harmos/services/stamp_service.py`, `api/v1/stamp.py`, `api/v1/conclave.py`,
  `api/v1/custodian.py`, `services/custodian_service.py`, `services/conduit_service.py`: the closed
  paths (P0).
- `HARMOS_MASTER_LEDGER_v1.6.md`: the ledger (append-only).
- `docs/collab/PQ_PROJECT_RESUME.md`: this file.

---

## 10. What is not claimed

- That HARMOS is post-quantum end to end today. It is not. Receipts are, once wired (and the
  legacy receipts are not re-signed). Other paths are not.
- That any route is secure. The default-deny boundary and the closures are measured. The verifiers
  behind them are not fixed.
- That the production server is configured as the repository says. Only the founder can show it.
- That any label names a physical fact. No label proves physical possession or hardware backing.
- That billing or chat are post-quantum. They are out of the claim by decision D.

---

## 11. Cross-verification findings (added after the wiring; checked against the code)

Each finding names what was checked and how. "UNVERIFIED" means the check was not completed.

### Finding 1 (critical, pre-existing): the Ask signature check cannot pass

- **Where:** `src/harmos/services/ask_pipeline.py`, class `AskReceiptService` (line 1898) and
  the signature checker that wraps `PQCSigner.verify_signature_static` (around lines 1363–1420).
  `binding_digest` (around line 1393) returns the plain string
  `f"{receipt_id}:{nonce}:{question_hash}:{merkle_root}"`.
- **Why it cannot pass:** `verify_signature_static` requires a 32-byte hex digest. It turns a
  non-hex string into a `False` result without raising (`lib/merkle.py`, `verify_signature_static`
  and `_digest_bytes`). Measured: a binding-style string returns `False`.
- **Effect:** the public Ask verify route (`api/v1/ask.py:539`, calls `receipt_service.verify`)
  reports "signature does not verify" for every receipt. No test covers it.
- **Not caused by v2.** It is an existing defect. v2 does not make it worse, and it cannot be
  fixed by the v2 module alone.
- **Lesson:** the green suite (1734) is not evidence for this path. This is the same class of
  miss as the stamp forgery: no negative test and no positive test exercised the verifier.
- **Fix order:** (1) write a positive test that issues an Ask receipt and expects verification to
  pass; it fails now and proves the defect. (2) Pick one digest scheme for Ask receipts. (3) Store
  the assurance labels with the Ask receipt (see finding 2) and dispatch on format version.
  (4) Remove the string formula.

### Finding 2 (crucial): Ask and Proxy issue v2 receipts, and their verifiers are not v2-aware

- **Where issued:** `services/ask_pipeline.py` (~1993, `ExecutionReceipt.create_and_sign`) and
  `services/proxy_service.py` (~398). Both now produce v2 signatures because `create_and_sign`
  changed.
- **Where verified:** Ask reads only the stored `signature` and `public_key`
  (`ask_pipeline.py` ~1363–1420, see finding 1). Proxy verify (`proxy_service.py` ~466–500) checks
  the Merkle root; its signature step was not fully read (UNVERIFIED).
- **Storage gap:** the Ask and Proxy rows store `signature`, `public_key`, `nonce`, `merkle_root`
  and `receipt_id`, but no assurance labels. A v2 signature cannot be re-checked from those rows.
- **Decision needed (founder):** either keep Ask and Proxy on v1 until their verifiers are v2-aware,
  or migrate their storage and verifiers now. Recommended: migrate their verifiers with the storage
  change, in one reviewed step, after finding 1's positive test exists.
- **Label question:** Proxy receipts record a call to an external model provider. The default
  `SOFTWARE_MODELLED` says the receipt was produced by software. It does not say the provider's output
  was checked. The receipt must not be read as attesting to that output. A label for "external
  output, recorded, not verified" is needed before Proxy receipts are labelled (founder choice; the
  current name set has no such value).

### Finding 3 (verified, no problem): canon receipts after wiring

- `verify_receipt_static` on the two canon receipts from `harmos.db`
  (`rcpt_31c3023375884207`, `rcpt_f24d2464fee342f1`): both `True` after the v2 wiring.
  Command: a read-only query of `execution_receipts` (canon rows) followed by
  `verify_receipt_static(json.loads(full_receipt_json))`.

### Finding 4 (verified): what the wiring changes and what it does not

- Changes: `create_and_sign` issues v2 for every caller; `ExecutionReceipt.verify_integrity` and
  `conclave_service.verify_receipt_static` dispatch on `format_version`.
- Does not change: the v1 verify branch; the stored canon rows; the database schema.
- Does not add: a route to read the labels back from the database for Ask and Proxy (finding 2).

### Finding 5 (UNVERIFIED): other consumers of receipt signatures

- Chronicle ingestion, the Sentinel and Synod receipt paths, and any client that parses
  `cryptographic_attestation.signature` were not traced in this check. Trace them before the next
  merge. Command: `grep -rn "cryptographic_attestation" harmos-backend/src/harmos`.

### Finding 6 (verified): test gaps that let findings 1 and 2 through

- No test issues an Ask receipt and verifies it through the Ask verifier.
- No test issues a Proxy receipt and verifies it through the Proxy verifier.
- Both are required before the Ask and Proxy verifiers are changed. Add them first, as failing
  tests, then fix (the same method as the stamp negatives).

### Finding 7 (verified): the route and sweep figures in section 5.2 are still correct

- The route inventory and the 387-route probe were re-read against the current tree and the
  default-deny allowlist (20 entries). No change.

### What to do first, tomorrow

1. Add the Ask positive test and the Proxy positive test as failing tests on `pq-receipt-v2`.
   Command: `cd harmos-backend && .venv/bin/python -I -m pytest -q -p no:cacheprovider`
   - DONE (uncommitted at the time of writing): `tests/test_ask_receipt_verify.py`, a strict
     expected failure for finding 1. Result: `1734 passed, 1 xfailed`.
   - TODO: the Proxy positive test. It needs the proxy's database fixtures, so write it after
     reading the fixtures in the proxy test files. Keep it strict-xfail until finding 2 is fixed.
2. Founder decision: Proxy label, and whether Ask and Proxy stay on v1 until migrated.
3. Only then change the Ask verifier, the storage, and the Proxy verifier, on a branch.
4. Trace finding 5 before merging.


> FRONTEND (2026-11-16, final): Founder answers: roadmap section 13. see ledger appendix U and roadmap section 12. Boot and audio are the owner's; other screens are the Q-DECK version.
