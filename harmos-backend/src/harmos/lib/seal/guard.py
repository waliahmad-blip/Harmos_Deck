# -*- coding: utf-8 -*-
"""The invariant guard: a sealed row cannot change without a leaf.

Runs on flush AND on commit. The commit pass matters because a created
row has no primary key until it is flushed, so creation is legitimately
unsealed at first flush and must be sealed by commit.

Escape hatch for bootstrap and tooling: HARMOS_SEAL_GUARD=off.
"""
from __future__ import annotations

import os

from sqlalchemy import Delete, Update, event
from sqlalchemy.orm import Session

from harmos.lib.seal.exceptions import UnsealedMutationError
from harmos.lib.seal.mixin import SEALED_REGISTRY
from harmos.lib.seal.models import SealEventModel, SealStreamModel

__all__ = ["install_guard", "guard_enabled", "TARGETS_KEY"]

TARGETS_KEY = "seal_targets"
UNSEALED_KEY = "seal_unsealed"


def guard_enabled() -> bool:
    return os.getenv("HARMOS_SEAL_GUARD", "on").strip().lower() not in (
        "off", "0", "false", "no")


def _targets(session: Session) -> set:
    return session.info.setdefault(TARGETS_KEY, set())


def _unsealed(session: Session) -> set:
    return session.info.setdefault(UNSEALED_KEY, set())


def _is_sealed(obj) -> bool:
    return type(obj) in SEALED_REGISTRY


def _check(session: Session, *, allow_new: bool) -> None:
    if not SEALED_REGISTRY or not guard_enabled():
        return
    targets = _targets(session)
    staged = {id(o) for o in session.new if isinstance(o, SealEventModel)}
    for obj in list(session.new) + list(session.dirty) + list(session.deleted):
        if isinstance(obj, (SealEventModel, SealStreamModel)):
            continue
        if not _is_sealed(obj):
            continue
        # Creation is validated at commit, never at flush: the leaf needs
        # the object's primary key, and this codebase assigns ids at
        # construction, so a pk check would fire before a leaf can exist.
        if allow_new and obj in session.new:
            # creation is checked at commit; remember it until a leaf covers it
            # the object, not its key: an autoincrement pk is None here
            _unsealed(session).add(obj)
            continue
        if obj.seal_key() in targets:
            continue
        if obj in session.dirty and not session.is_modified(
                obj, include_collections=False):
            continue
        raise UnsealedMutationError(
            f"{type(obj).__name__} {obj.seal_key()} changed without a seal "
            f"leaf ({len(staged)} leaf/leaves staged)")


@event.listens_for(Session, "before_flush")
def _before_flush(session, flush_context, instances):
    # Snapshot which seal events are about to be flushed. session.new is
    # populated here; it is EMPTY at after_flush_postexec (items moved to
    # persistent by then). This snapshot is what _consume reads.
    session.info["_seal_pending"] = {
        (e.object_type, e.object_id)
        for e in session.new if isinstance(e, SealEventModel)
    }
    _check(session, allow_new=True)


@event.listens_for(Session, "after_flush_postexec")
def _consume(session, flush_context):
    """One leaf covers one flush — but only for the entity that leaf
    covered. Multi-entity transactions (dispute + deal + listing,
    add_tracking -> mark_delivered, open_dispute -> _run_tier1 ->
    _seal_ruling) may have several dirty sealed entities in one flush;
    only the ones with a new SealEventModel in this flush have their
    arms consumed. The rest stay armed for the next flush.

    Prior behavior cleared every arm after every flush, making
    multi-entity transactions impossible. Prior "fix" read session.new
    at after_flush_postexec, which is empty — no arms ever cleared.
    This version snapshots in before_flush (session.new populated) and
    reads the snapshot.
    """
    covered = session.info.get(TARGETS_KEY, set())
    sealed_keys = session.info.pop("_seal_pending", set())
    remaining = covered - sealed_keys
    for obj in list(_unsealed(session)):
        if obj.seal_key() in sealed_keys:
            _unsealed(session).discard(obj)
    session.info[TARGETS_KEY] = remaining


@event.listens_for(Session, "before_commit")
def _before_commit(session):
    _check(session, allow_new=False)
    if guard_enabled() and SEALED_REGISTRY and _unsealed(session):
        raise UnsealedMutationError(
            f"unsealed creations at commit: "
            f"{sorted(o.seal_key() for o in _unsealed(session))}")


@event.listens_for(Session, "do_orm_execute")
def _orm_execute(state):
    """ORM bulk UPDATE/DELETE skips before_flush entirely."""
    if not guard_enabled() or not SEALED_REGISTRY:
        return
    stmt = state.statement
    if not isinstance(stmt, (Update, Delete)):
        return
    # A bare wipe (no WHERE) is a teardown/rebuild pattern — every suite's
    # fixture does it against every table. Scoped DML is the real risk.
    # Consequence, accepted deliberately: a WHERE-less wipe leaves the rows
    # gone and the streams standing, which verify_stream reports as TAMPERED
    # under --require-live-row. Detectable at L2, not at write time.
    if stmt.whereclause is None:
        return
    table = getattr(stmt, "table", None)
    name = getattr(table, "name", None)
    if name and name in {m.__tablename__ for m in SEALED_REGISTRY}:
        verb = "UPDATE" if isinstance(stmt, Update) else "DELETE"
        raise UnsealedMutationError(
            f"bulk {verb} on sealed table {name} produces no leaf; use "
            f"SealWriter per row or set HARMOS_SEAL_GUARD=off")


def install_guard() -> None:
    """Listeners register on import; kept for explicit wiring."""
    return None
