# -*- coding: utf-8 -*-
"""SealedEntityMixin — the declaration half of the seal.

A model inheriting this says: my mutations must produce a leaf. The
guard enforces it; the writer produces it. Registration is automatic on
subclassing, so the registry cannot drift from the classes.
"""
from __future__ import annotations

from typing import Any, ClassVar, Dict, Mapping, Type

from harmos.lib.seal.envelope import NONE_MARKER as NONE, PLANES

__all__ = ["SealedEntityMixin", "SEALED_REGISTRY", "sealed_classes"]

SEALED_REGISTRY: set[Type[Any]] = set()


def sealed_classes() -> set[Type[Any]]:
    return set(SEALED_REGISTRY)


class SealedEntityMixin:
    """Subclass, declare the three class vars, implement the three hooks."""

    __seal_plane__: ClassVar[str] = ""
    __seal_object_type__: ClassVar[str] = ""
    __seal_state_version__: ClassVar[int] = 1

    def __init_subclass__(cls, **kw: Any) -> None:
        super().__init_subclass__(**kw)
        plane = getattr(cls, "__seal_plane__", "")
        if not plane or "__tablename__" not in cls.__dict__:
            return  # abstract intermediate
        if plane not in PLANES:
            raise TypeError(f"{cls.__name__}: unknown seal plane {plane!r}")
        if not getattr(cls, "__seal_object_type__", ""):
            raise TypeError(f"{cls.__name__}: __seal_object_type__ is empty")
        SEALED_REGISTRY.add(cls)

    # ── hooks: generic defaults, override only when a column lies ──────
    def seal_object_id(self) -> str:
        """Primary key, stringified. The mapper owns the truth."""
        mapper = type(self).__mapper__
        return str(getattr(self, mapper.primary_key[0].key))

    def seal_realm_id(self) -> str:
        """Realm if the row has one, else its tenant. Empty when neither."""
        for attr in ("realm_id", "tenant_id", "email"):
            value = getattr(self, attr, None)
            if value:
                return str(value)
        return ""

    def seal_state_snapshot(self) -> Mapping[str, Any]:
        """Every column, normalized for signed bytes.

        Generated from the mapper so a new column cannot be forgotten.
        Booleans become "true"/"false" (the encoder refuses them), floats
        get fixed 6-decimals, nulls become the NONE marker.
        """
        out: Dict[str, Any] = {}
        for column in type(self).__mapper__.columns:
            value = getattr(self, column.key, None)
            if value is None:
                out[column.key] = NONE
            elif isinstance(value, bool):
                out[column.key] = "true" if value else "false"
            elif isinstance(value, float):
                out[column.key] = f"{value:.6f}"
            elif isinstance(value, (list, tuple)):
                out[column.key] = [str(v) for v in value]
            elif isinstance(value, dict):
                out[column.key] = {str(k): str(v) for k, v in value.items()}
            else:
                out[column.key] = str(value)
        return out

    # ── helper ─────────────────────────────────────────────────────────
    def seal_key(self) -> tuple[str, str]:
        return (self.__seal_object_type__, str(self.seal_object_id()))

    @classmethod
    def seal_describe(cls) -> Dict[str, str]:
        return {"plane": cls.__seal_plane__,
                "object_type": cls.__seal_object_type__}
