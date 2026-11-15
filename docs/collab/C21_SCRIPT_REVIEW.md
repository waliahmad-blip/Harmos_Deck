> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# C21_SCRIPT_REVIEW.md — full script review, D148 §4

Status: DRAFT FOR FOUNDER SIGNATURE. Not a lift. C21 remains shut.
Date: 2026-11-15. Reviewer: Claude Code (Opus), local seat.
Method: static, line-by-line read of all four files in full. The reviewer
executed none of the four scripts. Claims about results are cross-checked
read-only against the real builder and its audit report on disk.

## 1. Scope

The table gives each script's SHA-512 (first 32 hex) at the time of review. These hashes match F47 §4.

| File | Lines | SHA-512 (first 32 hex) |
|---|---|---|
| /home/harmos/harmos-setup/agent/snapshot_builder.sh | 904 | a65f7360897bf2ac179db6d42e53f993 |
| /home/harmos/harmos-setup/agent/bundle_guard.py | 560 | b6e0ba01e9c3c8359ee27fa5f2be3638 |
| /home/harmos/harmos-setup/agent/test_bundle_guard.sh | 276 | 870725dacc3ac5b2884da0df78712ffa |
| /home/harmos/harmos-setup/agent/test_closure_drift.py | 107 | 108336afee7d04e68240474738148731 |

If any hash changes before signature, this review does not cover the new version.

## 2. Verdict

The review found no path by which T3 file content reaches the builder repo,
or a bundle that the guard passes. That holds under the trust assumptions in
§3. "Found no path" is a statement about this review. It is not a proof that
no path exists.

Count of findings by severity:
- HIGH: 0
- MEDIUM: 4 (R1–R4)
- LOW: 6 (R5–R10)
- INFO: 3 (R11–R13)

The MEDIUM findings are defense-in-depth and process gaps, not leaks. None of
them is a precondition the ledger sets for C21. Whether any of them must be
fixed before the lift is a founder decision.

## 3. Trust model as built

1. **The snapshot is the boundary.** The builder is a fresh repo built from
   main HEAD blobs only. T3, secret, founder and retired paths are excluded by
   pattern. The Python import closure then removes every file that reaches an
   excluded module.
2. **The guard reduces to builder HEAD.** `check_builder`
   (bundle_guard.py:172–191) requires every bundle file to be tracked by the
   builder and byte-equal to builder HEAD. A bundle therefore cannot carry
   content that builder HEAD lacks. Builder HEAD is the guard's root of trust;
   see R1.
3. **Deny rules are defense in depth.** The deny rules in the builder's
   `.claude/settings.json` are not the boundary (D146 §1, C27).
4. **The founder executes.** Builder sessions have Bash denied, so commits and
   runs happen through the founder (C22).

## 4. Controls verified present

### snapshot_builder.sh

- **Clean git environment:** the git environment is scrubbed (lines 23–30).
  Global and system config are nulled, lazy fetch and terminal prompts are off.
  The same clean environment is used inside the Python helper (169–177).
- **Path refusals:** a real-path run needs `HARMOS_SNAPSHOT_ALLOW_REAL=1`
  (93–97). DEST may not lie inside REPO, nor REPO inside DEST, and an existing
  DEST is refused (98–106).
- **Source refusals:** partial clones are refused (129–132). Only the HEAD tree
  is read (`ls-tree -r` at line 522), so uncommitted main changes never reach
  the builder.
- **Tree entries:** non-UTF-8 paths, unsafe paths and gitlinks fail (532–541).
  Unsupported modes fail (554).
- **Symlinks:** absolute and escaping targets fail, as do targets that are
  excluded, dangling or chained (606–625).
- **Blob write check:** the T3-only blob-id check runs before any write
  (581–597).
- **Fresh repo:** `init --template=`, empty hooks directory, signing disabled
  (873–877).
