# -*- coding: utf-8 -*-
"""Harmos Bazar — NOTIFICATION DISPATCHER (Drop 6)

USPTO Patent #63/915,788

The deal chain is the truth; this module is its voice. Every state change
on a deal already passes through one door — ``ChainWriter.seal`` — and
every leaf is hash-chained. Drop 6 hangs a second listener on that door:
the moment a leaf seals, the dispatcher decides WHO should hear about it,
WHAT plain-words sentence they receive, WHEN it is legal to wake them
(quiet hours), and THROUGH WHICH channel (WhatsApp at Key Day, dev echo
today). The deal plane never learns this module exists — observer
isolation means a notification hiccup can never hold a sealed leaf
hostage.

Doctrine, in order:

1. THE CHAIN LEADS. Notifications are derived FROM sealed leaves, never
   from in-memory intentions. If it didn't seal, it didn't happen, and
   nobody gets pinged about it. This is the same law the Synod court
   obeys when it reads only leaves as evidence.

2. THE ACTOR NEVER HEARS ABOUT THEIR OWN MOVE. You were there. The
   counterparty gets the signal; the actor gets the receipt in the UI.

3. PREFS ARE LAW. ``BazarNotificationPrefModel.wants()`` gates every
   event; ``channel = "none"`` is a hard stop; ``marketing`` does not
   exist here and never will — forced False at the prefs write door,
   and no event maps to it in this module.

4. QUIET HOURS DEFER, NEVER DROP. A signal raised inside a herald's
   quiet window is held in the outbox until the window ends, then sent
   by the next sweep. Sleep is sacred; truth is patient.

5. THE OUTBOX IS TAMPER-EVIDENT. Each herald's notifications form their
   own hash chain (``content_hash`` over prev + herald + event + body +
   ts). A marketplace that proves every deal can prove what it told you
   about the deal. Same discipline, smaller chain.

6. EVERY SEND IS HONEST ABOUT ITS CHANNEL. Dev echo mode marks rows
   ``sent`` with an ``echo`` receipt — the same doctrine as the OTP
   seam: the pipeline is real end to end; only the last mile is
   simulated until Key Day, and the row says so.

7. SIGNALS ARE CAPPED; JUSTICE IS NOT. Every send is money and
   attention, so routine signals are capped per herald per rolling
   hour (``RATE_CAP_PER_HOUR``) and a capped signal is RECORDED as
   dropped with its reason — never silent. Dispute and ruling signals
   are exempt: a court date does not queue behind room chatter.

Failure isolation: every public function here is safe to call from the
chain hot path. Errors are logged and swallowed into ``last_error`` —
the dispatcher reports its own failures in the outbox instead of
raising them into someone else's transaction.

The seams this module owns:
  register()            — self-runs at import; hangs the dispatcher on
                          ChainWriter's listener bus (bazar_deals).
  sweep_outbox()        — flushes due deferred/failed rows; rides the
                          chain's heartbeat (called opportunistically on
                          every event) and the herald's own log read.
  verify_herald_chain() — recomputes one herald's outbox seals; the
                          Explorer-grade tamper read.
  integration_report()  — sender mode + queue health for the sentinel
                          console's integration panel.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.database import AsyncSessionLocal
from harmos.models.bazar import (
    BazarDealModel,
    BazarHeraldModel,
    BazarListingModel,
    BazarNotificationModel,
    BazarNotificationPrefModel,
    utc_now,
)

logger = logging.getLogger(__name__)


# ==============================================================================
# SECTION 0: CONSTANTS — the vocabulary every other section speaks
# ==============================================================================

# Chain event → prefs bucket. The buckets mirror
# BazarNotificationPrefModel.DEFAULT_EVENTS exactly; "marketing" has no
# events mapped to it and never will.
EVENT_PREF_KEY: Dict[str, str] = {
    "opened":             "deal_state",
    "terms_updated":      "deal_state",
    "agreed":             "deal_state",
    "proof_sealed":       "deal_state",
    "proof_acknowledged": "deal_state",
    "tracking_added":     "deal_state",
    "delivered":          "deal_state",
    "sealed_digital":     "deal_state",
    "payload_accessed":   "deal_state",
    "confirmed":          "deal_state",
    "auto_completed":     "deal_state",
    "completed":          "deal_state",
    "cancelled":          "deal_state",
    "message":            "messages",
    "dispute_opened":     "disputes",
    "appeal_opened":      "disputes",
    "ruled":              "rulings",
    "appeal_ruled":       "rulings",
    "vouch_received":     "vouches",
}

# Statuses the outbox row can carry. Terminal: sent, dropped, failed.
STATUS_PENDING = "pending"      # waiting for its first send attempt
STATUS_DEFERRED = "deferred"    # quiet hours — held until deliver_at
STATUS_SENT = "sent"            # delivered (or echoed, receipt says which)
STATUS_FAILED = "failed"        # attempts exhausted — the row keeps why
STATUS_DROPPED = "dropped"      # prefs said no / channel none — recorded

MAX_ATTEMPTS = 3                # a signal retries twice, then fails honestly
RETRY_BACKOFF_S = 60            # linear: attempt n waits n minutes
SWEEP_BATCH = 50                # rows per opportunistic sweep
DEEP_LINK_BASE = "https://harmos.ai/#/bazar/deal"

# The cost doctrine: every WhatsApp send is money and attention. A runaway
# room (fifty messages in an hour) must never become fifty pings — so
# routine signals are rate-capped per herald per rolling hour, and the
# cap is RECORDED as a drop reason, never silent. Court signals (disputes,
# rulings) are exempt: justice does not queue behind chatter.
RATE_CAP_PER_HOUR = 6
RATE_CAP_WINDOW_S = 3600
RATE_CAP_EXEMPT = {"disputes", "rulings"}   # pref keys, not event types

# Why a signal was dropped — the vocabulary ``last_error`` speaks on
# dropped rows. A drop is a DECISION and the row must name it, so the
# herald reading their signal log sees "muted by you" or "rate cap",
# never a bare silence. Keep this list closed: UI renders by exact key.
DROP_REASON_PREF_MUTED = "muted by herald preference"
DROP_REASON_NO_BODY = "no message vocabulary for this event"
DROP_REASON_RATE_CAP = (f"rate cap: >{RATE_CAP_PER_HOUR} signals "
                        f"in the last hour")

DEFAULT_QUIET_TZ = "Asia/Karachi"   # pilot default; herald prefs override

# The 24-hour doctrine: Meta allows free-form business messages only
# inside a user-initiated window. Deal signals are business-initiated,
# so the WhatsApp path is TEMPLATE-ONLY and arms at Key Day when the
# approved template name lands in WHATSAPP_NOTICE_TEMPLATE. Until then
# the dev echo carries the pilot — and every row it touches says "echo".
WHATSAPP_NOTICE_TEMPLATE_ENV = "WHATSAPP_NOTICE_TEMPLATE"


def _new_id() -> str:
    return f"ntf_{uuid.uuid4().hex[:20]}"


def _content_hash(prev_hash: str, herald_id: str, event_type: str,
                  body: str, ts: float) -> str:
    """SHA-512(prev | herald | event | body | ts) — the outbox's own seal.

    Deliberately NOT the deal leaf hash: the outbox chain proves what the
    herald was TOLD; the deal chain proves what HAPPENED. Two chains, two
    truths, cross-checkable in the Explorer."""
    raw = f"{prev_hash}|{herald_id}|{event_type}|{body}|{ts:.6f}"
    return hashlib.sha512(raw.encode("utf-8")).hexdigest()


# ==============================================================================
# SECTION 1: RECIPIENT RESOLUTION — who should hear about this leaf
# ==============================================================================
#
# The rule of thumb: the actor acted; the OTHER side of the deal gets the
# signal. Engine moves (auto-complete, sweeps) have no actor, so both
# parties hear. Rulings are the court speaking TO both parties, so both
# hear regardless of who "acted".

#: Events where only the SELLER is signaled (buyer moved).
_SIGNAL_SELLER = {
    "opened",           # a buyer opened a room on the seller's listing
    "proof_sealed",     # buyer sealed a payment proof
    "payload_accessed", # buyer fetched the digital payload
}

#: Events where only the BUYER is signaled (seller moved).
_SIGNAL_BUYER = {
    "agreed",           # seller agreed to the terms — escrow window opens
    "proof_acknowledged",
    "tracking_added",   # the parcel has a number
    "sealed_digital",   # the digital goods landed
    "delivered",        # seller marked delivery — buyer should confirm
}

#: Events where the COUNTERPARTY of the actor is signaled.
_SIGNAL_COUNTERPARTY = {
    "terms_updated",    # one side re-drafted; the other must re-read
    "message",          # room chat
    "cancelled",        # whoever cancelled, the other side hears
    "dispute_opened",   # one side walked to the court door
    "appeal_opened",    # one side carried the file upstairs
}

#: Events where BOTH parties are signaled (the engine or the court spoke).
_SIGNAL_BOTH = {
    "confirmed",
    "auto_completed",
    "completed",
    "ruled",
    "appeal_ruled",
}


def resolve_recipients(event_type: str, deal: BazarDealModel,
                       actor_herald_id: Optional[str]) -> List[str]:
    """The herald IDs who should hear about this leaf. Empty list = the
    event is silent by design (unknown types fail closed — no spam from
    a vocabulary the dispatcher doesn't understand yet)."""
    seller, buyer = deal.seller_herald_id, deal.buyer_herald_id
    if event_type in _SIGNAL_SELLER:
        return [seller]
    if event_type in _SIGNAL_BUYER:
        return [buyer]
    if event_type in _SIGNAL_COUNTERPARTY:
        if actor_herald_id == seller:
            return [buyer]
        if actor_herald_id == buyer:
            return [seller]
        # Engine/system actor on a counterparty event — tell both.
        return [seller, buyer]
    if event_type in _SIGNAL_BOTH:
        return [seller, buyer]
    return []  # fail closed


# ==============================================================================
# SECTION 2: THE COMPOSER — plain words, one sentence, one link
# ==============================================================================
#
# WhatsApp is a interruption, not a dashboard. Every body is one or two
# plain sentences plus the deep link back to the deal room. No jargon:
# no "merkle", no "leaf", no "escrow state machine" — the deck has the
# detail; the signal has the meaning.

def _money(amount: Any, currency: Any) -> str:
    try:
        n = float(amount)
    except (TypeError, ValueError):
        return ""
    cur = str(currency or "").strip()
    return f"{cur} {n:,.2f}".strip()


def _deal_ref(deal: BazarDealModel) -> str:
    """The human handle: #4471, never the 64-char id."""
    return f"#{deal.deal_no}" if getattr(deal, "deal_no", None) else "your deal"


def _link(deal: BazarDealModel) -> str:
    return f"{DEEP_LINK_BASE}/{deal.deal_id}"


def compose_body(event_type: str, deal: BazarDealModel,
                 payload: Dict[str, Any], recipient_herald_id: str,
                 listing_title: Optional[str] = None) -> Optional[str]:
    """One plain-words body for (event, recipient). Returns None when the
    event is silent for this recipient — resolve_recipients already
    filtered, so None here means 'no honest sentence exists' and the row
    is recorded as dropped, never sent empty."""
    ref = _deal_ref(deal)
    money = _money(deal.price, deal.currency)
    title = (listing_title or "").strip()
    what = f"“{title}”" if title else ref
    link = _link(deal)

    # Payload garnish — when the leaf carries the fact, the sentence may
    # wear it. Everything is optional; a missing garnish never empties
    # the sentence.
    courier = str(payload.get("courier") or "").strip()
    tracking = str(payload.get("tracking_no") or payload.get("tracking")
                   or "").strip()
    claim = str(payload.get("claim") or payload.get("reason") or "").strip()
    if len(claim) > 120:
        claim = claim[:117] + "…"
    ruling = str(payload.get("outcome") or payload.get("winner") or ""
                 ).strip()

    templates: Dict[str, str] = {
        "opened":
            f"A buyer opened a deal room on {what} ({money}). "
            f"Terms are on the table: {link}",
        "terms_updated":
            f"Terms changed on deal {ref} ({money}). "
            f"Read before you agree: {link}",
        "agreed":
            f"Seller agreed on deal {ref} ({money}). "
            f"Your payment window is open: {link}",
        "proof_sealed":
            f"Buyer sealed a payment proof on deal {ref} ({money}). "
            f"Check it before you ship: {link}",
        "proof_acknowledged":
            f"Seller acknowledged your payment proof on deal {ref}. "
            f"Next: shipment or delivery: {link}",
        "tracking_added":
            (f"Deal {ref} shipped"
             + (f" via {courier}" if courier else "")
             + (f" — tracking {tracking}" if tracking else "")
             + f". Sealed in the room: {link}"),
        "delivered":
            f"Deal {ref} was marked delivered. Confirm receipt to settle: "
            f"{link}",
        "sealed_digital":
            f"Your digital goods for deal {ref} are sealed in the room: "
            f"{link}",
        "payload_accessed":
            f"The buyer opened the digital payload on deal {ref}. "
            f"The access is sealed on the chain: {link}",
        "confirmed":
            f"Deal {ref} is complete — receipt confirmed and sealed. "
            f"Your Verdict moved with it: {link}",
        "auto_completed":
            f"Deal {ref} auto-completed after the inspection window. "
            f"The chain has the full record: {link}",
        "completed":
            f"Deal {ref} closed clean. Receipt is sealed: {link}",
        "cancelled":
            f"Deal {ref} was cancelled. Nothing moved; the chain shows why: "
            f"{link}",
        "message":
            f"New message in deal {ref}: {link}",
        "dispute_opened":
            (f"A dispute was opened on deal {ref}"
             + (f": “{claim}”" if claim else "")
             + f". The court reads only sealed evidence — add yours: {link}"),
        "appeal_opened":
            f"Deal {ref} is going to the Synod — eight wards, blind "
            f"ballots: {link}",
        "ruled":
            (f"The court ruled on deal {ref}"
             + (f" — {ruling}" if ruling else "")
             + f". The ruling cites the chain: {link}"),
        "appeal_ruled":
            (f"The Synod ruled on the appeal for deal {ref}"
             + (f" — {ruling}" if ruling else "")
             + f". Final word, sealed: {link}"),
    }
    return templates.get(event_type)


# ==============================================================================
# SECTION 3: QUIET HOURS — defer, never drop
# ==============================================================================
#
# Prefs shape: {"start": "23:00", "end": "07:00", "tz": "Asia/Karachi"}.
# A window that crosses midnight (23:00 → 07:00) is the normal case.
# Inside the window → the row defers to the window's end. Outside → send
# now. Missing/invalid config → no quiet hours at all (fail open: a
# broken clock must never silence the truth).

def _parse_hhmm(value: Any) -> Optional[Tuple[int, int]]:
    """"23:00" → (23, 0). Returns None on anything malformed."""
    if not isinstance(value, str) or ":" not in value:
        return None
    head, _, tail = value.partition(":")
    try:
        hh, mm = int(head), int(tail)
    except ValueError:
        return None
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return hh, mm
    return None


def quiet_defer_until(quiet_hours: Optional[Dict[str, Any]],
                      now_utc: Optional[float] = None) -> Optional[float]:
    """Epoch seconds when the quiet window ends, or None if now is not
    quiet. Window arithmetic is done in the herald's own timezone — a
    quiet hour is about THEIR night, not the server's."""
    if not quiet_hours or not isinstance(quiet_hours, dict):
        return None
    start = _parse_hhmm(quiet_hours.get("start"))
    end = _parse_hhmm(quiet_hours.get("end"))
    if start is None or end is None or start == end:
        return None
    tz_name = str(quiet_hours.get("tz") or DEFAULT_QUIET_TZ)
    try:
        tz = ZoneInfo(tz_name)
    except Exception:  # unknown tz string — fail open
        logger.warning("quiet hours: unknown tz %r — ignoring window",
                       tz_name)
        return None

    now = datetime.fromtimestamp(
        now_utc if now_utc is not None else utc_now(),
        tz=timezone.utc).astimezone(tz)
    cur = now.hour * 60 + now.minute
    s = start[0] * 60 + start[1]
    e = end[0] * 60 + end[1]

    if s < e:            # same-day window, e.g. 13:00 → 15:00
        inside = s <= cur < e
    else:                # overnight window, e.g. 23:00 → 07:00
        inside = cur >= s or cur < e
    if not inside:
        return None

    # Window end, in the herald's tz, today or tomorrow as the wrap needs.
    end_dt = now.replace(hour=end[0], minute=end[1], second=0, microsecond=0)
    if end_dt <= now:
        end_dt += timedelta(days=1)
    return end_dt.astimezone(timezone.utc).timestamp()


# ==============================================================================
# SECTION 4: THE SENDER SEAM — dev echo today, WhatsApp template at Key Day
# ==============================================================================
#
# Same doctrine as the OTP seam (bazar_integrations.build_otp_sender):
# credentials decide, code does not change. The WhatsApp notice path is
# TEMPLATE-ONLY — Meta forbids free-form business-initiated text outside
# a 24h user window, and a marketplace that proves everything does not
# smuggle around its own channel's rules. The template lands at Key Day
# as WHATSAPP_NOTICE_TEMPLATE; until then the echo carries the pilot and
# every row it touches is receipted "echo", never "whatsapp".

class NoticeReceipt(dict):
    """A delivery receipt: {channel, mode, provider_id?, echo?, at}."""


class BazarAuthDevEchoSender:
    """Pilot sender: logs the body, receipts the echo. The pipeline is
    real — prefs, quiet hours, retry, the outbox chain — only the last
    mile is simulated, and the receipt says so."""

    mode = "dev_echo"

    async def send_notice(self, phone_e164: str, body: str,
                          **meta: Any) -> NoticeReceipt:
        logger.info("[BAZAR NOTICE · echo] to=%s event=%s :: %s",
                    phone_e164, meta.get("event_type", "?"), body)
        return NoticeReceipt(channel="whatsapp", mode=self.mode, echo=True,
                             at=utc_now())


class WhatsAppNoticeSender:
    """Key Day sender: approved-template delivery over the Meta Cloud API.

    Built only when the OTP credentials AND a notice template name are
    all present — all-or-nothing, partial config is treated as absent
    (the same honesty rule as bazar_integrations.whatsapp_credentials).
    """

    mode = "whatsapp"

    def __init__(self, token: str, phone_id: str, template: str,
                 lang: str = "en_US") -> None:
        self._token = token
        self._phone_id = phone_id
        self._template = template
        self._lang = lang
        self._endpoint = (f"https://graph.facebook.com/v21.0/"
                          f"{phone_id}/messages")

    async def send_notice(self, phone_e164: str, body: str,
                          **meta: Any) -> NoticeReceipt:
        import httpx  # local import — the sender is the only consumer

        payload = {
            "messaging_product": "whatsapp",
            "to": phone_e164.lstrip("+"),
            "type": "template",
            "template": {
                "name": self._template,
                "language": {"code": self._lang},
                "components": [
                    {"type": "body",
                     "parameters": [{"type": "text", "text": body}]},
                ],
            },
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                self._endpoint,
                headers={"Authorization": f"Bearer {self._token}",
                         "Content-Type": "application/json"},
                json=payload)
        if resp.status_code >= 400:
            raise NoticeDeliveryError(resp.status_code, resp.text[:400])
        data = resp.json() if resp.content else {}
        msg_id = None
        try:
            msg_id = data["messages"][0]["id"]
        except Exception as exc:  # receipt without an id is still a receipt
            logger.warning(
                "receipt without an id — channel=whatsapp mode=%s error=%s",
                self.mode, type(exc).__name__,
            )
        return NoticeReceipt(channel="whatsapp", mode=self.mode,
                             provider_id=msg_id, at=utc_now())


class NoticeDeliveryError(Exception):
    """The provider refused. Carries status + context into last_error —
    the outbox keeps the truth of WHY a signal never arrived."""

    def __init__(self, status: int, context: str) -> None:
        super().__init__(f"notice delivery refused: HTTP {status}")
        self.status = status
        self.context = context


def build_notice_sender() -> Any:
    """Env-decided seam. WhatsApp only when OTP credentials AND the
    notice template name are all set; dev echo otherwise. No code changes
    at Key Day — one more env var and the same pipeline goes real."""
    from harmos.services.bazar_integrations import whatsapp_credentials

    creds = whatsapp_credentials()
    template = os.environ.get(WHATSAPP_NOTICE_TEMPLATE_ENV, "").strip()
    if creds and template:
        return WhatsAppNoticeSender(
            token=creds["token"], phone_id=creds["phone_id"],
            template=template, lang=creds.get("lang", "en_US"))
    return BazarAuthDevEchoSender()


# ==============================================================================
# SECTION 5: THE DISPATCHER — leaf in, signals out
# ==============================================================================

class NotificationDispatcher:
    """One instance, registered on the chain bus at import time.

    The dispatch path, leaf → air:
      seal() fires → on_chain_event() → per recipient:
        prefs gate (wants) → compose body → quiet-hours check →
        outbox row (hash-chained) → immediate send or defer →
        receipt or last_error written back onto the row.

    Every step is isolated: one recipient's failure never touches
    another's, and no failure here ever reaches the deal transaction
    beyond a log line."""

    def __init__(self, sender: Optional[Any] = None) -> None:
        # Sender resolves lazily per send — env can change between
        # process start and Key Day without a code edit.
        self._sender_override = sender

    # ── session shape (identical contract to bazar_deals._OwnedSession) ──

    @staticmethod
    def _own(db: Optional[AsyncSession]) -> Tuple[AsyncSession, bool]:
        return (db, False) if db is not None else (AsyncSessionLocal(), True)

    # ── the chain entry point ────────────────────────────────────────────

    async def on_chain_event(self, event_type: str, deal: BazarDealModel,
                             payload: Optional[Dict[str, Any]] = None,
                             actor_herald_id: Optional[str] = None,
                             db: Optional[AsyncSession] = None) -> int:
        """One sealed leaf → N outbox rows. Returns how many rows were
        written (sent, deferred, or dropped — all three are recorded;
        silence is also a fact worth proving)."""
        payload = payload or {}
        recipients = resolve_recipients(event_type, deal, actor_herald_id)
        if not recipients:
            return 0

        s, owned = self._own(db)
        wrote = 0
        try:
            listing_title = await self._listing_title(s, deal.listing_id)
            for herald_id in recipients:
                try:
                    row = await self._dispatch_one(
                        s, herald_id, event_type, deal, payload,
                        listing_title)
                    if row is not None:
                        wrote += 1
                except Exception:  # noqa: BLE001 — recipient isolation
                    logger.exception(
                        "dispatch failed for %s on %s (%s)",
                        herald_id, deal.deal_id, event_type)
            if owned:
                await s.commit()
        except Exception:  # noqa: BLE001 — dispatcher isolation
            if owned:
                await s.rollback()
            logger.exception("dispatcher failed on %s (%s)",
                             deal.deal_id, event_type)
            return wrote
        finally:
            if owned:
                await s.close()

        # Opportunistic sweep: deferred rows whose window ended while the
        # marketplace slept ride the next event out. Zero cron, zero
        # extra machinery — the chain's own heartbeat flushes the outbox.
        if owned:
            try:
                await self.sweep_outbox(limit=SWEEP_BATCH)
            except Exception:  # noqa: BLE001
                logger.exception("opportunistic outbox sweep failed")
        return wrote

    # ── one recipient ────────────────────────────────────────────────────

    async def _dispatch_one(self, s: AsyncSession, herald_id: str,
                            event_type: str, deal: BazarDealModel,
                            payload: Dict[str, Any],
                            listing_title: Optional[str]
                            ) -> Optional[BazarNotificationModel]:
        pref_key = EVENT_PREF_KEY.get(event_type)
        if pref_key is None:
            return None  # unknown vocabulary fails closed upstream

        prefs = await self._prefs(s, herald_id)
        body = compose_body(event_type, deal, payload, herald_id,
                            listing_title)

        # The gates, in order of cheapness: body exists → pref wants →
        # channel is not "none" → rate cap. A refusal at any gate is
        # RECORDED as dropped — the outbox proves silence was a decision,
        # not a bug.
        if body is None or not prefs.wants(pref_key):
            row = await self._record(s, herald_id, deal, event_type,
                                     pref_key, body or "",
                                     prefs.channel, STATUS_DROPPED,
                                     deliver_at=None)
            row.last_error = (DROP_REASON_NO_BODY if body is None
                              else DROP_REASON_PREF_MUTED)
            await s.flush()
            return row

        if pref_key not in RATE_CAP_EXEMPT and await self._over_cap(
                s, herald_id):
            row = await self._record(s, herald_id, deal, event_type,
                                     pref_key, body, prefs.channel,
                                     STATUS_DROPPED, deliver_at=None)
            row.last_error = DROP_REASON_RATE_CAP
            await s.flush()
            return row

        defer_at = quiet_defer_until(prefs.quiet_hours)
        status = STATUS_DEFERRED if defer_at else STATUS_PENDING
        row = await self._record(s, herald_id, deal, event_type, pref_key,
                                 body, prefs.channel, status,
                                 deliver_at=defer_at)
        if status == STATUS_PENDING:
            await self._send_row(s, row, prefs)
        return row

    # ── outbox writes ────────────────────────────────────────────────────

    async def _record(self, s: AsyncSession, herald_id: str,
                      deal: BazarDealModel, event_type: str, pref_key: str,
                      body: str, channel: str, status: str,
                      deliver_at: Optional[float]
                      ) -> BazarNotificationModel:
        """Append the outbox row with the herald-chain seal."""
        prev = await self._herald_chain_head(s, herald_id)
        ts = utc_now()
        row = BazarNotificationModel(
            notification_id=_new_id(),
            herald_id=herald_id,
            deal_id=deal.deal_id,
            event_type=event_type,
            pref_key=pref_key,
            channel=channel,
            body=body,
            status=status,
            deliver_at=deliver_at,
            attempts=0,
            prev_hash=prev,
            content_hash=_content_hash(prev, herald_id, event_type, body, ts),
            created_at=ts,
        )
        s.add(row)
        await s.flush()
        return row

    async def _herald_chain_head(self, s: AsyncSession,
                                 herald_id: str) -> str:
        """The herald's latest content_hash — their outbox chain head."""
        row = (await s.execute(
            select(BazarNotificationModel.content_hash)
            .where(BazarNotificationModel.herald_id == herald_id)
            .order_by(BazarNotificationModel.id.desc())
            .limit(1)
        )).first()
        return row[0] if row else ""

    async def _prefs(self, s: AsyncSession,
                     herald_id: str) -> BazarNotificationPrefModel:
        """Prefs row, or the in-memory default (never persisted here —
        reading a preference must not create state)."""
        prefs = await s.get(BazarNotificationPrefModel, herald_id)
        return prefs if prefs is not None else BazarNotificationPrefModel(
            herald_id=herald_id)

    async def _listing_title(self, s: AsyncSession,
                             listing_id: Optional[str]) -> Optional[str]:
        if not listing_id:
            return None
        try:
            listing = await s.get(BazarListingModel, listing_id)
            return listing.title if listing else None
        except Exception:  # noqa: BLE001 — title is garnish, never fatal
            return None

    async def _over_cap(self, s: AsyncSession, herald_id: str) -> bool:
        """True when the herald already received RATE_CAP_PER_HOUR
        non-exempt signals inside the rolling window. Counts rows that
        actually went out or are queued to — dropped rows don't spend
        the budget (they never rang a phone)."""
        floor = utc_now() - RATE_CAP_WINDOW_S
        rows = (await s.execute(
            select(BazarNotificationModel.id)
            .where(BazarNotificationModel.herald_id == herald_id)
            .where(BazarNotificationModel.status.in_(
                [STATUS_SENT, STATUS_PENDING, STATUS_DEFERRED]))
            .where(BazarNotificationModel.created_at >= floor)
        )).scalars().all()
        return len(rows) >= RATE_CAP_PER_HOUR

    # ── the send ─────────────────────────────────────────────────────────

    async def _send_row(self, s: AsyncSession, row: BazarNotificationModel,
                        prefs: BazarNotificationPrefModel) -> None:
        """Send one row NOW (no quiet check — callers do that). Writes the
        receipt or the failure back onto the row; never raises."""
        herald = await s.get(BazarHeraldModel, row.herald_id)
        if herald is None or not getattr(herald, "phone_e164", None):
            row.status = STATUS_FAILED
            row.last_error = "herald missing or has no phone on file"
            await s.flush()
            return

        sender = self._sender_override or build_notice_sender()
        row.attempts = int(row.attempts or 0) + 1
        try:
            receipt = await sender.send_notice(
                herald.phone_e164, row.body, event_type=row.event_type)
            row.status = STATUS_SENT
            row.sent_at = utc_now()
            row.last_error = None
            row.receipt = dict(receipt)
        except Exception as exc:  # noqa: BLE001 — the row keeps the why
            row.last_error = str(exc)[:400]
            if row.attempts >= MAX_ATTEMPTS:
                row.status = STATUS_FAILED
            else:
                row.status = STATUS_PENDING
                row.deliver_at = utc_now() + RETRY_BACKOFF_S * row.attempts
            logger.warning("notice %s attempt %d failed: %s",
                           row.notification_id, row.attempts, exc)
        await s.flush()

    # ── the sweeper ──────────────────────────────────────────────────────

    async def sweep_outbox(self, limit: int = SWEEP_BATCH,
                           db: Optional[AsyncSession] = None) -> int:
        """Send every due row: deferred past deliver_at, pending retries
        whose backoff elapsed. Returns the count attempted. Safe to call
        from cron, a route, or the dispatcher's own heartbeat."""
        s, owned = self._own(db)
        tried = 0
        try:
            rows = (await s.execute(
                select(BazarNotificationModel)
                .where(BazarNotificationModel.status.in_(
                    [STATUS_PENDING, STATUS_DEFERRED]))
                .where(BazarNotificationModel.deliver_at.is_(None)
                       | (BazarNotificationModel.deliver_at <= utc_now()))
                .order_by(BazarNotificationModel.id)
                .limit(limit)
            )).scalars().all()
            for row in rows:
                prefs = await self._prefs(s, row.herald_id)
                # Re-check the quiet window at SEND time, not queue time —
                # a deferred row that wakes into a NEW quiet window goes
                # back to sleep rather than ringing at 03:59.
                defer_at = quiet_defer_until(prefs.quiet_hours)
                if defer_at and row.status == STATUS_DEFERRED:
                    row.deliver_at = defer_at
                    await s.flush()
                    continue
                tried += 1
                await self._send_row(s, row, prefs)
            if owned:
                await s.commit()
        except Exception:  # noqa: BLE001
            if owned:
                await s.rollback()
            logger.exception("outbox sweep failed")
        finally:
            if owned:
                await s.close()
        return tried

    async def resend_failed(self, herald_id: Optional[str] = None,
                            limit: int = 50,
                            db: Optional[AsyncSession] = None) -> int:
        """Operator recovery: move FAILED rows back to PENDING so the
        next sweep tries them again. Use after the channel is fixed (a
        token rotated, a template approved) — the failure stays visible
        in ``last_error`` until a successful send overwrites it, so the
        retry never launders the record. Scoped to one herald when asked;
        the whole outbox otherwise. Returns the rows re-armed."""
        s, owned = self._own(db)
        try:
            q = (select(BazarNotificationModel)
                 .where(BazarNotificationModel.status == STATUS_FAILED)
                 .order_by(BazarNotificationModel.id)
                 .limit(limit))
            if herald_id:
                q = q.where(BazarNotificationModel.herald_id == herald_id)
            rows = (await s.execute(q)).scalars().all()
            for row in rows:
                row.status = STATUS_PENDING
                row.attempts = 0
                row.deliver_at = None
            if owned:
                await s.commit()
            return len(rows)
        except Exception:  # noqa: BLE001
            if owned:
                await s.rollback()
            logger.exception("resend_failed failed")
            return 0
        finally:
            if owned:
                await s.close()

    # ── the read side — what was I told, and did it arrive ───────────────

    async def history(self, herald_id: str, limit: int = 20,
                      cursor: Optional[int] = None,
                      status: Optional[str] = None,
                      event_type: Optional[str] = None,
                      db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """The herald's own signal log, newest first. Status included —
        the UI shows SENT / QUEUED / DROPPED honestly, including the echo
        marker while the pilot lasts. ``status`` and ``event_type`` are
        optional drill-down filters (the passport's "only failures" view
        is a filter, not a second endpoint). Unknown filter values simply
        match nothing — the read path never raises on vocabulary."""
        s, owned = self._own(db)
        try:
            q = (select(BazarNotificationModel)
                 .where(BazarNotificationModel.herald_id == herald_id)
                 .order_by(BazarNotificationModel.id.desc())
                 .limit(limit + 1))
            if cursor:
                q = q.where(BazarNotificationModel.id < cursor)
            if status:
                q = q.where(BazarNotificationModel.status == status)
            if event_type:
                q = q.where(
                    BazarNotificationModel.event_type == event_type)
            rows = (await s.execute(q)).scalars().all()
            items = [r.to_dict() for r in rows[:limit]]
            return {
                "items": items,
                "next_cursor": rows[limit - 1].id if len(rows) > limit
                               else None,
            }
        finally:
            if owned:
                await s.close()

    async def herald_digest(self, herald_id: str,
                            db: Optional[AsyncSession] = None
                            ) -> Dict[str, Any]:
        """One herald's signal summary — counts by status and the newest
        signal's timestamp. The passport header renders this as a single
        glanceable line; cheaper than shipping the whole log."""
        s, owned = self._own(db)
        try:
            rows = (await s.execute(
                select(BazarNotificationModel.status,
                       BazarNotificationModel.created_at)
                .where(BazarNotificationModel.herald_id == herald_id)
                .order_by(BazarNotificationModel.id.desc())
            )).all()
            counts: Dict[str, int] = {}
            for st, _ts in rows:
                counts[st] = counts.get(st, 0) + 1
            return {
                "herald_id": herald_id,
                "total": len(rows),
                "by_status": counts,
                "last_signal_at": rows[0][1] if rows else None,
            }
        finally:
            if owned:
                await s.close()

    async def verify_herald_chain(self, herald_id: str,
                                  db: Optional[AsyncSession] = None
                                  ) -> Dict[str, Any]:
        """Walk one herald's outbox chain and recompute every seal —
        the same discipline as ChainWriter.verify_chain, aimed at the
        notification log. A marketplace that proves every deal also
        proves what it TOLD the herald about the deal: any edited body,
        deleted row, or reordered signal names the broken position.

        Returns the verify shape the Explorer speaks:
        {chain_length, verified, broken_at_id, computed_head}."""
        s, owned = self._own(db)
        try:
            rows = (await s.execute(
                select(BazarNotificationModel)
                .where(BazarNotificationModel.herald_id == herald_id)
                .order_by(BazarNotificationModel.id)
            )).scalars().all()

            prev = ""
            broken_at: Optional[str] = None
            for row in rows:
                expected = _content_hash(prev, row.herald_id,
                                         row.event_type, row.body,
                                         row.created_at)
                if row.prev_hash != prev or row.content_hash != expected:
                    broken_at = row.notification_id
                    break
                prev = row.content_hash

            return {
                "herald_id": herald_id,
                "chain_length": len(rows),
                "verified": broken_at is None,
                "broken_at_id": broken_at,
                "computed_head": prev if rows else None,
                "verified_at": utc_now(),
            }
        finally:
            if owned:
                await s.close()

    async def stats(self, db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Outbox health for the engine read: counts by status."""
        s, owned = self._own(db)
        try:
            rows = (await s.execute(
                select(BazarNotificationModel.status)
            )).scalars().all()
            counts: Dict[str, int] = {}
            for st in rows:
                counts[st] = counts.get(st, 0) + 1
            sender = self._sender_override or build_notice_sender()
            return {
                "status": "live",
                "sender_mode": getattr(sender, "mode", "unknown"),
                "by_status": counts,
                "checked_at": utc_now(),
            }
        finally:
            if owned:
                await s.close()

    async def integration_report(self, db: Optional[AsyncSession] = None
                                 ) -> Dict[str, Any]:
        """Sentinel-console seam: which sender is armed, how deep the
        queue runs, how old the oldest waiting row is, and exactly which
        env var would flip the seam — names only, never values. Mirrors
        bazar_integrations.integration_status() so the panel renders one
        vocabulary."""
        s, owned = self._own(db)
        try:
            pending = (await s.execute(
                select(BazarNotificationModel.created_at)
                .where(BazarNotificationModel.status.in_(
                    [STATUS_PENDING, STATUS_DEFERRED]))
                .order_by(BazarNotificationModel.created_at)
            )).scalars().all()
            sender = self._sender_override or build_notice_sender()
            oldest = pending[0] if pending else None
            return {
                "sender_mode": getattr(sender, "mode", "unknown"),
                "armed_by": (["WHATSAPP_TOKEN", "WHATSAPP_PHONE_ID",
                              WHATSAPP_NOTICE_TEMPLATE_ENV]
                             if getattr(sender, "mode", "") == "whatsapp"
                             else []),
                "missing_for_live": ([] if getattr(sender, "mode", "")
                                     == "whatsapp" else
                                     [WHATSAPP_NOTICE_TEMPLATE_ENV]),
                "queue_depth": len(pending),
                "oldest_waiting_s": (round(utc_now() - oldest)
                                     if oldest is not None else 0),
                "rate_cap_per_hour": RATE_CAP_PER_HOUR,
                "max_attempts": MAX_ATTEMPTS,
                "checked_at": utc_now(),
            }
        finally:
            if owned:
                await s.close()


# ==============================================================================
# SECTION 6: THE CHAIN BRIDGE — registering onto the one door
# ==============================================================================
#
# bazar_deals.ChainWriter.seal is the ONLY code that appends leaves. It
# calls every function in CHAIN_LISTENERS after the flush — observer
# isolation means our worst day is a log line, never a broken deal.

dispatcher = NotificationDispatcher()


async def _on_leaf_sealed(event_type: str, deal: BazarDealModel,
                          payload: Dict[str, Any],
                          actor_herald_id: Optional[str],
                          db: Optional[AsyncSession]) -> None:
    """Adapter: the bus's positional contract → the dispatcher's."""
    try:
        await dispatcher.on_chain_event(event_type, deal, payload,
                                        actor_herald_id, db)
    except Exception:  # noqa: BLE001 — belt over the bus's own suspenders
        logger.exception("notification bridge failed on %s (%s)",
                         deal.deal_id, event_type)


def register() -> None:
    """Idempotent registration onto the chain bus."""
    from harmos.services.bazar_deals import register_chain_listener

    register_chain_listener(_on_leaf_sealed)


register()  # self-registration at import — the bazar_reputation precedent


__all__ = [
    "DROP_REASON_NO_BODY",
    "DROP_REASON_PREF_MUTED",
    "DROP_REASON_RATE_CAP",
    "EVENT_PREF_KEY",
    "NoticeDeliveryError",
    "NoticeReceipt",
    "NotificationDispatcher",
    "build_notice_sender",
    "compose_body",
    "dispatcher",
    "quiet_defer_until",
    "register",
    "resolve_recipients",
]
