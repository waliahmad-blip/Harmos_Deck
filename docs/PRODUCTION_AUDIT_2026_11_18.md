# HARMOS — PRODUCTION-GRADE AUDIT · 2026-11-18 · HEAD f2ac9e8

Method: mechanical sweeps (swallow-sites, module state, locks, floats, stubs)
+ targeted file reads. Every finding below was read in the source, not guessed.
Severity: CRITICAL = money/evidence integrity; HIGH = claim or scale defect;
MEDIUM = hardening; LOW = hygiene.

## CRITICAL

### C-1. Custody money paths have NO row locking (custodian_service.py)
- wallet.balance += / -= at lines 352, 556-557, 808, 933; hold mutations at
  420, 441. All read→check→write with zero SELECT FOR UPDATE anywhere in
  the services tree (grep confirmed: no with_for_update in any service).
- On multi-worker Postgres: two concurrent settlements/payouts/withdrawals
  on one wallet can both pass the balance check and both debit —
  double-spend class. SQLite dev serializes writes and hides it.
- The ledger chain has the same race: _ledger_tip reads the tip, two
  concurrent appends both chain from the same prev — forked chain,
  audit_wallet later reports corruption that was a write race.
- FIX (stage 7 custodian rebuild, recommend pulling forward):
  SELECT ... FOR UPDATE on the wallet row at the top of every mutating
  transaction; ledger append inside the same locked transaction; unique
  (wallet_id, prev_entry_hash) constraint as the second ratchet so a fork
  is refused by the database itself.

### C-2. Floats inside the signed ledger transcript (custodian 230/690/701)
- round(amount, 6) in the hash input and in balance reconstruction.
  Floating point in an evidence transcript violates exact-arithmetic
  doctrine; representation drift across platforms breaks verification.
- FIX: integer minor units (int64) end-to-end, versioned transcript tag,
  chain-verification migration that accepts v1 (float-era) rows as
  labelled legacy and requires v2 exact for new rows. Same stage-7 wave
  as C-1 — one rebuild, not two.

## HIGH

### H-1. Genesis realm ownership adoption race (bazar_auth ~597-641)
- maybe_adopt_genesis_ownership: read→check→write, no lock. Two concurrent
  first-OTP verifies can both adopt; two OWNER rows, owner_adopted_at lies.
- FIX: lock the realm row (FOR UPDATE) + partial unique index on
  (realm_id) WHERE role='OWNER' for the genesis realm, or a single-flight
  adoption flag flipped by UPDATE ... WHERE owner_herald_id='placeholder'
  RETURNING — atomic compare-and-swap, no lock needed.

### H-2. In-process rate limiters (D99/C12 horizontal-scale violations)
- bazar_integrations._POLISH_CALLS (line 669): per-herald 12/hour in a
  process dict. 4 workers = 48/hour; restart resets.
- ask_pipeline._SlidingWindow (line 451, instance 483): same class.
- FIX: shared-store backing (Redis INCR+EXPIRE or Postgres advisory-lock
  window table) behind the same check() interface; negative control proving
  two processes share one budget.

### H-3. Dev-stub factories don't refuse production (bazar_integrations)
- build_upload_signer / build_otp_sender return dev stubs in auto mode
  when creds are missing, regardless of ENV. The refusal is "downstream"
  (docstring claim) — the factory itself must raise in ENV=production.
  G14 class. FIX: explicit ENV check at the decision point + negative
  control test (production + no creds → IntegrationConfigError).

### H-4. Ten swallow-sites (except: pass/continue)
- conclave API 334/396/660/708/1346 (DB-lookup fallbacks — mask persistence
  failure, G16 class), conclave_service 1996 (chunk decode), oracle 1042
  (injection-scan decode — a swallowed error weakens a security scan),
  ask_pipeline 2261, websocket 576.
- FIX: classify each — cleanup-only may stay with a debug log; anything
  on an evidence or security path must raise or record the failure
  (D158: broken metrics raise TelemetryError, never swallowed — G11).

### H-5. Systemic: zero row locks in the entire services tree
- Beyond custody: escrow resolution, deal state transitions, hold
  release/extend, session revocation sweeps — all read→check→write.
  Each mutating path needs FOR UPDATE or an atomic UPDATE...WHERE guard.
  FIX: inventory every mutating transaction in stage 7; add locks +
  concurrency negative controls (two async tasks racing one row).

## MEDIUM

### M-1. G-items still open (registry, unchanged)
G1 G2 G4 G5 G6 G9 G10 G11 G13 G14 G16 G20 G21 G23 G24 G26 G27 G29
G31 G32 G33 G38 G39 G40 — see PQ_STATUS_AUDIT for per-item fix stages.

### M-2. CI owed: mypy crypto modules, Postgres job (1 skipped test),
ACVP KATs. The ACVP gap is the standard-conformance limit on every PQ
claim. Stage 9.

### M-3. zkml_status column + API_PLACEHOLDER writes — honest label, but
drop the column in a labelled migration (founder-approved for stage 8; not yet executed — open work, not deferred).

### M-4. Sentinel golden-image placeholder pin (G21) — deployment must
pin a real baseline before the attestation claim means anything.

## LOW

### L-1. Lying column names (phone_sha256 etc. hold SHA-512) — rename wave
with wire-compat labels; recorded, not silent.
### L-2. Docstring drift wherever formulas changed — swept in stage 10
prose pass.

## WHAT THE AUDIT DID NOT FIND (verified clean)
- No bare excepts. No sub-PQ primitive outside the ratchet ledger.
- Module-level dicts are constants (regex/bias/limits), not cross-request
  state, except the two limiters in H-2 and the dev byte-store in H-3.
- Migration guard refuses live-DB migration correctly.
- Revocation, kill switch, import boundary, auth allowlist: all ratchets
green with firing controls.

## RECOMMENDED ORDER (founder ruling needed)
1. Stage 7 custodian rebuild PULLED FORWARD (C-1 + C-2 + H-1 + H-5 money
   paths first) — money integrity outranks C3, which is inert in PROD.
2. H-2/H-3/H-4 as one hardening wave inside stage 7.
3. Then stage 6 (C3) on the widened, locked schema.
4. Stage 9 (SLH-DSA, ACVP, dynamic proofs, CI) — unchanged.
5. Stage 10 + R7 — unchanged.
