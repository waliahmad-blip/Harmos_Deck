"""P0-01 regression guard: fails if any of the three closed merkle.py defects returns.

Ledger §31 closes a P0 row only when "a test exists that FAILS if the defect
returns" (condition 3). The P0-01 row (ledger L2018) was marked CLOSED on
2026-11-10, but its guard, check_schema_matches_migrations(), lives in
merkle.py's own self-test registry, which no pytest module collected
(audit 2026-11-15). This module is that missing collected test.

The three defects the row names:
  1. Swallowing handlers. D70 §2-6 retired them only because every one sits
     in a check_* self-test or in __del__, none on a production path. The
     guard: a handler that swallows an exception (body is only pass, continue
     or ...) may appear only inside a check_* function or __del__.
  2. Duplicate schema DDL, deleted by e8af43b. The guard: merkle.py holds no
     CREATE TABLE text, and check_schema_matches_migrations() passes and does
     not skip.
  3. The 226-line critical function. The guard: no function in merkle.py
     exceeds the D122 80-line ceiling.

merkle.py is read as source text and parsed with ast. Nothing here edits it.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

MERKLE = Path(__file__).resolve().parents[1] / "src" / "harmos" / "lib" / "merkle.py"
FUNCTION_CEILING = 80  # D122
SWALLOW_ALLOWED = ("check_",)  # D70 §2-6, plus __del__ below
# F49 item 9: _record and _record_time swallowed with `return None`. Fixed
# 2026-11-15 under the founder's T3 authorization (ledger D158 §4); they now
# raise TelemetryError. The exception list is empty and must stay empty.
PENDING_RULING: frozenset[str] = frozenset()
_DDL = re.compile(r"\bCREATE\s+(?:(?:TEMP|TEMPORARY|VIRTUAL|UNIQUE)\s+)*(?:TABLE|INDEX|VIEW|TRIGGER)\b", re.I)


@pytest.fixture(scope="module")
def tree() -> ast.Module:
    assert MERKLE.is_file(), f"{MERKLE} is missing"
    return ast.parse(MERKLE.read_text(encoding="utf-8"), filename=str(MERKLE))


def _functions(tree: ast.Module):
    return [n for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


def _swallows(handler: ast.ExceptHandler) -> bool:
    """True when the handler discards the exception without acting on it."""
    def inert(stmt: ast.stmt) -> bool:
        if isinstance(stmt, (ast.Pass, ast.Continue)):
            return True
        if isinstance(stmt, ast.Return):  # `return` / `return None` discards it too
            return stmt.value is None or (isinstance(stmt.value, ast.Constant)
                                          and stmt.value.value is None)
        return (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)
                and stmt.value.value is Ellipsis)
    return all(inert(s) for s in handler.body)


def test_defect_3_no_function_over_the_d122_ceiling(tree: ast.Module) -> None:
    over = sorted(
        (f"{fn.name} at line {fn.lineno}: {fn.end_lineno - fn.lineno + 1} lines")
        for fn in _functions(tree)
        if fn.end_lineno - fn.lineno + 1 > FUNCTION_CEILING)
    assert over == [], f"functions over {FUNCTION_CEILING} lines: {over}"


def test_defect_1_swallowing_handlers_only_in_self_tests_or_del(tree: ast.Module) -> None:
    offenders: list[str] = []
    for fn in _functions(tree):
        allowed = (fn.name.startswith(SWALLOW_ALLOWED) or fn.name == "__del__"
                   or fn.name in PENDING_RULING)
        # Only handlers directly in this function's body count; a nested function
        # is judged by its own name when the outer loop reaches it.
        stack = list(ast.iter_child_nodes(fn))
        while stack:
            node = stack.pop()
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                continue
            if isinstance(node, ast.ExceptHandler) and _swallows(node) and not allowed:
                offenders.append(f"{fn.name} at line {node.lineno}")
            stack.extend(ast.iter_child_nodes(node))
    assert offenders == [], f"exception swallowed on a non-self-test path: {sorted(set(offenders))}"


def test_defect_2_no_schema_ddl_in_merkle(tree: ast.Module) -> None:
    ddl = [n.lineno for n in ast.walk(tree)
           if isinstance(n, ast.Constant) and isinstance(n.value, str)
           and _DDL.search(n.value)]
    assert ddl == [], f"schema DDL is back in merkle.py at lines {ddl}; migration 0007 is the only authority"


def test_defect_2_schema_self_check_passes_and_does_not_skip() -> None:
    from harmos.lib.merkle import check_schema_matches_migrations

    result = check_schema_matches_migrations()
    assert not result.startswith("skipped"), f"the schema guard did not run: {result}"
    assert "citadel_keys" in result, result


def test_the_guards_can_fail() -> None:
    """Each AST guard fires on a synthetic module, so a green run is not vacuous."""
    bad = ast.parse(
        "def production():\n"
        "    try:\n        x = 1\n    except Exception:\n        pass\n"
        "SQL = 'create\\n  virtual table citadel_keys using fts5(x)'\n"
        "def prod2():\n    try:\n        x = 1\n    except ValueError:\n        return None\n"
        "def long():\n" + "    y = 1\n" * FUNCTION_CEILING)
    with pytest.raises(AssertionError):
        test_defect_1_swallowing_handlers_only_in_self_tests_or_del(bad)
    with pytest.raises(AssertionError):
        test_defect_2_no_schema_ddl_in_merkle(bad)
    with pytest.raises(AssertionError):
        test_defect_3_no_function_over_the_d122_ceiling(bad)


# ── F49 item 9 regression: telemetry fails loud, including around signing ──

class _BrokenMetric:
    _name = "broken_probe"

    def labels(self, **_labels):
        raise RuntimeError("labels exploded")

    def observe(self, _value):
        raise RuntimeError("observe exploded")


def test_record_raises_telemetry_error_never_swallows() -> None:
    from harmos.lib import merkle

    with pytest.raises(merkle.TelemetryError, match="broken_probe"):
        merkle._record(_BrokenMetric(), outcome="probe")
    with pytest.raises(merkle.TelemetryError, match="observe"):
        merkle._record_time(_BrokenMetric(), 0.001)


def test_null_metric_stays_a_silent_no_op() -> None:
    from harmos.lib import merkle

    assert merkle._record(merkle._NullMetric(), outcome="probe") is None
    assert merkle._record_time(merkle._NullMetric(), 0.001) is None


def test_ml_dsa_sign_fails_loud_when_its_timing_metric_breaks(monkeypatch) -> None:
    """The sign call itself surfaces the telemetry failure; it does not return
    a signature while the record of that signing is silently lost."""
    from harmos.lib import merkle

    signer = merkle.PQCSigner(seed_hex="11" * 32)
    assert len(signer.sign(b"control")) == merkle.SIGNATURE_BYTES * 2
    monkeypatch.setattr(merkle, "_SIGN_SECONDS", _BrokenMetric())
    with pytest.raises(merkle.TelemetryError):
        signer.sign(b"payload")


@pytest.mark.parametrize("ddl", [
    "create table t(x int)",
    "CREATE UNIQUE INDEX i ON t(x)",
    "create virtual table v using fts5(x)",
    "Create Temp View w as select 1",
])
def test_the_ddl_regex_catches_every_form(ddl):
    assert _DDL.search(ddl)


@pytest.mark.parametrize("text", ["def f(): pass", "select 1", "CREATEsomething"])
def test_the_ddl_regex_ignores_non_ddl(text):
    assert not _DDL.search(text)


def test_the_swallow_detector_ignores_a_handler_that_acts():
    acted = ast.parse(
        "def production():\n"
        "    try:\n        x = 1\n    except Exception as exc:\n        print(exc)\n")
    assert test_defect_1_swallowing_handlers_only_in_self_tests_or_del(acted) is None


def test_the_swallow_detector_flags_an_ellipsis_body():
    ellipsis_body = ast.parse(
        "def production():\n"
        "    try:\n        x = 1\n    except Exception:\n        ...\n")
    with pytest.raises(AssertionError):
        test_defect_1_swallowing_handlers_only_in_self_tests_or_del(ellipsis_body)
