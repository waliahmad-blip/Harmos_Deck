# KUN cleanup inventory and actions

_Recorded 2026-12-10._

## Inventory evidence

* repo root children: `harmos-backend` 5.2G, `harmos-kun-rs` 1.9G,
  `harmos-seal-rs` 1.3G, `harmos-presenter` 474M, frontend 147M.
* cache/build dirs found: 675, about 7.7G.
* largest caches: Lean mathlib `.lake/build` 4.3G, Rust `target` 1.9G,
  Python `.venv` 545M, frontend/build caches, `.pytest_cache`, `.ruff_cache`.
* `.pyc` count in backend: 4489, about 78M.
* duplicate groups: 26. Empty files: 5. Files under 16 bytes: 22.
* unreferenced basename candidates: 593. `src/harmos/lib/kun` candidates: 8.
* KUN modules never appearing as an import target in the AST graph: 17.

## Actions taken

* Deleted 16 gitignored one-off backups/build outputs in M0.
* Deleted 31 `__pycache__` directories in M0.
* Deleted Lean `.lake/build` directories in M3B after a corrected
  `lake|lean|formal/lean|.olean` detector found no live references in
  `src`, `tests`, `scripts`, or `dev`.
* Did NOT delete `.venv`, Rust `target`, or source-code candidates from the
  heuristic list. Those are either needed by the gates or require explicit
  founder review.
* `.hypothesis` was reported as tracked by `git check-ignore`; it was not
  deleted.

## Standing rule

Heuristic "unreferenced" lists are for review only. Dynamic loading,
entry-point configuration, and external references are invisible to static
basename scans. No source file is deleted on that evidence alone.
