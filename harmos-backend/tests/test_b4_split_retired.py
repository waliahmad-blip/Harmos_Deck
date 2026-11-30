"""B-4 regression gate: the retired revenue split stays retired.

Fails if the split columns, the fee_split accessor, or the split response
fields return to the model, the response schemas, or the migration chain.
The retirement itself lives in 0015; nothing after it may re-add a column.
"""

from __future__ import annotations

import pathlib

import ast
import re
from pathlib import Path

from pydantic import BaseModel

from harmos.models import bazar as bazar_models
from harmos.schemas import bazar as bazar_schemas

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_VERSIONS = _BACKEND_ROOT / "migrations" / "versions"
# The current alembic head. MOVE THIS whenever a migration is added —
# the test asserts exactly one head and that it equals this.
def _migration_head() -> str:
    """The chain's head, read from the scripts rather than typed.

    A hardcoded head goes stale the moment a migration lands, and the failure
    it produces (a stamp mismatch) looks like a broken chain when the chain is
    fine.
    """
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    root = pathlib.Path(__file__).resolve().parents[1]
    config = Config()
    config.set_main_option("script_location", str(root / "migrations"))
    head = ScriptDirectory.from_config(config).get_current_head()
    assert head, "the migration chain has no head"
    return head


_HEAD = _migration_head()
_RETIRE_REVISION = 15
_RETIRED_COLUMNS = ("split_owner_pct", "split_treasury_pct", "split_network_pct")
_RETIRED_FIELDS = (
    "fee_split",
    "projected_owner_usd",
    "projected_treasury_usd",
    "projected_network_usd",
)


def _version_number(path: Path) -> int | None:
    match = re.match(r"(\d+)", path.name)
    return int(match.group(1)) if match else None


def test_realm_model_has_no_split_columns() -> None:
    columns = {c.name for c in bazar_models.BazarRealmModel.__table__.columns}
    for name in _RETIRED_COLUMNS:
        assert name not in columns, name


def test_realm_model_has_no_fee_split_accessor() -> None:
    assert not hasattr(bazar_models.BazarRealmModel, "fee_split")


def test_response_schemas_carry_no_split_fields() -> None:
    for obj in vars(bazar_schemas).values():
        if (isinstance(obj, type) and issubclass(obj, BaseModel)
                and obj.__module__ == bazar_schemas.__name__):
            fields = getattr(obj, "model_fields", None) or obj.__fields__
            for name in _RETIRED_FIELDS:
                assert name not in fields, f"{obj.__name__}.{name}"


def test_the_retirement_migration_drops_all_three_columns() -> None:
    text = (_VERSIONS / "0015_retire_revenue_split.py").read_text(encoding="utf-8")
    for name in _RETIRED_COLUMNS:
        assert f'drop_column("{name}")' in text, name


def test_no_migration_after_the_retirement_re_adds_a_split_column() -> None:
    offenders = []
    for path in sorted(_VERSIONS.glob("*.py")):
        number = _version_number(path)
        if number is None or number <= _RETIRE_REVISION:
            continue
        text = path.read_text(encoding="utf-8")
        for name in _RETIRED_COLUMNS:
            if name in text:
                offenders.append(f"{path.name}:{name}")
    assert not offenders, offenders


def test_alembic_head_is_current() -> None:
    revisions: set[str] = set()
    downs: set[str] = set()
    for path in _VERSIONS.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, ast.Assign):
                continue
            if not isinstance(node.targets[0], ast.Name):
                continue
            name = node.targets[0].id
            if name == "revision":
                revisions.add(ast.literal_eval(node.value))
            elif name == "down_revision":
                value = ast.literal_eval(node.value)
                if isinstance(value, str):
                    downs.add(value)
                elif isinstance(value, tuple):
                    downs.update(value)
    assert revisions - downs == {_HEAD}
