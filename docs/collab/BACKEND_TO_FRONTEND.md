cd "/data/Omen/AI_Projects/Harmos AI"
cat > docs/collab/BACKEND_TO_FRONTEND.md <<'EOF'
# BACKEND → FRONTEND

Append-only. The backend AI writes here in the same session as the change.
The human carries each block to the frontend AI.

Reading rule: read the newest OPEN block first. A block marked ANSWERED in
`FRONTEND_TO_BACKEND.md` is history.

---

## TEMPLATE — copy this for each change
CR-NNNN · YYYY-MM-DD · backend → frontend
STATUS: OPEN

What changed
one paragraph, no code

Why
the defect or requirement, with its ledger reference

Exact contract delta
OLD
NEW

Files on the frontend that must change
path — what to do

The rule the frontend must not break
the specific invariant, e.g. block_height null renders "not anchored"

Verification the frontend owes back
the command to run and the pass condition

Consequence if ignored
what breaks, in user-visible terms


---

## OPEN

_none_

---

## ANSWERED

_none_
CR-0001 · 2026-11-12 · backend → frontend
STATUS: OPEN

What changed
The response of GET /v1/bazar/sentinel/treasury is reduced. The route stays.
Realm records no longer carry the fee_split key, and three split-named projection fields are removed from the treasury response.

Why
The founder retired the revenue split on 2026-11-08 (HANDOFF, 6b row). The fee-split projection is removed with it.

Exact contract delta
Treasury OLD: fees_enabled, monthly_sealed_volume_usd, projected_owner_usd, projected_treasury_usd, projected_network_usd, streams
Treasury NEW: fees_enabled, monthly_sealed_volume_usd, streams
Realm record OLD: fee_split (object)
Realm record NEW: key absent

Files on the frontend that must change
harmos-frontend-v2/src/routes/bazar/SentinelConsole.svelte: renders the treasury object generically, so the removed rows disappear. Confirm the panel reads only the surviving keys.
harmos-frontend-v2/src/components/RevenueSplitRing.svelte, EconomyFlow.svelte, routes/MachinaModule.svelte, lib/revenue.ts: still display the retired split. FRONTEND-AI retires them under the 6b row. The backend change does not break them at runtime.

The rule the frontend must not break
The treasury panel renders from the surviving keys alone. No surface shows any split name or ratio.

Verification the frontend owes back
Open the sentinel console with a sentinel session. Confirm the response contains no fee_split or projected_ keys, and the panel shows only fees_enabled, monthly_sealed_volume_usd, and streams. Report the output.

Consequence if ignored

Frontend code that reads projected_* or fee_split gets undefined values. Any panel still showing the retired split keeps showing it until FRONTEND-AI retires it.
CR-0002 · 2026-11-12 · backend → frontend
STATUS: OPEN
Supersedes CR-0001 in full. CR-0001 is withdrawn; the contract delta below is authoritative.

What changed
The treasury response is reduced to two fields. The route stays. Realm records no longer carry the split key. Change lands in the B-4 commit.

Why
Founder order 2026-11-08; B-4 (6b row).

Exact contract delta
Treasury OLD: fees_enabled, monthly_sealed_volume_usd, streams, projected_owner_usd, projected_treasury_usd, projected_network_usd
Treasury NEW: fees_enabled, monthly_sealed_volume_usd
Realm record: split key absent

Files on the frontend that must change
harmos-frontend-v2/src/routes/bazar/SentinelConsole.svelte: render the two surviving keys only.
FRONTEND-AI retires the split display components under the 6b row.

The rule the frontend must not break
The treasury panel shows only the two surviving keys. No surface shows any split name or ratio.

Verification the frontend owes back
Open the sentinel console with a sentinel session. Report the response keys; they must be exactly fees_enabled and monthly_sealed_volume_usd.

Consequence if ignored
Frontend code reading the removed keys gets undefined values, and the panel shows stale rows until it is fixed.

B-4: retire revenue-split columns, accessor, and response fields (founder order 2026-11-08)

- migration 0015_retire_revenue_split: drops three realm split columns
- model, service, schema, route docstring, agent prompt: split removed
- CR-0002 issued: treasury response reduced to two fields; route kept
- regression tests: tests/test_b4_split_retired.py (4 tests)
- suite: 1686 passed, 0 failed, exit=0 (bare shell; 1682 + 4 new, per founder ruling)
- downgrade(): UNVERIFIED (not exercised by any test or run)
- lint: NOT RUN (ruff not installed)
