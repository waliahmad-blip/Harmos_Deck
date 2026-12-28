# -*- coding: utf-8 -*-
"""
Harmos Plane Registry — the single source for every public plane count
=======================================================================
USPTO Patent Application #63/915,788

Why this exists
---------------
Three artefacts disagreed about how many planes HARMOS has: README.md said
fourteen, BootSequence.svelte said sixteen, and the mounted API serves 32
``/v1/`` prefixes. None of those numbers was computed. This module is the
registry that every public number derives from. At this revision
``plane_count()`` is 20, so the README and the boot screen are both wrong
until they read it from here.

Rules
-----
1. ``key`` must be a ``/v1/`` prefix that is actually mounted. Nothing is
   registered on faith. The gate in tests/test_epoch_anchor.py checks every
   key against the running application.
2. ``name`` is what ships publicly. A plane with no display name is not a
   plane yet.
3. Every public number is ``plane_count()``. It is never typed by hand.
4. A mounted prefix that is in neither PLANES nor SURFACES is a defect, not
   a default. So is a prefix that appears in both.

Field semantics
---------------
``has_route`` is True only if a frontend route has been verified to exist.
In this revision no frontend route was inspected, so every plane carries
False. False means "not verified", and nothing may be rendered as if the
route exists.

``status`` is CURRENT when the prefix is mounted and serves behaviour, and
IN BUILD when the prefix is mounted but its behaviour is not yet implemented.
An unmounted prefix is not registered at all (rule 1).

``accent`` values are provisional. They were not taken from
BootSequence.svelte and must be reconciled with it.

Environment
-----------
This module touches no database, no network, no ``harmos.database`` and no
third-party package. A README generator and a boot screen both import it,
and neither has an environment. The gate enforces this by importing the
module in a clean interpreter.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_KEY_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
_ACCENT_RE = re.compile(r"^#[0-9A-F]{6}$")
_STATUSES = frozenset({"CURRENT", "IN BUILD"})
_ROLE_MAX = 80


@dataclass(frozen=True)
class Plane:
    """One public plane, keyed by its mounted ``/v1/`` prefix."""

    key: str          # the /v1/ prefix exactly as mounted
    name: str         # display name, upper case, e.g. "CHRONICLE"
    role: str         # one clause, <= 80 chars, no marketing
    accent: str       # hex, e.g. "#00E5FF"
    has_route: bool   # True only if a frontend route exists today
    status: str       # "CURRENT" | "IN BUILD"
    note: str = ""    # only where a reader would otherwise be misled

    def __post_init__(self) -> None:
        if not _KEY_RE.match(self.key):
            raise ValueError(f"plane key {self.key!r} is not a bare prefix")
        if not self.name or self.name != self.name.upper():
            raise ValueError(f"plane {self.key!r}: name must be non-empty upper case")
        if not self.role or len(self.role) > _ROLE_MAX:
            raise ValueError(f"plane {self.key!r}: role must be 1..{_ROLE_MAX} chars")
        if not _ACCENT_RE.match(self.accent):
            raise ValueError(f"plane {self.key!r}: accent must be #RRGGBB upper case")
        if self.status not in _STATUSES:
            raise ValueError(f"plane {self.key!r}: status must be CURRENT or IN BUILD")


# ==============================================================================
# PLANES — ordered by key. Roles are taken from the models, tables and request
# schemas named in each note or comment. Where only a request schema was seen,
# the note says so.
# ==============================================================================

PLANES: tuple[Plane, ...] = (
    # economy.py: agora_listings, agora_orders, agora_order_events,
    # agora_ratings, agora_quotes.
    Plane(
        key="agora",
        name="AGORA",
        role="Listings, quotes, orders, order events and ratings.",
        accent="#F5A623",
        has_route=False,
        status="CURRENT",
    ),
    # ask.py: ask_queries .. ask_metrics_events (ten tables).
    Plane(
        key="ask",
        name="ASK",
        role="Checks a model answer: claims, evidence, verdict and a signed receipt.",
        accent="#7ED321",
        has_route=False,
        status="CURRENT",
    ),
    # bazar.py: bazar_realms .. bazar_moderation_flags (twenty tables).
    Plane(
        key="bazar",
        name="BAZAR",
        role="Member market: realms, listings, deals, shipments, disputes and vouches.",
        accent="#D0743C",
        has_route=False,
        status="CURRENT",
    ),
    # sovereign.py: chronicle_audit_events; chronicle_service.py epoch hashing.
    Plane(
        key="chronicle",
        name="CHRONICLE",
        role="Audit event log with hash-chained epochs.",
        accent="#00E5FF",
        has_route=False,
        status="CURRENT",
    ),
    # Migration 0007_citadel_keys; lib/merkle.py "KEY REGISTRY (citadel_keys)".
    Plane(
        key="citadel",
        name="CITADEL",
        role="Signing key registry: active and retired public keys per mechanism.",
        accent="#9013FE",
        has_route=False,
        status="CURRENT",
        note="citadel_keys has no ORM model; it is accessed by raw SQL in lib/merkle.py.",
    ),
    # schemas/conclave.py and api/v1/conclave.py request fields: agent_id,
    # tool_name, parameters, domain, rule_name, max_amount_usd,
    # allowed_endpoints.
    Plane(
        key="conclave",
        name="CONCLAVE",
        role="Evaluates agent tool calls against domain rules and amount limits.",
        accent="#4A90E2",
        has_route=False,
        status="CURRENT",
        note="Role inferred from request schema fields only.",
    ),
    # api/v1/conduit.py request fields: key, value.
    Plane(
        key="conduit",
        name="CONDUIT",
        role="Key-value cluster and tunnel state.",
        accent="#50E3C2",
        has_route=False,
        status="CURRENT",
        note="Role inferred from request schema fields only; no table identified.",
    ),
    # economy.py: custody_wallets, custody_holds, custody_settlements,
    # custody_payouts, custody_ledger, custody_policies,
    # custody_policy_history, custody_withdrawals.
    Plane(
        key="custodian",
        name="CUSTODIAN",
        role="Wallets, holds, settlements, payouts, ledger and withdrawal policy.",
        accent="#B8E986",
        has_route=False,
        status="CURRENT",
    ),
    # Migration 0008_genesis_epoch; main.py reads fingerprint, algorithm
    # from genesis_epoch where epoch = 0.
    Plane(
        key="genesis",
        name="GENESIS",
        role="Epoch 0 record: genesis key fingerprint and algorithm.",
        accent="#F8E71C",
        has_route=False,
        status="CURRENT",
        note="genesis_epoch has no ORM model; it is read by raw SQL in main.py.",
    ),
    # economy.py: herald_broadcasts, herald_subscriptions, herald_deliveries,
    # herald_webhooks, herald_templates.
    Plane(
        key="herald",
        name="HERALD",
        role="Broadcasts, subscriptions, deliveries, webhooks and templates.",
        accent="#E04E8A",
        has_route=False,
        status="CURRENT",
        note=(
            "HERALD also names the bazar member identity (bazar_heralds). "
            "The router was not inspected to confirm which this prefix serves."
        ),
    ),
    # identity.py + identity_sso.py: nine sealed tables.
    Plane(
        key="identity",
        name="IDENTITY",
        role="Tenants, sessions, API keys, SSO principals and audit events.",
        accent="#00B8D4",
        has_route=False,
        status="CURRENT",
    ),
    # No router, model or table was inspected for this prefix.
    # api/v1/kun.py: GET /v1/kun/claim-status -- profile registry verdicts.
    Plane(
        key="kun",
        name="KUN",
        role="Post-quantum proof profiles: claim status and verifier allowlist.",
        accent="#B455E8",
        has_route=False,
        status="CURRENT",
        note="GET /v1/kun/claim-status reports profile_registry verdicts verbatim; no proof verification is served over HTTP.",
    ),
    Plane(
        key="machina",
        name="MACHINA",
        role="Role not yet established from source.",
        accent="#8B9DC3",
        has_route=False,
        status="CURRENT",
        note="Confirmed name; role must be written from api/v1/machina.py.",
    ),
    # api/v1/oracle.py request fields: node_id, label, category,
    # relation_type.
    Plane(
        key="oracle",
        name="ORACLE",
        role="Concept graph: labelled nodes and typed relations between them.",
        accent="#BD10E0",
        has_route=False,
        status="CURRENT",
        note="Role inferred from request schema fields only.",
    ),
    # models/proxy.py "Harmos Proxy Plane Models": proxy_api_keys,
    # proxy_receipts; migration 0006_proxy_plane. See the report for the
    # plane-versus-alias argument.
    Plane(
        key="proxy",
        name="PROXY",
        role="OpenAI-compatible proxy writing one hash-chained receipt per call.",
        accent="#417505",
        has_route=False,
        status="CURRENT",
        note="Display name taken from models/proxy.py and migration 0006, not user-confirmed.",
    ),
    # No router, model or table was inspected for this prefix.
    Plane(
        key="sentinel",
        name="SENTINEL",
        role="Role not yet established from source.",
        accent="#C0C0C0",
        has_route=False,
        status="CURRENT",
        note="Confirmed name; role must be written from api/v1/sentinel.py.",
    ),
    # api/v1/stamp.py request fields: origin_country, destination_country,
    # hs_code.
    Plane(
        key="stamp",
        name="STAMP",
        role="Trade checks keyed on origin country, destination country and HS code.",
        accent="#FF6F00",
        has_route=False,
        status="CURRENT",
        note="Role inferred from request schema fields only.",
    ),
    # 17 mounted routes under /v1/studio; studio.py StudioAgentGuardrail ->
    # studio_agent_guardrails.
    Plane(
        key="studio",
        name="STUDIO",
        role="Agent builder \u2014 agents, guardrails, execution, benchmarks, packaging.",
        accent="#00C853",
        has_route=False,
        status="CURRENT",
    ),
    # sovereign.py: synod_transcripts; schemas/synod.py fields: proposal_id,
    # proposer_agent, initial_action, scenario_id, transcript_id.
    Plane(
        key="synod",
        name="SYNOD",
        role="Multi-agent review of proposed actions, with stored transcripts.",
        accent="#3F51B5",
        has_route=False,
        status="CURRENT",
    ),
    # economy.py: verdict_disputes, verdict_evidence, verdict_records,
    # verdict_timeline, verdict_citations.
    Plane(
        key="verdict",
        name="VERDICT",
        role="Disputes, evidence, rulings, timelines and precedent citations.",
        accent="#FF1744",
        has_route=False,
        status="CURRENT",
    ),
)


# ==============================================================================
NON_HTTP: frozenset[str] = frozenset()
# Reserved for prefixes that are mounted but absent from the OpenAPI schema.
# Currently empty: every mounted prefix appears in the schema, including
# /v1/ws/emit/receipt. The gate still checks the set, so adding a name here
# requires proving the schema does not serve it.


# SURFACES — mounted infrastructure prefixes that are not planes. Each carries
# its reason. Routers for these prefixes were not inspected in this revision;
# reasons rest on models, tables and module docstrings where cited, and on
# the prefix name otherwise.
# ==============================================================================

SURFACES: frozenset[str] = frozenset({
    # Gateway-wide liveness across planes (api/v1/system_bridge.py
    # system_health). Reads process state, the git commit and five plane
    # probes. Imports no model and owns no table.
    "system",
    # Recorded pre-settlement counters (system_bridge.pipeline_metrics).
    # No event store is initialized in this deployment. Owns no table.
    "pipeline",
    # Pre-settlement refusal log (system_bridge.vigil_refusals). Reads
    # harmos.lib.revocation. Owns no table.
    "vigil",
    # Serves the recorded advisor gate artifact from
    # dev/kun/advisor_gate_record.json (system_bridge.assurance_gate).
    # Owns no table.
    "assurance",
    # Authority policy, revocation and custody posture from
    # harmos.lib.key_class (system_bridge.authority_state). Owns no table.
    "authority",
    # Agent call entry point. Owns no table; agent definitions belong to
    # studio (studio_agent_guardrails).
    "agent",
    # Authentication for every plane over identity_* tables (identity.py).
    # Identity is not a confirmed plane name.
    "auth",
    # Decided surface: no model or table in harmos.models, not a confirmed
    # name. Metering serves planes, it is not one.
    "billing",
    # escrow_actions in core.py: a mechanism used by settlement flows, not a
    # confirmed name.
    "escrow",
    # Not REALM: realms live in bazar_realms (bazar.py). Its only table is
    # system_fleet_state (sovereign.py), which is system state, and it has
    # no confirmed display name. See the report.
    "fleet",
    # Publishes service and verification metadata. Owns no table.
    "manifest",
    # External marketplace integrators (M1 register, M2 verify).
    "marketplace",
    # Voice and text assistant. Serves public-text answers and text-to-speech
    # through an allowlist (Constraint C4). It is an interface over the planes,
    # not a product plane.
    "presenter",
    # Model Context Protocol transport. Exposes planes to agents, owns no
    # data.
    "mcp",
    # Read access to the Merkle log and its proofs (lib/merkle.py). The log
    # is shared infrastructure, not a product plane.
    "merkle",
    # policy_invariants (core.py): a shared invariant store, not a confirmed
    # name.
    "policies",
    # Public receipt verification across planes; models/proxy.py documents
    # GET /v1/receipts/{id}/verify as the proxy's public verifier.
    "receipts",
    # The PROOF panel: every value with provenance (services/proof_service.py,
    # ledger D158 §7). Reads counts and probes; owns no table.
    "proof",
    # Read access to the day tree, checkpoint log and registry status
    # (services/trees_service.py, ledger D158 §5). Reads ask_receipts and
    # epoch_anchors; owns no table. Shared infrastructure, not a plane.
    "trees",
    # Verification endpoint. Consumes receipts and proofs, owns no table.
    "verify",
    # waitlist_entries (core.py): a sign-up list, not a product plane.
    "waitlist",
    # WebSocket transport. Carries plane traffic, owns no data.
    "ws",
})


def _validate(planes: tuple[Plane, ...], surfaces: frozenset[str]) -> None:
    """Fail at import if the registry contradicts its own rules."""
    keys = [p.key for p in planes]
    duplicates = sorted({k for k in keys if keys.count(k) > 1})
    if duplicates:
        raise ValueError(f"plane keys registered more than once: {duplicates}")
    overlap = sorted(set(keys) & surfaces)
    if overlap:
        raise ValueError(f"prefixes in both PLANES and SURFACES: {overlap}")
    bad_surfaces = sorted(s for s in surfaces if not _KEY_RE.match(s))
    if bad_surfaces:
        raise ValueError(f"surface keys that are not bare prefixes: {bad_surfaces}")
    if list(keys) != sorted(keys):
        raise ValueError("PLANES must be ordered by key")


_validate(PLANES, SURFACES)


def plane_count() -> int:
    """The only permitted source of a public plane count."""
    return len(PLANES)


def planes_with_routes() -> tuple[Plane, ...]:
    """Planes whose frontend route has been verified to exist."""
    return tuple(p for p in PLANES if p.has_route)


def surfaces() -> frozenset[str]:
    """Mounted infrastructure prefixes that are not planes."""
    return SURFACES


def describe() -> list[dict[str, str | bool]]:
    """One dict per plane, in registry order, for a renderer."""
    return [
        {
            "key": p.key,
            "name": p.name,
            "role": p.role,
            "accent": p.accent,
            "has_route": p.has_route,
            "status": p.status,
            "note": p.note,
        }
        for p in PLANES
    ]
