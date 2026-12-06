# Numerical and test findings — 2026-12-06

**Status:** permanent record. Every finding here cost a debugging cycle.
Read this before writing a test, a tolerance, or a commit message.

---

## 1. CATASTROPHIC CANCELLATION IN KUN WITNESS VERIFICATION

**The number:** `residual / float64_epsilon = 11,796,480`.

**The constraint:** the real part of a complex product at d=4, gen=743934.
The terms `t = a_re * b_re` and `t = a_im * b_im` are each up to
**22.6 million** (rho max |entry| = 4760). Their difference is O(1). The
residual is 2.6e-09, which is exactly `22.6e6 * 2.22e-16`.

**What this is:** catastrophic cancellation. The condition number of the
constraint is 22.6 million. The residual is at the float64 noise floor for
the term magnitudes.

**What this is NOT:** accumulation. A ratio of 1–100 to epsilon is normal
accumulation. 11.8 million is a condition number.

**The correct tolerance:** the backward-error bound. A linear constraint's
residual is bounded by `epsilon * sum(|coef * value|)`, not by
`epsilon * |result|`. The scale must be computed from the terms.

**The wrong fixes, tried and rejected:**
- Absolute tolerance `abs(a-b) <= tol` — fails when terms are large.
- Relative tolerance `abs(a-b) <= tol * max(1, |a|, |b|)` — a no-op when the
  result is O(1), because `max(1, |a|, |b|) = 1`.
- A magic constant `tol * scale * 16` — works for d=4, fails for larger d or
  larger rho entries.

**The right fix:** `_close(a, b, tol, scale=sum(|coef * value|))`.

**The general rule:** when a sum of large terms cancels to a small result,
the tolerance must scale with the terms, not the result. Always.

---

## 2. THE xfail(strict=True) TRAP

A test marked `@pytest.mark.xfail(strict=True)` FAILS when it starts
passing. That is the design — it forces the pin to be removed.

**The trap:** a fix that makes the test pass turns the suite RED for the
wrong reason. The commit message says "the fix works" while the suite says
"1 failed".

**The rule:** a fix that makes a strict xfail pass must remove the pin in
the SAME commit. Not the next one. Not after the suite goes green. The pin
and the fix are one change.

---

## 3. COMMIT MESSAGES WRITTEN FROM INTENT, NOT FROM TEST RUNS

Three overstatements this session:

| Commit | Claimed | Reality |
|---|---|---|
| `29f0ec2` | "correct the real handoff" | the diff was only the stray deletion |
| `f6a880b` | "the integration test covers the seams" | the file was uncommitted and red |
| `2c65e37` | "the pinned xfail now xpasses" | the test still failed |

**The rule:** a commit message that claims a test passes must be written
after reading the test run, not from the intent. The pasted output is the
only proof.

---

## 4. NOORIX IS A SEPARATE PROJECT

The `noorix-gateway` project is **not** part of Harmos. It routes models
for Harmos and nothing else. A crash-loop in noorix's presenter or reranker
is not a Harmos gateway failure.

**The Harmos gateway is healthy:** `harmos-gateway.service` active 17h,
`NRestarts=0`, `localhost:8002 → 200`, `api.harmos.ai → 200`.

**The rule:** a noorix paste in a Harmos session is noise unless it names
`harmos-gateway.service` or `api.harmos.ai`.

---

## 5. THE TOMBSTONE RATCHET CATCHES DOCS AND TESTS

`tests/test_stage5_tombstone_ratchet.py` scans the whole tree for retired
identifiers. It catches them in **documentation** and **test files**, not
only source.

**What happened:** a new advisor prompt mentioned a retired identifier once. The ratchet
counted it. A new handoff section mentioned a retired identifier as the example of a
retired acronym. The ratchet counted that too.

**The rule:** every new file that names a retired identifier fails the
suite until the ledger carries it. The ledger entry must be in the ledger's
own shape — read an existing entry before adding one.

---

## 6. THE RUST AND PYTHON MERKLE APIs DIFFER

| Operation | Rust | Python |
|---|---|---|
| verify inclusion | `MerkleTree::verify_inclusion(...)` static | `tree.prove(i).verify(root)` |
| verify multi | `MerkleTree::verify_multi_inclusion(...)` static | `MerkleMultiProof.verify(root)` |
| root | `tree.root()` method | `tree.root` **property** |
| height | `tree.height()` method | `tree.height` **property** |

**The rule:** read the API before writing the assertion. A test written
against one and run against the other fails with `AttributeError`.

---

## 7. A TEST THAT REIMPLEMENTS THE REFERENCE IS THE SAME BUG

`test_rust_bridge_differential.py` computed `python_out` as
`sha512(0x00 || data)` — the old RFC 6962 prefix. It compared the
now-correct Rust against a hand-rolled wrong computation.