- **Fail-closed verification:**

  | Step | Lines | What it checks |
  |---|---|---|
  | V1 | 679–685 | builder is a self-contained repo |
  | V2 | 687–706 | no alternates, remotes, URL/include/user keys; hooks empty; signing off |
  | V3 | 714–751 | on-disk set equals manifest; no excluded paths; symlinks contained |
  | V4 | 753–769 | object DB equals the reachable set; no excluded path in any tree |
  | V5 | 771–777 | excluded blob ids absent |
  | V6 | 779–801 | excluded and closure paths unresolvable at HEAD; literal T3 paths fail `git show`; `fsck --strict` |
  | V7 | 803–829 | `.claude` untracked; deny list complete; no allow list |

- **Error handling:** `set -euo pipefail` and an ERR trap. pipefail propagates
  a Python failure through `| tee` (879, 886, 889, 891).

### bundle_guard.py

- **Layout refusals:** symlinks (files and directories), any `.git` component,
  `.gitleaks.toml` and `.gitleaksignore` are refused. A bundle that overlaps
  the main root is refused (141–169).
- **Builder match:** every bundle file must be tracked by the builder and
  byte-equal to builder HEAD (172–191).
- **gitleaks:** runs with a clean environment, `--redact`, and an in-bundle
  config refused. Any exit other than 0 or 1 fails (202–222).
- **Closure checks:** builder HEAD must be closure-clean (453–458). The bundle
  package chain must be intact (461–468). Forbidden import names are rejected,
  and parse errors fail closed (471–525).
- **Exit codes:** any unexpected exception exits 2, and
  `BUNDLE_GUARD_OK` prints only after every check passes (546–560).

### Evidence on disk

These are read-only checks made during the review.

- **Real rebuild audit report:**
  `~/.local/state/harmos/snapshot-audit/20261113T205150Z-1183965/report.txt`
  (UTC 2026-11-13 20:51, i.e. Nov 14 01:51 local). It shows:
  - source 2f9f7c6, baseline 01bec90, matching builder HEAD today
  - closure excluded 110 files over 3 iterations
  - 288 allowed files, 0 symlinks, 235 excluded HEAD entries (69 T3)
  - T3 blob ids 69, shared with allowed 0
  - PASS V1–V7 (10 PASS lines), "PASS closure: 58 Python files, 0 forbidden",
    exactly one `SANITIZED_BUILDER_OK`, 0 FAIL lines

  These are the rebuild-output items that F47 §5 lists as open. Recording them
  is the founder's call.
- **Battery count:** test_bundle_guard.sh has 24 direct cases, and
  test_closure_drift.py has 10. The total of 34 matches F47 §2.

## 5. Findings

### R1 — MEDIUM — Guard does not pin builder HEAD
`bundle_guard.py:172–191, 447–458`

- **Problem:** the guard proves bundle bytes equal builder HEAD. It does not
  prove builder HEAD is still the sanitized baseline. A later commit in the
  builder would be accepted silently. That commit could add T3 content under a
  non-matching name or extension (e.g. merkle source pasted into a `.txt` or
  `.md`). Layout, content-equality and closure all pass, because closure
  examines only `.py` files. gitleaks does not look for T3 logic.
- **Mitigation today:** Bash is denied in builder sessions, so only the founder
  can commit there.
- **Fix:** add `--expect-head <sha>` and refuse unless builder HEAD equals the
  recorded baseline (01bec90 today). Alternatively, re-run V4–V6 from the guard.

### R2 — MEDIUM — No whole-builder secret scan
`snapshot_builder.sh:48–52`

- **Problem:** C27 says secret scans fail closed. The snapshot excludes secrets
  by path pattern only and never runs gitleaks over the builder. A tracked file
  with an inline credential outside those patterns would enter the builder. It
  would be caught only when that file is bundled (guard 202–222).
- **Fix:** run `gitleaks detect --no-git --source <builder>` once and record the
  result. Make it a V-step on the next rebuild.

