# Commit scope discipline

## Incident
Commit `fea2b48` was authored as a frontend change but contains seven `harmos-backend/`
paths. Cause: `git add <frontend paths>` followed by plain `git commit` commits the
**entire index**, not the paths that were added. The branch had been soft-reset, so the
index already held another agent's in-flight backend work, and it was swept in.

No content was lost and nothing was pushed. History was not rewritten to correct it:
the backend tree was actively being edited, and untracking or resetting would have
destroyed or displaced work in progress.

## Rule
Frontend commits use `scripts/scoped-commit.sh "<message>"`. It commits with
`git commit --only -- <frontend paths>`, which ignores the rest of the index entirely.

Never use `git add <paths> && git commit` in this monorepo. Path-limited *adding* is not
path-limited *committing*.

## Verification
`scripts/landed-integrity.test.mjs` asserts the helper exists and uses `--only`, so the
discipline cannot silently regress.
