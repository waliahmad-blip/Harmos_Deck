# -*- coding: utf-8 -*-
"""Harmos ORM Models — Persistence Layer
USPTO Patent #63/915,788
"""
from harmos.models.core import (
    EscrowAction,
    ExecutionReceiptModel,
    MockAccount,
    MockERPOrder,
    MockERPVendor,
    PolicyInvariant,
    WaitlistEntry,
)
from harmos.models.sovereign import (
    ChronicleAuditEvent,
    SynodTranscriptModel,
    SystemFleetState,
)
from harmos.models.studio import StudioAgentGuardrail
from harmos.models.identity import (
    IdentityApiKeyModel,
    IdentityAuditEventModel,
    IdentityLoginAttemptModel,
    IdentitySessionModel,
    IdentityUserModel,
    IDENTITY_MODELS,
    IDENTITY_TABLES,
)
from harmos.models.identity_sso import (
    CAPABILITY_PURPOSES,
    IdentityCapabilityModel,
    IdentityCredentialModel,
    IdentityPrincipalModel,
)
from harmos.models.economy import (
    AgoraListing,
    AgoraOrder,
    AgoraOrderEvent,
    AgoraQuote,
    AgoraRating,
    CustodyHold,
    CustodyLedgerEntry,
    CustodyPayout,
    CustodySettlement,
    CustodyWallet,
    DisputeCase,
    DisputeTimelineEvent,
    EvidencePacket,
    HeraldBroadcast,
    HeraldDelivery,
    HeraldSubscription,
    HeraldTemplate,
    HeraldWebhook,
    PolicyHistoryEntry,
    PrecedentCitation,
    VerdictRecord,
    WithdrawalPolicy,
    WithdrawalRequest,
)

__all__ = [
    "IdentityApiKeyModel",
    "IdentityAuditEventModel",
    "IdentityLoginAttemptModel",
    "IdentitySessionModel",
    "IdentityUserModel",
    "IDENTITY_MODELS",
    "IDENTITY_TABLES",
    "EscrowAction",
    "ExecutionReceiptModel",
    "MockAccount",
    "MockERPOrder",
    "MockERPVendor",
    "PolicyInvariant",
    "WaitlistEntry",
    "ChronicleAuditEvent",
    "SynodTranscriptModel",
    "SystemFleetState",
    "StudioAgentGuardrail",
    "AgoraListing",
    "AgoraOrder",
    "AgoraOrderEvent",
    "AgoraQuote",
    "AgoraRating",
    "CustodyHold",
    "CustodyLedgerEntry",
    "CustodyPayout",
    "CustodySettlement",
    "CustodyWallet",
    "DisputeCase",
    "DisputeTimelineEvent",
    "EvidencePacket",
    "HeraldBroadcast",
    "HeraldDelivery",
    "HeraldSubscription",
    "HeraldTemplate",
    "HeraldWebhook",
    "PolicyHistoryEntry",
    "PrecedentCitation",
    "VerdictRecord",
    "WithdrawalPolicy",
    "WithdrawalRequest",
    "HeraldApiKeyModel",
    "ProxyReceiptModel",
    "EpochAnchorModel",
    "AnchorProofModel",
]
from harmos.models.bazar import *  # noqa: F401,F403 — Bazar plane (Drop 1)
from harmos.models.proxy import (  # Phase 23 — proxy plane
    HeraldApiKeyModel,
    ProxyReceiptModel,
)
import harmos.models.ask  # noqa: F401 - registers the Ask plane tables
from harmos.models.anchors import (  # Migration 0014 — epoch anchors + OTS proofs
    AnchorProofModel,
    EpochAnchorModel,
)
from harmos.models.legacy import LegacyReceiptCheckpointModel  # Migration 0016 — A4
# Migration 0019 — the shared rate-window table. It is defined beside the
# limiter that uses it (harmos.lib.rate_window) rather than in models/, so it
# must be imported here or Base.metadata never learns about it: create_all
# would build every table except this one, and the limiter would fail on a
# fresh database. Production survived only because migration 0019 creates it.
import harmos.lib.rate_window  # noqa: F401 - registers rate_windows

# Migration 0019 — the shared rate-window table. It is defined beside the
# limiter that uses it (harmos.lib.rate_window) rather than in models/, so it
# must be imported here or Base.metadata never learns about it: create_all
# would build every table except this one, and the limiter would fail on a
# fresh database. Production survived only because migration 0019 creates it.
import harmos.lib.rate_window  # noqa: F401 - registers rate_windows

# Migration 0027 — the seal ledger. Defined in lib/seal/models.py beside the
# writer that consumes it, so it must be imported here or create_all builds
# every table except these three and every sealed write fails on a fresh DB.
import harmos.lib.seal.models  # noqa: F401 - registers seal_streams/events/cutovers
# Oracle news (S8-oracle plane)
from harmos.models.oracle_news import (  # noqa: F401
    OracleNewsItemModel, OracleNewsCorrectionModel,
)