### R3 — MEDIUM — Guard result is not bound to bundle content
`bundle_guard.py:549`

- **Problem:** `BUNDLE_GUARD_OK` prints no digest. The bundle directory can
  change between the guard run and the paste.
- **Fix:** print a SHA-512 over the sorted (path, bytes) manifest, and paste
  only from the directory that produced that digest.

### R4 — MEDIUM — Builder settings file is not deny-protected
`snapshot_builder.sh:639–669`

- **Problem:** the 399 deny rules cover the main repo, T3 patterns and closure
  paths. None covers `/{dest}/.claude/**`. A builder session could propose an
  Edit or Write that removes `Bash` from the deny list. Under
  `defaultMode: "default"` that edit prompts the founder (C22), so it is not
  silent.
- **UNVERIFIED:** whether Claude Code already special-cases its own settings
  files.
- **Fix:** add `Edit(//{dest}/.claude/**)` and `Write(//{dest}/.claude/**)`, and
  have V7 require them.

### R5 — LOW — Settings-key support is a substring check
`snapshot_builder.sh:138–143`

- **Problem:** the check confirms each key string appears somewhere in the
  `claude` binary. That does not prove the key is a recognised, enforced
  setting. V7 (805–819) then checks the file, not enforcement.
- **UNVERIFIED:** that `blockReadsOutsideWorkingDirectories` and
  `blockWritesOutsideWorkingDirectories` are honoured settings keys. The
  reviewer did not confirm them against the official schema, and will not
  assert them from memory (D147).
- **Fix:** run a behavioural test. In a builder session, attempt a Read of a
  main-repo file and observe denial.

### R6 — LOW — REPO path is not character-validated
`snapshot_builder.sh:110` validates DEST only.

- **Problem:** the main repo path contains a space, so the deny rules read
  `Read(//data/Omen/AI_Projects/Harmos AI/**)`.
- **UNVERIFIED:** that the rule parser matches across the space. The R5
  behavioural test covers this.

### R7 — LOW — Battery fails open if the drift test crashes
`test_bundle_guard.sh:265`

- **Problem:** `DRIFT_OUT=$(...) || true`. If test_closure_drift.py crashes
  (heredoc not found, import error), it emits no PASS/FAIL lines. The battery
  then prints "24 passed, 0 failed" and exits 0.
- **Today:** the 34 total shows the drift test ran.
- **Fix:** propagate its exit code, or assert the expected total.

### R8 — LOW — Name patterns are case-sensitive and Python-only
`snapshot_builder.sh:43–47`; `bundle_guard.py:22–26`

- **Problem:** `Merkle.py`, `merkle.PY` and non-Python files with T3-indicating
  names are not matched by T3_NAMES. T3_PATHS still covers the backend
  directories by path.
- **Tracked in builder today, cloud-eligible under D152:**
  - harmos-frontend-v2/public/.well-known/security.txt
  - harmos-frontend-v2/src/components/VerifyPanel.svelte
  - harmos-frontend-v2/src/lib/verifyCopy.ts
  - harmos-frontend-v2/src/lib/verifyProof.ts
  - harmos-frontend-v2/src/routes/CitadelModule.svelte
  - harmos-frontend-v2/src/routes/bazar/w/MerkleRain.svelte
  - harmos-presenter/scripts/verify_local.sh
- **verifyProof.ts:** it re-computes an RFC 6962 Merkle path in the browser
  (LEAF_PREFIX 0x00, NODE_PREFIX 0x01). It ships to every browser, so it is
  public by construction. Whether it is T3 is a founder classification.
- **Out of scope, noted only:** verifyProof.ts declares `DIGEST_BYTES = 32`,
  while D149 moves every tree digest to SHA-512 (64 bytes).
- **Fix:** match names case-insensitively. Founder rules on the 7 files.

