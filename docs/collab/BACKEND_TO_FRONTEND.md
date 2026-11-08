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
EOF
wc -l docs/collab/BACKEND_TO_FRONTEND.md