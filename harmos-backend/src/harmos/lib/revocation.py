# -*- coding: utf-8 -*-
"""Signed revocation lists — the G3 fix.

A revocation list is a public, portable, ML-DSA-87-signed artifact. It names
full public keys (never 16-hex fingerprints — those are log labels, not
identities) that must no longer be trusted, and it is verifiable from its own
fields alone: fresh process, no secrets, no database, no network.

Trust model
-----------
Signed by the Genesis root key — the single trust root the validator chain
already uses (decision A1). The FIPS 204 context is distinct from every other
context in the tree, so a Synod-set signature can never be replayed as a
revocation list, and vice versa. The consumer PINS the Genesis public key; a
list that carries its own "trusted" key would be self-vouching.

Freshness
---------
Sequence numbers alone are insufficient: an attacker who cannot forge a
newer list can still withhold it and replay the newest one they hold. Every
list carries ``issued_at`` and ``expires_at`` inside the signed body. An
expired list is refused loudly, converting silent staleness into an operator
action (re-issue). A consumer that has seen sequence N refuses any list with
sequence <= N for the same (key_class, plane) scope.

Fail-closed rules
-----------------
- Missing or extra fields raise; nothing is defaulted, nothing is coerced.
- Unknown schema version, algorithm, digest algorithm, key class or plane
  is refused.
- A DEV-class list is refused in the production environment at PARSE time
  and at CHECK time, regardless of what the caller pins.
- An invalid RevocationList instance is unconstructible: __post_init__
  validates every field. Cryptographic verification happens in the two
  factories before any instance exists.
- Malformed input lands on RevocationError, never on an incidental
  UnicodeEncodeError/TypeError from deep inside a comparison.
- Revocation is one-way inside a scope: a newer list may not silently drop
  or soften a revoked entry; only an explicit signed ``reinstated: true``
  entry un-revokes a key.

Evidence honesty
----------------
The self-tests below include one pinned known-answer vector for the
canonical transcript (computed in an independent process) and randomized
round-trip/tamper tests for the signature path. Round-trip proves the signer
and verifier agree with each other; only ACVP KATs prove agreement with
FIPS 204 itself, and those remain owed project-wide.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from typing import Any, Final, Mapping, Sequence

from harmos.lib.key_class import DEV, PROD, assert_root_allowed, environment, require_key_class
from harmos.lib.merkle import PUBLIC_KEY_BYTES, SIGNATURE_BYTES, PQCSigner

__all__ = [
    "REVOCATION_SCHEMA_VERSION",
    "REVOCATION_CONTEXT",
    "REVOCATION_DOMAIN",
    "REVOCATION_ALGORITHM",
    "REVOCATION_DIGEST_ALGORITHM",
    "MAX_LIST_ENTRIES",
    "MAX_LIST_LIFETIME_SECONDS",
    "MAX_REASON_LENGTH",
    "RevocationError",
    "RevocationEntry",
    "RevocationList",
    "RevocationDecision",
    "UNCHECKED",
    "revocation_body_bytes",
    "check_receipt_key",
    "run_self_tests",
]

#: Schema this module implements. Any other value is refused.
REVOCATION_SCHEMA_VERSION: Final[str] = "HARMOS-REVOCATION-V1"

#: FIPS 204 context. Locked HARMOS-SIG-V2:<plane>:<object> form. Distinct
#: from HARMOS-SYNOD-SET-V1 and every receipt/vote/conservation context.
REVOCATION_CONTEXT: Final[bytes] = b"HARMOS-SIG-V2:revocation:list"

#: Domain tag prefixed to the canonical body before hashing. NUL-terminated
#: so no tag can be a prefix of another.
REVOCATION_DOMAIN: Final[bytes] = b"harmos/revocation/list/v1-sha512\x00"

REVOCATION_ALGORITHM: Final[str] = "ML-DSA-87"
REVOCATION_DIGEST_ALGORITHM: Final[str] = "SHA-512"

#: Hard caps. A list bigger than this is a parsing hazard, not a policy.
MAX_LIST_ENTRIES: Final[int] = 4096

#: A list may not claim a lifetime longer than 90 days. Long-lived lists
#: defeat the expiry mechanism that forces re-issuance.
MAX_LIST_LIFETIME_SECONDS: Final[int] = 90 * 24 * 3600

#: Reasons are human text for operators, not payloads.
MAX_REASON_LENGTH: Final[int] = 256

_VALID_KEY_CLASSES: Final[frozenset[str]] = frozenset({DEV, PROD})
_PUBLIC_KEY_HEX_LEN: Final[int] = PUBLIC_KEY_BYTES * 2
_SIGNATURE_HEX_LEN: Final[int] = SIGNATURE_BYTES * 2
_HEX_PATTERN: Final[re.Pattern[str]] = re.compile(r"[0-9a-f]+")
_PLANE_PATTERN: Final[re.Pattern[str]] = re.compile(r"[a-z0-9_-]{1,64}")

_BODY_FIELDS: Final[frozenset[str]] = frozenset({
    "schema_version", "algorithm", "digest_algorithm", "key_class", "plane",
    "sequence", "issued_at", "expires_at", "entries",
})
_WIRE_FIELDS: Final[frozenset[str]] = _BODY_FIELDS | {"genesis_public_key_hex", "signature"}
_ENTRY_FIELDS: Final[frozenset[str]] = frozenset({
    "public_key_hex", "revoked_at", "reason", "reinstated",
})


class RevocationError(ValueError):
    """The revocation list is malformed, stale, or untrusted. Nothing passes."""


def _require_hex(value: Any, length: int, label: str) -> str:
    if not isinstance(value, str) or len(value) != length:
        raise RevocationError(f"{label} must be exactly {length} hex characters")
    if _HEX_PATTERN.fullmatch(value) is None:
        raise RevocationError(f"{label} must be lowercase hex")
    return value


def _require_int(value: Any, label: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RevocationError(f"{label} must be an integer")
    if value < minimum:
        raise RevocationError(f"{label} must be >= {minimum}")
    return value


def _require_text(value: Any, label: str, max_length: int) -> str:
    if not isinstance(value, str) or not value:
        raise RevocationError(f"{label} must be a non-empty string")
    if len(value) > max_length:
        raise RevocationError(f"{label} exceeds {max_length} characters")
    if "\n" in value or "\r" in value or "\x00" in value:
        raise RevocationError(f"{label} must contain no newline or NUL")
    return value


@dataclass(frozen=True)
class RevocationEntry:
    """One revoked (or explicitly reinstated) full public key."""

    public_key_hex: str
    revoked_at: int
    reason: str
    reinstated: bool = False

    def __post_init__(self) -> None:
        _require_hex(self.public_key_hex, _PUBLIC_KEY_HEX_LEN, "entry public_key_hex")
        _require_int(self.revoked_at, "entry revoked_at", 0)
        _require_text(self.reason, "entry reason", MAX_REASON_LENGTH)
        if not isinstance(self.reinstated, bool):
            raise RevocationError("entry reinstated must be a boolean")

    def to_dict(self) -> dict[str, Any]:
        return {
            "public_key_hex": self.public_key_hex,
            "revoked_at": self.revoked_at,
            "reason": self.reason,
            "reinstated": self.reinstated,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "RevocationEntry":
        if not isinstance(data, Mapping) or set(data) != _ENTRY_FIELDS:
            raise RevocationError(
                "entry must hold exactly public_key_hex, revoked_at, reason, reinstated")
        return cls(
            public_key_hex=data["public_key_hex"],
            revoked_at=data["revoked_at"],
            reason=data["reason"],
            reinstated=data["reinstated"],
        )


def revocation_body_bytes(body: Mapping[str, Any]) -> bytes:
    """Canonical signed bytes: domain tag + length-prefixed canonical JSON.

    JSON is emitted with sorted keys, compact separators, ASCII escaping;
    the payload is length-prefixed (8-byte big-endian) after the NUL-
    terminated domain tag, so no field-boundary ambiguity exists (G5
    discipline). This function is pinned by a known-answer self-test.
    """
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True).encode("ascii")
    return REVOCATION_DOMAIN + len(raw).to_bytes(8, "big") + raw


def _validate_body(
    *, schema_version: Any, algorithm: Any, digest_algorithm: Any,
    key_class: Any, plane: Any, sequence: Any, issued_at: Any,
    expires_at: Any, raw_entries: Any,
) -> tuple[str, str, int, int, int, tuple[RevocationEntry, ...]]:
    """Validate every body field. Returns normalized values or raises.

    No defaults anywhere: each field is checked for exact type, exact
    value where the schema pins one, and range where it bounds one.
    """
    if schema_version != REVOCATION_SCHEMA_VERSION:
        raise RevocationError("unknown revocation schema version")
    if algorithm != REVOCATION_ALGORITHM:
        raise RevocationError("unknown algorithm — no fallback exists")
    if digest_algorithm != REVOCATION_DIGEST_ALGORITHM:
        raise RevocationError("unknown digest_algorithm — no fallback exists")
    try:
        key_class = require_key_class(key_class)
    except ValueError as exc:
        raise RevocationError(str(exc)) from exc
    if not isinstance(plane, str) or _PLANE_PATTERN.fullmatch(plane) is None:
        raise RevocationError("plane must match [a-z0-9_-]{1,64}")
    seq = _require_int(sequence, "sequence", 1)
    issued = _require_int(issued_at, "issued_at", 0)
    expires = _require_int(expires_at, "expires_at", 1)
    if expires <= issued:
        raise RevocationError("expires_at must be after issued_at")
    if expires - issued > MAX_LIST_LIFETIME_SECONDS:
        raise RevocationError("list lifetime exceeds the 90-day cap")
    if not isinstance(raw_entries, (list, tuple)):
        raise RevocationError("entries must be a list")
    if len(raw_entries) > MAX_LIST_ENTRIES:
        raise RevocationError("too many entries in one list")
    entries = tuple(RevocationEntry.from_dict(e) for e in raw_entries)
    seen: set[str] = set()
    for entry in entries:
        if entry.public_key_hex in seen:
            raise RevocationError("duplicate public key in list entries")
        seen.add(entry.public_key_hex)
        if entry.revoked_at > issued:
            raise RevocationError("entry revoked_at is after the list's issued_at")
    return key_class, plane, seq, issued, expires, tuple(
        sorted(entries, key=lambda e: e.public_key_hex))


@dataclass(frozen=True)
class RevocationList:
    """A structurally valid revocation list.

    __post_init__ makes an invalid instance unconstructible. Cryptographic
    verification is NOT done here (it needs the pinned trust root); the two
    factories — ``issue`` and ``from_dict`` — verify before constructing.
    Direct construction is for those factories and tests; a consumer must
    only accept instances that came through ``from_dict`` with its own
    pinned Genesis key.
    """

    schema_version: str
    algorithm: str
    digest_algorithm: str
    key_class: str
    plane: str
    sequence: int
    issued_at: int
    expires_at: int
    entries: tuple[RevocationEntry, ...]
    genesis_public_key_hex: str
    signature_hex: str

    def __post_init__(self) -> None:
        key_class, plane, seq, issued, expires, entries = _validate_body(
            schema_version=self.schema_version, algorithm=self.algorithm,
            digest_algorithm=self.digest_algorithm, key_class=self.key_class,
            plane=self.plane, sequence=self.sequence, issued_at=self.issued_at,
            expires_at=self.expires_at,
            raw_entries=[e.to_dict() for e in self.entries],
        )
        _require_hex(self.genesis_public_key_hex, _PUBLIC_KEY_HEX_LEN,
                     "genesis_public_key_hex")
        _require_hex(self.signature_hex, _SIGNATURE_HEX_LEN, "signature")
        object.__setattr__(self, "key_class", key_class)
        object.__setattr__(self, "plane", plane)
        object.__setattr__(self, "sequence", seq)
        object.__setattr__(self, "issued_at", issued)
        object.__setattr__(self, "expires_at", expires)
        object.__setattr__(self, "entries", entries)
        object.__setattr__(self, "_entry_map",
                           {e.public_key_hex: e for e in entries})

    # -- factories -----------------------------------------------------------

    @classmethod
    def issue(cls, genesis_signer: PQCSigner, *, key_class: str, plane: str,
              sequence: int, issued_at: int, expires_at: int,
              entries: Sequence[RevocationEntry]) -> "RevocationList":
        """Sign a new list with the Genesis root key. Fails closed on class."""
        assert_root_allowed(key_class)
        kc, pl, seq, issued, expires, ordered = _validate_body(
            schema_version=REVOCATION_SCHEMA_VERSION,
            algorithm=REVOCATION_ALGORITHM,
            digest_algorithm=REVOCATION_DIGEST_ALGORITHM,
            key_class=key_class, plane=plane, sequence=sequence,
            issued_at=issued_at, expires_at=expires_at,
            raw_entries=[e.to_dict() for e in entries],
        )
        body = {
            "schema_version": REVOCATION_SCHEMA_VERSION,
            "algorithm": REVOCATION_ALGORITHM,
            "digest_algorithm": REVOCATION_DIGEST_ALGORITHM,
            "key_class": kc, "plane": pl, "sequence": seq,
            "issued_at": issued, "expires_at": expires,
            "entries": [e.to_dict() for e in ordered],
        }
        signature = genesis_signer.sign(revocation_body_bytes(body),
                                        context=REVOCATION_CONTEXT)
        return cls(
            schema_version=REVOCATION_SCHEMA_VERSION,
            algorithm=REVOCATION_ALGORITHM,
            digest_algorithm=REVOCATION_DIGEST_ALGORITHM,
            key_class=kc, plane=pl, sequence=seq, issued_at=issued,
            expires_at=expires, entries=ordered,
            genesis_public_key_hex=genesis_signer.public_key_hex,
            signature_hex=signature,
        )

    @classmethod
    def from_dict(cls, data: Any, *,
                  trusted_genesis_public_key_hex: str) -> "RevocationList":
        """Parse and cryptographically verify a serialized list.

        Raises RevocationError on any defect. The trust anchor is the
        caller-supplied Genesis public key; the carried key must equal it
        exactly. A DEV-class list is refused in the production environment
        here, at parse time — before any consumer can pin the wrong class.
        """
        if not isinstance(data, Mapping) or set(data) != _WIRE_FIELDS:
            raise RevocationError("revocation list fields do not match the schema exactly")
        kc, pl, seq, issued, expires, ordered = _validate_body(
            schema_version=data["schema_version"], algorithm=data["algorithm"],
            digest_algorithm=data["digest_algorithm"], key_class=data["key_class"],
            plane=data["plane"], sequence=data["sequence"],
            issued_at=data["issued_at"], expires_at=data["expires_at"],
            raw_entries=data["entries"],
        )
        assert_root_allowed(kc)
        pinned = _require_hex(trusted_genesis_public_key_hex,
                              _PUBLIC_KEY_HEX_LEN, "trusted genesis public key")
        carried = _require_hex(data["genesis_public_key_hex"],
                               _PUBLIC_KEY_HEX_LEN, "genesis_public_key_hex")
        if carried != pinned:
            raise RevocationError("list genesis key does not match the pinned trust root")
        signature = _require_hex(data["signature"], _SIGNATURE_HEX_LEN, "signature")
        body = {
            "schema_version": REVOCATION_SCHEMA_VERSION,
            "algorithm": REVOCATION_ALGORITHM,
            "digest_algorithm": REVOCATION_DIGEST_ALGORITHM,
            "key_class": kc, "plane": pl, "sequence": seq,
            "issued_at": issued, "expires_at": expires,
            "entries": [e.to_dict() for e in ordered],
        }
        if not PQCSigner.verify_message(revocation_body_bytes(body), signature,
                                        pinned, REVOCATION_CONTEXT):
            raise RevocationError("Genesis signature over the revocation list does not verify")
        return cls(
            schema_version=REVOCATION_SCHEMA_VERSION,
            algorithm=REVOCATION_ALGORITHM,
            digest_algorithm=REVOCATION_DIGEST_ALGORITHM,
            key_class=kc, plane=pl, sequence=seq, issued_at=issued,
            expires_at=expires, entries=ordered,
            genesis_public_key_hex=carried, signature_hex=signature,
        )

    # -- serialization ---------------------------------------------------------

    def _canonical_body(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "algorithm": self.algorithm,
            "digest_algorithm": self.digest_algorithm,
            "key_class": self.key_class,
            "plane": self.plane,
            "sequence": self.sequence,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "entries": [e.to_dict() for e in self.entries],
        }

    def to_dict(self) -> dict[str, Any]:
        payload = self._canonical_body()
        payload["genesis_public_key_hex"] = self.genesis_public_key_hex
        payload["signature"] = self.signature_hex
        return payload

    def body_digest_hex(self) -> str:
        """SHA-512 over the exact signed bytes. For logs and cross-checks."""
        return hashlib.sha512(revocation_body_bytes(self._canonical_body())).hexdigest()

    # -- consumption -----------------------------------------------------------

    def assert_fresh(self, *, now: int | None = None) -> None:
        """Refuse an expired or not-yet-valid list. Loud, never silent."""
        current = _require_int(int(time.time()) if now is None else now, "now", 0)
        if current < self.issued_at:
            raise RevocationError("revocation list is not yet valid (issued_at in the future)")
        if current >= self.expires_at:
            raise RevocationError("revocation list has expired — a newer signed list is required")

    def assert_supersedes(self, previous: "RevocationList | None", *,
                          expected_key_class: str, expected_plane: str) -> None:
        """Monotonicity + scope + one-way revocation against the prior list.

        - Scope must match what the consumer pinned; a DEV list can never
          clear PROD keys, a conclave list never governs ask.
        - The class gate runs against the real environment, not the pin.
        - Sequence must strictly increase.
        - A key revoked by the previous list stays revoked at the same
          ``revoked_at`` unless the new list carries an explicit signed
          ``reinstated: true`` entry for it. Silence never un-revokes.
        """
        if self.key_class != expected_key_class:
            raise RevocationError(
                f"list key_class {self.key_class} does not match the pinned {expected_key_class}")
        if self.plane != expected_plane:
            raise RevocationError(
                f"list plane {self.plane} does not match the pinned {expected_plane}")
        assert_root_allowed(self.key_class)
        if previous is None:
            return
        if previous.key_class != self.key_class or previous.plane != self.plane:
            raise RevocationError("cannot compare lists across scopes")
        if self.sequence <= previous.sequence:
            raise RevocationError("list sequence does not advance — stale list replay refused")
        new_map: dict[str, RevocationEntry] = {e.public_key_hex: e for e in self.entries}
        for old in previous.entries:
            if old.reinstated:
                continue
            new = new_map.get(old.public_key_hex)
            if new is None:
                raise RevocationError(
                    "newer list silently drops a revoked key — revocation is one-way "
                    "without an explicit signed reinstatement")
            if new.reinstated:
                continue
            if new.revoked_at != old.revoked_at:
                raise RevocationError("revoked_at moved for a still-revoked key — refusing")

    def is_revoked(self, public_key_hex: Any) -> bool:
        """True when the key is on this list and not explicitly reinstated.

        Malformed input raises RevocationError — it never crashes on an
        incidental encoding error and never silently answers False.
        Public keys are public data; a plain dict lookup is correct and
        constant-time comparison would be theater here.
        """
        key = _require_hex(public_key_hex, _PUBLIC_KEY_HEX_LEN, "public key")
        entry = self._entry_map.get(key)  # type: ignore[attr-defined]
        return entry is not None and not entry.reinstated


@dataclass(frozen=True)
class RevocationDecision:
    """The outcome of a revocation check. ``checked`` is never implied."""

    checked: bool
    clear: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {"checked": self.checked, "clear": self.clear, "reason": self.reason}


UNCHECKED: Final[RevocationDecision] = RevocationDecision(
    checked=False, clear=False,
    reason="revocation not checked: no revocation list was supplied")


def check_receipt_key(public_key_hex: Any, *,
                      revocation_list: RevocationList | None,
                      expected_key_class: str,
                      expected_plane: str,
                      now: int | None = None) -> RevocationDecision:
    """The one gate every receipt-verify site calls.

    No list -> UNCHECKED (clear=False; the caller must not claim overall
    validity). A supplied list is class-gated against the real environment,
    scope-checked and freshness-checked here, loudly: a stale or wrong-scope
    list raises RevocationError rather than degrading to 'unchecked',
    because a consumer that HOLDS a bad list has a configuration defect,
    not an absent input. A malformed receipt key raises RevocationError.
    """
    if revocation_list is None:
        return UNCHECKED
    assert_root_allowed(expected_key_class)
    key = _require_hex(public_key_hex, _PUBLIC_KEY_HEX_LEN, "receipt public key")
    revocation_list.assert_fresh(now=now)
    if revocation_list.key_class != expected_key_class:
        raise RevocationError("revocation list key_class does not match the receipt boundary")
    if revocation_list.plane != expected_plane:
        raise RevocationError("revocation list plane does not match the receipt boundary")
    if revocation_list.is_revoked(key):
        return RevocationDecision(
            checked=True, clear=False,
            reason="signing key is on the signed revocation list")
    return RevocationDecision(
        checked=True, clear=True,
        reason=f"key not revoked (list sequence {revocation_list.sequence})")


# ---------------------------------------------------------------------------
# Self-tests. One pinned cross-implementation KAT for the canonical
# transcript; randomized round-trip and refusal tests for everything else.
# Round-trip is NOT ACVP — it proves internal agreement only.
# ---------------------------------------------------------------------------

_KAT_BODY: Final[dict[str, Any]] = {
    "schema_version": "HARMOS-REVOCATION-V1",
    "algorithm": "ML-DSA-87",
    "digest_algorithm": "SHA-512",
    "key_class": "DEV",
    "plane": "receipts",
    "sequence": 1,
    "issued_at": 1700000000,
    "expires_at": 1700086400,
    "entries": [{
        "public_key_hex": "ab" * 2592,
        "revoked_at": 1700000000,
        "reason": "kat-entry",
        "reinstated": False,
    }],
}
_KAT_BODY_LEN: Final[int] = 5473
_KAT_MSG_LEN: Final[int] = 5514
_KAT_DIGEST: Final[str] = (
    "3563a1a7e7f65c5192fbd2931d69f1fd2e1f7bb337e7840b9deaa6149e0bf494"
    "af153d4ced4ba851821497e4f15a58b6592958e227940c1295a0028a063c73f8"
)


def run_self_tests() -> int:
    """Run every self-test. Raises AssertionError on the first failure.

    Returns the number of tests passed. In a production environment the
    DEV-class round-trip tests are replaced by refusal tests, because the
    class gate must fire there — the suite proves the gate, not bypasses it.
    """
    import secrets as _secrets

    passed = 0

    def ok(condition: bool, label: str) -> None:
        nonlocal passed
        if not condition:
            raise AssertionError(f"revocation self-test failed: {label}")
        passed += 1

    def refuses(fn: Any, label: str) -> None:
        nonlocal passed
        try:
            fn()
        except RevocationError:
            passed += 1
            return
        raise AssertionError(f"revocation self-test failed (did not refuse): {label}")

    # 1-3: pinned canonical-transcript KAT (independent-process vector).
    msg = revocation_body_bytes(_KAT_BODY)
    ok(len(msg) == _KAT_MSG_LEN, "KAT message length")
    ok(len(json.dumps(_KAT_BODY, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("ascii")) == _KAT_BODY_LEN,
       "KAT body length")
    ok(hashlib.sha512(msg).hexdigest() == _KAT_DIGEST, "KAT digest")

    now = int(time.time())
    prod = environment() == "production"

    if prod:
        # 4: in production, issuing a DEV-class list must refuse.
        signer = PQCSigner(_secrets.token_hex(32))
        try:
            RevocationList.issue(signer, key_class=DEV, plane="receipts",
                                 sequence=1, issued_at=now, expires_at=now + 3600,
                                 entries=[])
        except RuntimeError:
            passed += 1
        else:
            raise AssertionError("DEV list issued in production — class gate is dead")
        return passed

    genesis = PQCSigner(_secrets.token_hex(32))
    other_key = PQCSigner(_secrets.token_hex(32))
    victim = PQCSigner(_secrets.token_hex(32))
    entry = RevocationEntry(public_key_hex=victim.public_key_hex,
                            revoked_at=now, reason="compromised in test")

    # 4: issue + serialize + parse round-trip under the pinned root.
    lst = RevocationList.issue(genesis, key_class=DEV, plane="receipts",
                               sequence=1, issued_at=now, expires_at=now + 3600,
                               entries=[entry])
    wire = lst.to_dict()
    parsed = RevocationList.from_dict(
        wire, trusted_genesis_public_key_hex=genesis.public_key_hex)
    ok(parsed.body_digest_hex() == lst.body_digest_hex(), "round-trip digest")

    # 5: revoked key is refused; 6: unknown key is clear.
    d = check_receipt_key(victim.public_key_hex, revocation_list=parsed,
                          expected_key_class=DEV, expected_plane="receipts", now=now)
    ok(d.checked and not d.clear, "revoked key refused")
    d2 = check_receipt_key(other_key.public_key_hex, revocation_list=parsed,
                           expected_key_class=DEV, expected_plane="receipts", now=now)
    ok(d2.checked and d2.clear, "unrevoked key clear")

    # 7: no list -> UNCHECKED, never clear.
    d3 = check_receipt_key(victim.public_key_hex, revocation_list=None,
                           expected_key_class=DEV, expected_plane="receipts")
    ok(not d3.checked and not d3.clear, "absent list is unchecked")

    # 8: wrong pinned root refuses.
    refuses(lambda: RevocationList.from_dict(
        wire, trusted_genesis_public_key_hex=other_key.public_key_hex),
        "wrong trust root")

    # 9: tampered body refuses (signature no longer covers it).
    tampered = dict(wire)
    tampered["sequence"] = 2
    refuses(lambda: RevocationList.from_dict(
        tampered, trusted_genesis_public_key_hex=genesis.public_key_hex),
        "tampered sequence")

    # 10: tampered entry refuses.
    tampered2 = json.loads(json.dumps(wire))
    tampered2["entries"][0]["reinstated"] = True
    refuses(lambda: RevocationList.from_dict(
        tampered2, trusted_genesis_public_key_hex=genesis.public_key_hex),
        "tampered reinstated flag")

    # 11: missing field refuses — no defaults.
    missing = dict(wire)
    del missing["expires_at"]
    refuses(lambda: RevocationList.from_dict(
        missing, trusted_genesis_public_key_hex=genesis.public_key_hex),
        "missing expires_at")

    # 12: expired list refuses at the gate.
    refuses(lambda: check_receipt_key(
        victim.public_key_hex, revocation_list=parsed,
        expected_key_class=DEV, expected_plane="receipts", now=now + 7200),
        "expired list")

    # 13: wrong plane refuses at the gate.
    refuses(lambda: check_receipt_key(
        victim.public_key_hex, revocation_list=parsed,
        expected_key_class=DEV, expected_plane="ask", now=now),
        "wrong plane")

    # 14: wrong class pin refuses at the gate.
    refuses(lambda: check_receipt_key(
        victim.public_key_hex, revocation_list=parsed,
        expected_key_class=PROD, expected_plane="receipts", now=now),
        "wrong class pin")

    # 15: malformed receipt key refuses (no incidental crash).
    refuses(lambda: check_receipt_key(
        "zz\u00e9" * 10, revocation_list=parsed,
        expected_key_class=DEV, expected_plane="receipts", now=now),
        "malformed receipt key")

    # 16: stale sequence replay refuses.
    refuses(lambda: parsed.assert_supersedes(
        parsed, expected_key_class=DEV, expected_plane="receipts"),
        "equal-sequence replay")

    # 17: silent un-revocation refuses.
    newer_empty = RevocationList.issue(
        genesis, key_class=DEV, plane="receipts", sequence=2,
        issued_at=now, expires_at=now + 3600, entries=[])
    refuses(lambda: newer_empty.assert_supersedes(
        parsed, expected_key_class=DEV, expected_plane="receipts"),
        "silent drop of revoked key")

    # 18: explicit signed reinstatement is accepted and clears the key.
    reinstated = RevocationEntry(public_key_hex=victim.public_key_hex,
                                 revoked_at=now, reason="rotated, reinstated",
                                 reinstated=True)
    newer = RevocationList.issue(
        genesis, key_class=DEV, plane="receipts", sequence=2,
        issued_at=now, expires_at=now + 3600, entries=[reinstated])
    newer.assert_supersedes(parsed, expected_key_class=DEV, expected_plane="receipts")
    ok(not newer.is_revoked(victim.public_key_hex), "explicit reinstatement clears")

    # 19: moved revoked_at on a still-revoked key refuses.
    moved = RevocationEntry(public_key_hex=victim.public_key_hex,
                            revoked_at=now - 1, reason="compromised in test")
    newer_moved = RevocationList.issue(
        genesis, key_class=DEV, plane="receipts", sequence=2,
        issued_at=now, expires_at=now + 3600, entries=[moved])
    refuses(lambda: newer_moved.assert_supersedes(
        parsed, expected_key_class=DEV, expected_plane="receipts"),
        "moved revoked_at")

    # 20: entry claiming revocation from the future refuses.
    refuses(lambda: RevocationList.issue(
        genesis, key_class=DEV, plane="receipts", sequence=1,
        issued_at=now, expires_at=now + 3600,
        entries=[RevocationEntry(public_key_hex=victim.public_key_hex,
                                 revoked_at=now + 10, reason="future")]),
        "future revoked_at")

    # 21: lifetime cap refuses.
    refuses(lambda: RevocationList.issue(
        genesis, key_class=DEV, plane="receipts", sequence=1,
        issued_at=now, expires_at=now + MAX_LIST_LIFETIME_SECONDS + 1,
        entries=[]),
        "lifetime cap")

    # 22: cross-context replay refuses — a synod-context signature over the
    # same bytes must not verify as a revocation-list signature.
    cross_sig = genesis.sign(revocation_body_bytes(lst._canonical_body()),
                             context=b"HARMOS-SYNOD-SET-V1")
    cross_wire = dict(wire)
    cross_wire["signature"] = cross_sig
    refuses(lambda: RevocationList.from_dict(
        cross_wire, trusted_genesis_public_key_hex=genesis.public_key_hex),
        "cross-context signature replay")

    return passed


if __name__ == "__main__":
    count = run_self_tests()
    print(f"revocation self-tests: {count} passed")