### R9 — LOW — Battery coverage gaps
`test_bundle_guard.sh`

- **Untested refusals:** there are no cases for FOUNDER_PATTERNS (e.g.
  `harmos-presenter/voice/`), RETIRED_PATTERNS (ledger, `*HANDOFF*`), audio or
  `.db` secret patterns, case variants, or a builder HEAD that has advanced
  (R1).
- **T3 rejection:** this is tested only against a scratch builder. The
  real-builder test was manual (F47 §3).
- **Expected count:** the total is not asserted (see R7).

### R10 — LOW — Drift test does not cover the path matcher or the build mode
`test_closure_drift.py`

- **Problem:** `compile_pattern`, `first` and `matches` are duplicated in both
  files. Only the pattern arrays are compared (test_bundle_guard.sh:233–263).
  The matchers' behaviour is not.
- **Build-mode gap:** the drift cases run `package_closure` with
  `source=None`. The real build calls it with `source=head_py`
  (snapshot_builder.sh:561), so the source-aware path is not drift-tested.

### R11 — INFO — Closure is static
Imports by `importlib`, `__import__` or string reference (uvicorn
`"mod:app"`, alembic) are not seen. This cannot leak T3 content, because T3 is
absent from the builder. It can leave builder code that references T3 by
string or does not run.

### R12 — INFO — Dead and duplicate code
- `PKG_ROOTS` is defined twice in snapshot.py (lines 291 and 294) and is unused
  in both files.
- `is_forbidden_part` is unused in snapshot.py (187).
- `exp_set` is unused (test_closure_drift.py:94).
- The extracted snapshot tempfile is never removed (test_closure_drift.py:24).

### R13 — INFO — Main-inside-builder is not refused
`bundle_guard.py:146` refuses a builder inside main, not main inside the
builder. This is not reachable with the current paths.

## 6. Status against the ledger C21 conditions

| Condition (source) | Evidence | State |
|---|---|---|
| Real sanitized repo (D146 §4, D148 §4) | builder HEAD 01bec90; F46; audit report §4 | MET, recorded in F46 |
| Guard rejects T3 with non-zero exit (D146 §4, D148 §4) | F47 §3 | MET, recorded in F47 |
| Founder battery all PASS (checklist step 8) | F47 §2, 34/0 | MET, recorded in F47 |
| V1–V7 PASS, closure 0 forbidden, one SANITIZED_BUILDER_OK (step 8) | audit report §4; F48 | MET, recorded in F48 |
| Independent T3_ABSENT, NO_ALTERNATES (step 8) | F46 §5; re-run 2026-11-15 | MET |
| Full script review (D148 §4) | this document | AWAITING FOUNDER SIGNATURE |

## 7. Founder signature

Signature means the founder has read this review. It is not a C21 lift.

    Reviewed by:  Wali Ahmad (founder), signed by instruction in session
    Date:         2026-11-15
    Disposition per finding (fix-before-lift / fix-after / accept):
      R1 fix-after       R2 fix-before-lift   R3 fix-after
      R4 fix-after       R5 fix-before-lift   R6 fix-before-lift
      R7 fix-after       R8 fix-after         R9 fix-after
      R10 fix-after      R11–R13 accept
    Fix-before-lift items need no script change. Each is satisfied by one
    check run by the founder:
      R2:    gitleaks over the whole builder, rc=0 and no findings
      R5/R6: canary Read of a main-repo file from a builder session is denied
    R8 ruling: none of the 7 named files is T3. They stay cloud-eligible
    under D152. Case-insensitive name patterns are fix-after.

## 8. Addendum, 2026-11-15, after signature: deny-rule diagnosis corrected

Status: added after the founder signed. The founder should initial it.

### 8.1 What happened
1. **Founder report.** The founder reported a builder-session startup warning,
   "Deny rule Write(...) never matches · use Edit(...)", shown for about 40
   paths. The founder diagnosed every rule path as malformed because of the
   leading `//`. The founder directed a fix to "canonical paths", a finding,
   and a re-run of the battery and negative guard.