**The rule:** a differential test must call the reference function, not
reimplement it. `from harmos.lib.merkle import leaf_hash` — not
`hashlib.sha512(b"\x00" + data)`.

---

## 8. A TEST THAT USES THE FUNCTION UNDER TEST AS ITS ORACLE PROVES NOTHING

The Rust unit tests computed expected values from the same `leaf_hash` they
were testing. They passed while every leaf diverged from Python.

**The rule:** the oracle must be independent. Python's `leaf_hash` is the
oracle for Rust's `leaf_hash`. The Rust unit test is not.

---

## 9. THE MERKLE DOMAIN TAGS

| Constant | Value |
|---|---|
| `DOMAIN_LEAF` | `b"harmos/merkle/leaf/v2-sha512\x00"` |
| `DOMAIN_NODE` | `b"harmos/merkle/node/v2-sha512\x00"` |
| `DOMAIN_EMPTY` | `b"harmos/merkle/empty/v2-sha512\x00"` |

**Not** RFC 6962's `0x00`/`0x01` prefixes. **Not** `sha512(b"")` for the
empty root. The Rust used all three wrong values; every leaf, every node,
and the empty root diverged from Python.

**The rule:** a hash function's prefix is not a detail. Read the reference
implementation's constants.

---

## 10. THE HYPOTHESIS EXAMPLE DATABASE PERSISTS

A stored counterexample is replayed on every run until `.hypothesis/` is
cleared. Clearing it makes the suite green but hides the failure.

**The rule:** pin the counterexample as `xfail(strict=True)` instead of
clearing the database. The failure stays visible; the fix flips the xfail.

---

## 11. THE FULL SUITE IS NON-IDEMPOTENT ACROSS RUNS

A fixed `SQLITE_PATH` (`/tmp/ci.db`) carries state from one run into the
next. The second run inherits the first run's rows.

**The rule:** `rm -f /tmp/ci.db` before a full-suite gate run, or use a
unique path per run.

---

## 12. TWO SCRIPTS COLLIDE ON THE PUSH REF

Two scripts running concurrently against the same repo collide on the push
ref. The second one's push fails with "cannot lock ref ... is at X but
expected Y". The commits themselves are intact.

**The rule:** one script at a time against a repo. If a second must run,
it waits for the first.

---

## 13. `git diff` IN A SCRIPT OPENS A PAGER AND BLOCKS

The `(END)` is `less` waiting for a keypress. The script hangs.

**The rule:** `export GIT_PAGER=cat` at the top of every script that runs
git.

---

## 14. A STRING-REPLACE PATCH MUST INCLUDE THE EXACT INDENTATION

`#[pyo3(...)]` at column 0 never matches `    #[pyo3(...)]` at column 4.

**The rule:** collapse by line comparison, not by string match. Or include
the exact indentation.

---

## 15. AN INSERT-BEFORE-ANCHOR PATCH IS NOT IDEMPOTENT

Re-running it duplicates the line. Two `#[pyo3]` attributes on one fn is a
parse error.

**The rule:** guard every insert with a `grep -q` or a count assertion.

---

## 16. `Option<PyRef<'_, T>>` IS AN OPTIONAL ARGUMENT IN pyo3 0.22

Required params after it are ambiguous. The `#[pymethods]` macro bails and
every `#[getter]` reports "cannot find attribute" — a cascade that hides
the real error.

**The rule:** `#[pyo3(signature = (...))]` makes it required.

---

## 17. `>>` CREATES THE FILE

A heredoc append run from the repo root created a stray
`docs/collab/HANDOFF.md` that was committed. The real handoff lives at
`harmos-backend/docs/collab/HANDOFF.md`.

**The rule:** assert the target exists before appending. The handoff path
is relative to `harmos-backend/`, not the repo root.

---

## 18. ALL JOBS X IN 2s = BILLING, NOT CODE

"The job was not started because recent account payments have failed or your
spending limit needs to be increased." Every job, every workflow, 2-3s.

**The rule:** read the annotation before root-causing a test failure that
never ran. Founder action: GitHub Settings → Billing & plans.

---

## 19. A DIAGNOSTIC THAT HOLDS A REFERENCE TO THE DICT IT MUTATES

`permitted = allowed[path]["counts"]` then
`ledger["files"][path]["counts"][name] = count` mutates the same object.
The "before → after" print shows "5 → 5".

**The rule:** copy the value before mutating, or print before the
assignment.

---

## 20. A RELATIVE TOLERANCE ONLY HELPS WHEN THE VALUES ARE LARGE

If the values are O(1), `tol * max(1, |a|, |b|)` is `tol` — the same as
absolute. Scale by the term count or the term magnitudes, not by the
result magnitude, when the accumulation is the cause.

**The rule:** see finding 1. The scale is the sum of the absolute term
magnitudes.
