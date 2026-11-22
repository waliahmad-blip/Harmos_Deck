# -*- coding: utf-8 -*-
"""Officer-signed re-arm records for the dead man's switch watchdog.

A record is {fields, digest, signature}. The fields are action, actor and sequence.
The digest is the SHA-512 of their canonical JSON. The signature is an ML-DSA-87
signature by a containment officer's key under SIG_CONTEXT_REARM, which is distinct
from the pulse context, so a fleet pulse can never be replayed as a re-arm.

This module imports only the crypto core and the signature contexts. It never
loads application configuration, so the watchdog keeps its decoupling.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

from harmos.lib.merkle import PQCSigner
from harmos.lib.sig_contexts import SIG_CONTEXT_REARM

REARM_ACTION: str = "rearm"
MAX_ACTOR_CHARS: int = 128


def rearm_digest(fields: Mapping[str, Any]) -> str:
    canonical = json.dumps(dict(fields), sort_keys=True, separators=(",", ":"))
    return hashlib.sha512(canonical.encode("utf-8")).hexdigest()


def build_rearm_record(signer: PQCSigner, *, actor: str, sequence: int) -> dict[str, Any]:
    if not actor or len(actor) > MAX_ACTOR_CHARS:
        raise ValueError(f"actor must be 1..{MAX_ACTOR_CHARS} characters")
    if sequence < 1:
        raise ValueError("sequence must be a positive integer")
    fields = {"action": REARM_ACTION, "actor": actor, "sequence": sequence}
    digest = rearm_digest(fields)
    return {"fields": fields, "digest": digest,
            "signature": signer.sign(digest, context=SIG_CONTEXT_REARM)}