2. **Reviewer paused.** The reviewer did not change `//` to `/`. Per D147, no
   claim from memory, the reviewer first checked the official Claude Code
   docs. These were fetched via a docs sub-agent; the reviewer did not fetch
   them directly.
   - https://code.claude.com/docs/en/permissions, "How path patterns match":
     "`//path` | Absolute path from filesystem root" and "`/path` | Path
     relative to the settings source". Also: "A pattern like
     `/Users/alice/file` isn't an absolute path. The single leading slash
     anchors at the settings source, not the filesystem root. Use
     `//Users/alice/file` for absolute paths."
   - Same page: "`Edit` rules apply to all built-in tools that edit files."
     and "`Write`, `NotebookEdit`, or legacy `MultiEdit`: use `Edit(docs/**)`
     in place of `Write(docs/**)`."
3. **What the proposed fix would have done.** Changing `//data/...` to
   `/data/...` would have anchored every rule at the builder's working
   directory. All six main-repo deny rules would then stop matching the main
   repo. The proposed fix would have opened the main repo to builder sessions.
4. **No edit was made.** The reviewer made a byte-identical backup copy of
   snapshot_builder.sh, then stood down on the founder's correction. The backup
   was removed after `cmp` confirmed it was identical. The script hash is still
   a65f7360897bf2ac179db6d42e53f993. The battery and negative guard were not
   re-run, and no ledger finding was written.
5. **Founder correction.** The founder corrected the diagnosis: `//` is correct,
   and the Write rules are redundant. This is recorded here at the founder's
   instruction.

### 8.2 New finding

**R14 — LOW, cosmetic — 132 path-scoped `Write(...)` deny rules are inert.**
`snapshot_builder.sh:645, 653, 809, 823, 828`

Measured in the builder settings: 399 rules, which are Bash, WebFetch and
WebSearch plus 132 each of Read, Edit and Write.

- **Not a hole.** Each Write rule has a matching Edit rule for the same path,
  and per the docs Edit rules govern the Write tool.
- **Disposition:** fix-after, by founder ruling. Drop the Write rules and their
  V7 requirement in the next script revision. That revision triggers the D156
  §3 re-review.
- **UNVERIFIED:** the correction also says "a Read deny also blocks writes".
  The fetched docs do not state this. Write coverage is attributed to the Edit
  rules, which are documented.

### 8.3 R5 and R6 updated
- **R5 settings keys.** `blockReadsOutsideWorkingDirectories`
  (v2.1.257 or later) and `blockWritesOutsideWorkingDirectories`
  (v2.1.314 or later) are documented in
  https://code.claude.com/docs/en/settings-reference. The installed version is
  2.1.325 (Claude Code). The doubt about whether the keys exist is resolved.
  Whether they are enforced in the builder still rests on the canary test.
- **R6 space in path.** Spaces are not documented. The docs example
  `Edit(./Finance (2024)/**)` shows an unescaped space in a rule. The canary
  test decides.
- **Read deny scope.** Read deny rules apply to Grep and Glob "best-effort",
  per the docs. The canary's search probe tests exactly this.

### 8.4 Disposition changes
| Item | Before | Now |
|---|---|---|
| R14 | — | fix-after (new) |
| R5 / R6 | fix-before-lift | still fix-before-lift; status PENDING, gated on the canary test only |
| R2 | fix-before-lift | unchanged; still PENDING the whole-builder gitleaks output |

    Founder initials for §8: W.A.   Date: 2026-11-15
    R14 confirmed by founder: accept as cosmetic, fix-after.
    R5/R6 MET 2026-11-15 by the canary test, recorded in D156 §2k.
    R2 MET 2026-11-15 by the whole-builder gitleaks scan, recorded in D156 §2j.
