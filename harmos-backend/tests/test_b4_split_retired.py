"""B-4 regression gate: the retired revenue split stays retired.

Fails if the split columns, the fee_split accessor, or the split response
fields return to the model, the response schemas, or the migration chain.
Imports no P0-open module.
"""

from __future__ import annotations

import ast
from pathlib import Path

from pydantic import BaseModel

from harmos.models import bazar as bazar_models
from harmos.schemas import bazar as bazar_schemas

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_VERSIONS = _BACKEND_ROOT / "migrations" / "versions"
_HEAD = "0016_legacy_receipt_checkpoints"
_RETIRED_COLUMNS = ("split_owner_pct", "split_treasury_pct", "split_network_pct")
_RETIRED_FIELDS = (
    "fee_split",
    "projected_owner_usd",
    "projected_treasury_usd",
    "projected_network_usd",
)


def test_realm_model_has_no_split_columns() -> None:
    """Assert the realm table has none of the retired split columns.

    Args:
        None.

    Returns:
        None.

    Raises:
        AssertionError: If a retired column is still mapped.
    """
    columns = {c.name for c in bazar_models.BazarRealmModel.__table__.columns}
    for name in _RETIRED_COLUMNS:
        assert name not in columns, name


def test_realm_model_has_no_fee_split_accessor() -> None:
    """Assert the realm model no longer exposes fee_split.

    Args:
        None.

    Returns:
        None.

    Raises:
        AssertionError: If the fee_split attribute is still present.
    """
    assert not hasattr(bazar_models.BazarRealmModel, "fee_split")


def test_response_schemas_carry_no_split_fields() -> None:
    """Assert no bazar response schema declares a retired split field.

    Args:
        None.

    Returns:
        None.

    Raises:
        AssertionError: If any schema declares a retired field.
    """
    for obj in vars(bazar_schemas).values():
        if (isinstance(obj, type) and issubclass(obj, BaseModel)
                and obj.__module__ == bazar_schemas.__name__):
            fields = getattr(obj, "model_fields", None) or obj.__fields__
            for name in _RETIRED_FIELDS:
                assert name not in fields, f"{obj.__name__}.{name}"


def test_alembic_head_is_0016() -> None:
    """Assert the migration chain has exactly one head, at 0016.

    Args:
        None.

    Returns:
        None.

    Raises:
        AssertionError: If the single head is not 0016_legacy_receipt_checkpoints.
    """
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