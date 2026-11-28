"""The tree service serves exactly what anchor_epoch.py commits (ledger D158 §5).

Every root here is recomputed independently from lib.epoch primitives and from
the same SQL the anchor script runs, so a drift between the screen's trees and
the anchored root fails this module.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from harmos.lib import epoch
from harmos.services import trees_service as ts

DAY_A = 20261113
DAY_B = 20261114


def _digest(tag: str) -> str:
    return hashlib.sha512(tag.encode()).hexdigest()


def _ts(day: int, seconds: int) -> float:
    start, _ = ts.utc_bounds(day)
    return start + seconds


@pytest.fixture()
def db_file(tmp_path: Path) -> Path:
    path = tmp_path / "trees.db"
    engine = sa.create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        conn.execute(sa.text("CREATE TABLE ask_receipts (receipt_id TEXT, receipt_hash TEXT, created_at REAL)"))
        conn.execute(sa.text("CREATE TABLE epoch_anchors (anchor_id TEXT, epoch_day INT, merkle_root TEXT, "
                             "status TEXT, block_height INT, submitted_at REAL)"))
        conn.execute(sa.text("CREATE TABLE citadel_keys (key_id TEXT)"))
        rows = [("r-a1", _digest("a1"), _ts(DAY_A, 10)), ("r-a2", _digest("a2"), _ts(DAY_A, 86399)),
                ("r-a3", _digest("a3"), _ts(DAY_A, 500)), ("r-b1", _digest("b1"), _ts(DAY_B, 0))]
        for row in rows:
            conn.execute(sa.text("INSERT INTO ask_receipts VALUES (:a, :b, :c)"),
                         {"a": row[0], "b": row[1], "c": row[2]})
    return path


def _run(db_file: Path, coro_fn):
    async def go():
        engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
        async with AsyncSession(engine) as session:
            result = await coro_fn(session)
        await engine.dispose()
        return result
    return asyncio.run(go())


def test_day_root_equals_the_anchor_scripts_root(db_file: Path) -> None:
    out = _run(db_file, lambda s: ts.trees(s, DAY_A))
    expected = epoch.epoch_root(sorted([_digest("a1"), _digest("a2"), _digest("a3")]))
    assert out["day"]["size"] == 3
    assert out["day"]["root"] == expected
    assert [leaf["digest"] for leaf in out["day"]["leaves"]] == sorted(
        [_digest("a1"), _digest("a2"), _digest("a3")])
    # Default: receipt_id NOT in leaves (privacy doctrine)
    assert "receipt_id" not in str(out["day"]["leaves"]), "receipt ids must never be listed by default"
    # Opt-in: receipt_id IS in leaves when include_receipt_ids=True
    out_optin = _run(db_file, lambda s: ts.trees(s, DAY_A, include_receipt_ids=True))
    assert "receipt_id" in str(out_optin["day"]["leaves"]), "receipt ids must be listed when opted in"


def test_checkpoint_log_is_day_ordered_and_domain_separated(db_file: Path) -> None:
    out = _run(db_file, lambda s: ts.trees(s, None))
    root_a = epoch.epoch_root(sorted([_digest("a1"), _digest("a2"), _digest("a3")]))
    root_b = epoch.epoch_root([_digest("b1")])
    leaves = [epoch.checkpoint_leaf(DAY_A, root_a), epoch.checkpoint_leaf(DAY_B, root_b)]
    assert out["epoch_day"] == DAY_B, "default day is the latest day with receipts"
    assert out["checkpoint"]["size"] == 2
    assert out["checkpoint"]["root"] == epoch.root_at_size(leaves, 2)
    assert leaves[0] != epoch.leaf_hash(bytes.fromhex(root_a)).hex(), "checkpoint leaf is its own family"


def test_registry_is_reported_unavailable_with_its_reason(db_file: Path) -> None:
    out = _run(db_file, lambda s: ts.trees(s, DAY_A))
    assert out["registry"]["available"] is False
    assert "Section 9 item 10" in out["registry"]["reason"] and "D-19" in out["registry"]["reason"]
    assert out["registry"]["root"] is None


def test_receipt_proof_walks_leaf_day_checkpoint_and_each_step_verifies(db_file: Path) -> None:
    proof = _run(db_file, lambda s: ts.receipt_proof(s, "r-a2"))
    assert proof["day"]["verified"] is True and proof["checkpoint"]["verified"] is True
    assert epoch.root_from_path(proof["leaf"]["digest"], proof["day"]["index"],
                                proof["day"]["size"], proof["day"]["path"]) == proof["day"]["root"]
    assert proof["checkpoint"]["leaf"] == epoch.checkpoint_leaf(DAY_A, proof["day"]["root"])
    assert proof["anchor"] is None, "nothing is anchored; the proof must not pretend otherwise"
    tampered = list(proof["day"]["path"])
    tampered[0] = "00" * 64
    assert not epoch.verify_inclusion(proof["leaf"]["digest"], proof["day"]["index"],
                                      proof["day"]["size"], tampered, proof["day"]["root"])


def test_unknown_receipt_is_a_lookup_error(db_file: Path) -> None:
    with pytest.raises(ts.TreeLookupError):
        _run(db_file, lambda s: ts.receipt_proof(s, "nope"))


def test_empty_day_is_an_honest_empty_tree(db_file: Path) -> None:
    out = _run(db_file, lambda s: ts.trees(s, 20261101))
    assert out["day"]["size"] == 0 and out["day"]["root"] is None and out["day"]["leaves"] == []


def test_utc_bounds_match_the_anchor_script() -> None:
    import importlib.util
    path = Path(__file__).resolve().parents[1] / "scripts" / "anchor_epoch.py"
    spec = importlib.util.spec_from_file_location("anchor_epoch_for_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for day in (DAY_A, 20240229, 20261231):
        assert ts.utc_bounds(day) == module._utc_bounds(day)
    assert ts.epoch_day_of(ts.utc_bounds(DAY_A)[1] - 0.001) == DAY_A
    assert ts.epoch_day_of(ts.utc_bounds(DAY_A)[1]) == DAY_A + 1


def test_log_inclusion_path_verifies_at_every_position() -> None:
    leaves = [_digest(f"leaf-{i}") for i in range(7)]
    root = epoch.root_at_size(leaves, 7)
    for i, leaf in enumerate(leaves):
        assert epoch.verify_inclusion(leaf, i, 7, epoch.log_inclusion_path(leaves, i), root)
    with pytest.raises(epoch.LeafCountError):
        epoch.log_inclusion_path(leaves, 7)


def test_route_is_mounted() -> None:
    from harmos.main import app
    paths = set(app.openapi()["paths"])
    assert "/v1/trees" in paths and "/v1/trees/proof/{receipt_id}" in paths


def test_the_consistency_route_is_mounted() -> None:
    from harmos.main import app
    assert "/v1/trees/consistency" in set(app.openapi()["paths"])


def test_a_day_with_an_anchor_reports_it(db_file: Path) -> None:
    import sqlite3
    with sqlite3.connect(db_file) as conn:
        conn.execute("INSERT INTO epoch_anchors VALUES (?, ?, ?, ?, ?, ?)",
                     ("anc-1", DAY_A, "ff", "SUBMITTED", 42, 1.0))
    out = _run(db_file, lambda s: ts.trees(s, DAY_A))
    assert out["day"]["anchor"]["anchor_id"] == "anc-1"
    assert out["day"]["anchor"]["status"] == "SUBMITTED"


def test_a_day_without_an_anchor_reports_none(db_file: Path) -> None:
    assert _run(db_file, lambda s: ts.trees(s, DAY_A))["day"]["anchor"] is None


def test_a_receipt_proof_verifies_at_every_position(db_file: Path) -> None:
    for receipt in ("r-a1", "r-a2", "r-a3"):
        proof = _run(db_file, lambda s, r=receipt: ts.receipt_proof(s, r))
        assert proof["day"]["verified"] is True
        assert proof["checkpoint"]["verified"] is True


def test_the_registry_reports_the_registered_key_count(db_file: Path) -> None:
    out = _run(db_file, lambda s: ts.trees(s, DAY_A))
    assert isinstance(out["registry"]["keys_registered"], int)
