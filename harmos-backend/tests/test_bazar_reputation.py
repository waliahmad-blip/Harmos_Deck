# -*- coding: utf-8 -*-
"""Bazar reputation proof suite — vouch economics, chain-derived Verdicts,
widgets, leaderboards, moderation, roster, square stats.

The Verdict engine is the reason this file is seal-backed: it recomputes a
number from sealed leaves and must agree with a projection that was built
the same way. Tests seal real events through ChainWriter and assert
agreement, then perturb the projection and assert disagreement — a check
that can only pass if the arithmetic actually walks the chain.

Vouch guards get a negative each, because vouching is the inflation attack
surface: self-vouch, low Verdict, duplicate pair, ring of two, and the
active-stake ceiling.
"""
from __future__ import annotations

import json
import secrets
import time
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.lib.bazar_event_seal import (
    BAZAR_EVENT_VERSION, BAZAR_EVENT_ALGORITHM, BAZAR_EVENT_DIGEST,
    sign_delegation)
from harmos.lib.key_class import declared_key_class
from harmos.lib.merkle import PQCSigner
from harmos.lib.revocation import RevocationList
from harmos.lib.revocation_store import STORE
from harmos.models.bazar import (
    BazarDealEventModel, BazarDealModel, BazarDisputeModel,
    BazarHeraldModel, BazarListingModel, BazarModerationFlagModel,
    BazarRealmMemberModel, BazarRealmModel, BazarSessionModel,
    BazarSignerModel, BazarVouchModel, BazarWidgetModel, DealState,
    DisputeState, HeraldStatus, ListingStatus, MemberRole, RealmStatus,
    VouchStatus, sha512_hex, utc_now)
from harmos.services import bazar_reputation
from harmos.services.bazar_deals import ChainWriter
from harmos.services.bazar_reputation import (
    CONTESTED_MARK_DELTA, DISPUTE_LOST_DELTA, DISPUTE_WON_DELTA,
    LEADERBOARD_MIN_DEALS, STARTING_VERDICT, VOUCH_BROKEN_DELTA,
    VOUCH_HONORED_DELTA, VOUCH_MAX_ACTIVE_PER_VOUCHER, VOUCH_MIN_VERDICT,
    VOUCH_WINDOW_DEALS, BazarReputationError, HeraldNotFoundError,
    LeaderboardService, ModerationError, ModerationService,
    RealmScoreService, RosterService, StatsService, VerdictEngine,
    VouchNotAllowedError, VouchNotFoundError, VouchService, WidgetNotFoundError,
    WidgetService, _on_deal_event, vouch_service)

REALM = "rlm_bazar_genesis"


# ══════════════════════════════════════════════════════════════════════════
# Fixtures and helpers
# ══════════════════════════════════════════════════════════════════════════

@pytest_asyncio.fixture()
async def db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/rep.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession,
                               expire_on_commit=False)
    async with maker() as session:
        yield session
    await engine.dispose()


@pytest.fixture()
def signer_env(monkeypatch, g3_genesis, g3_bundle):
    seed = secrets.token_hex(32)
    signer = PQCSigner(seed)
    genesis = g3_genesis
    monkeypatch.setenv(ChainWriter.SIGNER_SEED_ENV, seed)
    now = utc_now()
    key_class = declared_key_class()
    lst = RevocationList.issue(
        genesis, key_class=key_class, plane="bazar", sequence=1,
        issued_at=int(now), expires_at=int(now) + 3600, entries=[])
    existing = {}
    for plane in ("receipts", "ask"):
        try:
            existing[plane] = STORE.get(plane)
        except Exception:
            pass
    STORE.reset_for_tests()
    existing["bazar"] = lst
    STORE.install(existing, genesis_public_key_hex=genesis.public_key_hex)
    yield signer, genesis, key_class, now
    STORE.reset_for_tests()
    STORE.install(dict(g3_bundle),
                  genesis_public_key_hex=g3_genesis.public_key_hex)


async def _register_signer(db, signer, genesis, key_class, now):
    body = {
        "envelope_version": BAZAR_EVENT_VERSION,
        "algorithm_id": BAZAR_EVENT_ALGORITHM,
        "digest_algorithm": BAZAR_EVENT_DIGEST,
        "key_class": key_class, "key_id": signer.fingerprint,
        "public_key_hex": signer.public_key_hex, "plane": "bazar",
        "realm_scope": "*", "sequence": 1, "valid_from": str(now - 60),
        "valid_until": str(now + 3600),
    }
    signed = sign_delegation(genesis, body)
    db.add(BazarSignerModel(
        key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
        key_class=key_class, realm_scope="*", sequence=1,
        valid_from=str(now - 60), valid_until=str(now + 3600),
        delegation_body_json=json.dumps(signed.body, sort_keys=True),
        delegation_signature_hex=signed.signature_hex, status="ACTIVE"))
    await db.flush()


async def _herald(db, herald_id="HLD-A", *, verdict=STARTING_VERDICT,
                  status=HeraldStatus.ACTIVE, sealed=0, lost=0,
                  received=0, given=0):
    h = BazarHeraldModel(
        herald_id=herald_id, phone_e164=f"+1555{abs(hash(herald_id)) % 10**7}",
        phone_sha256=sha512_hex(herald_id.encode()),
        display_name=herald_id, status=status, verdict=verdict,
        sealed_deals=sealed, disputes_lost=lost,
        vouches_received=received, vouches_given=given, country_hint="US")
    db.add(h)
    await db.flush()
    return h


async def _realm(db, realm_id=REALM, *, owner="HLD-A", score=0):
    r = BazarRealmModel(realm_id=realm_id, slug=f"s-{realm_id}",
                        name="Realm", owner_herald_id=owner, realm_score=score,
                        status=RealmStatus.ACTIVE, member_count=0)
    db.add(r)
    await db.flush()
    return r


async def _deal(db, deal_id="deal_1", *, deal_no=1, buyer="HLD-A",
                seller="HLD-B", state=DealState.COMPLETED):
    d = BazarDealModel(
        deal_id=deal_id, deal_no=deal_no, realm_id=REALM, listing_id="lst_1",
        seller_herald_id=seller, buyer_herald_id=buyer, price=1.0,
        currency="USD", listing_type="physical", state=state)
    db.add(d)
    await db.flush()
    return d


async def _seal(db, deal, event_type, payload=None):
    return await ChainWriter.seal(db, deal, event_type,
                                  payload=payload or {}, post_state={})


async def _vouch(db, vouch_id="vch_1", *, voucher="HLD-A", vouchee="HLD-B",
                 status=VouchStatus.STAKED, observed=0, delta=None,
                 window=VOUCH_WINDOW_DEALS):
    v = BazarVouchModel(
        vouch_id=vouch_id, realm_id=REALM, voucher_herald_id=voucher,
        vouchee_herald_id=vouchee, status=status, deals_observed=observed,
        window_deals=window, outcome_delta=delta)
    db.add(v)
    await db.flush()
    return v


async def _widget(db, widget_id="wdg_1", *, herald="HLD-A", realm=REALM,
                  kind="verdict", active=True, views=0, clicks=0):
    w = BazarWidgetModel(
        widget_id=widget_id, realm_id=realm, herald_id=herald, kind=kind,
        theme="dark", size="compact", embed_key=f"key-{widget_id}",
        is_active=active, view_count=views, click_count=clicks)
    db.add(w)
    await db.flush()
    return w


async def _listing(db, listing_id="lst_1", *, status=ListingStatus.ACTIVE,
                   realm=REALM, published=1_700_000_000.0):
    lst = BazarListingModel(
        listing_id=listing_id, realm_id=realm, seller_herald_id="HLD-B",
        title="t", price=1.0, listing_type="physical", status=status,
        published_at=published)
    db.add(lst)
    await db.flush()
    return lst


async def _member(db, herald="HLD-B", *, realm=REALM,
                  role=MemberRole.MEMBER, active=True):
    m = BazarRealmMemberModel(realm_id=realm, herald_id=herald, role=role,
                              is_active=active)
    db.add(m)
    await db.flush()
    return m


# ══════════════════════════════════════════════════════════════════════════
# Vouch guards
# ══════════════════════════════════════════════════════════════════════════

class TestVouchGuards:
    @pytest.mark.asyncio
    async def test_self_vouch_refused(self, db):
        h = await _herald(db, "HLD-A", verdict=80)
        with pytest.raises(VouchNotAllowedError, match="yourself"):
            await VouchService().vouch(h, "HLD-A", db=db)

    @pytest.mark.asyncio
    async def test_low_verdict_refused(self, db):
        v = await _herald(db, "HLD-A", verdict=VOUCH_MIN_VERDICT - 1)
        await _herald(db, "HLD-B")
        with pytest.raises(VouchNotAllowedError) as exc:
            await VouchService().vouch(v, "HLD-B", db=db)
        assert exc.value.context["current"] == VOUCH_MIN_VERDICT - 1

    @pytest.mark.asyncio
    async def test_exactly_at_minimum_allowed(self, db):
        v = await _herald(db, "HLD-A", verdict=VOUCH_MIN_VERDICT)
        await _herald(db, "HLD-B")
        assert await VouchService().vouch(v, "HLD-B", db=db)

    @pytest.mark.asyncio
    async def test_missing_vouchee_refused(self, db):
        v = await _herald(db, "HLD-A", verdict=80)
        with pytest.raises(VouchNotAllowedError, match="cannot be vouched"):
            await VouchService().vouch(v, "HLD-GONE", db=db)

    @pytest.mark.asyncio
    async def test_inactive_vouchee_refused(self, db):
        v = await _herald(db, "HLD-A", verdict=80)
        await _herald(db, "HLD-B", status=HeraldStatus.SUSPENDED)
        with pytest.raises(VouchNotAllowedError):
            await VouchService().vouch(v, "HLD-B", db=db)

    @pytest.mark.asyncio
    async def test_duplicate_pair_refused_even_after_resolution(self, db):
        v = await _herald(db, "HLD-A", verdict=80)
        await _herald(db, "HLD-B")
        await _vouch(db, "vch_old", status=VouchStatus.BROKEN)
        with pytest.raises(VouchNotAllowedError) as exc:
            await VouchService().vouch(v, "HLD-B", db=db)
        assert exc.value.context["prior_status"] == VouchStatus.BROKEN

    @pytest.mark.asyncio
    async def test_reverse_staked_is_a_ring(self, db):
        v = await _herald(db, "HLD-A", verdict=80)
        await _herald(db, "HLD-B")
        await _vouch(db, "vch_rev", voucher="HLD-B", vouchee="HLD-A")
        with pytest.raises(VouchNotAllowedError, match="rings"):
            await VouchService().vouch(v, "HLD-B", db=db)

    @pytest.mark.asyncio
    async def test_reverse_released_is_not_a_ring(self, db):
        v = await _herald(db, "HLD-A", verdict=80)
        await _herald(db, "HLD-B")
        await _vouch(db, "vch_rev", voucher="HLD-B", vouchee="HLD-A",
                     status=VouchStatus.RELEASED)
        assert await VouchService().vouch(v, "HLD-B", db=db)

    @pytest.mark.asyncio
    async def test_active_ceiling(self, db):
        v = await _herald(db, "HLD-A", verdict=80)
        for i in range(VOUCH_MAX_ACTIVE_PER_VOUCHER):
            await _herald(db, f"HLD-X{i}")
            await _vouch(db, f"vch_{i}", vouchee=f"HLD-X{i}")
        await _herald(db, "HLD-Z")
        with pytest.raises(VouchNotAllowedError, match="active vouches"):
            await VouchService().vouch(v, "HLD-Z", db=db)


class TestVouchCreate:
    @pytest.mark.asyncio
    async def test_creates_stake_and_counts(self, db):
        v = await _herald(db, "HLD-A", verdict=80)
        b = await _herald(db, "HLD-B")
        row = await VouchService().vouch(v, "HLD-B", note="  solid  ", db=db)
        assert row.status == VouchStatus.STAKED
        assert row.window_deals == VOUCH_WINDOW_DEALS
        assert row.note == "solid"
        assert row.note_sha256 == sha512_hex(b"solid")
        assert v.vouches_given == 1
        assert b.vouches_received == 1

    @pytest.mark.asyncio
    async def test_blank_note_is_none(self, db):
        v = await _herald(db, "HLD-A", verdict=80)
        await _herald(db, "HLD-B")
        row = await VouchService().vouch(v, "HLD-B", note="   ", db=db)
        assert row.note is None and row.note_sha256 is None

    @pytest.mark.asyncio
    async def test_note_truncated(self, db):
        v = await _herald(db, "HLD-A", verdict=80)
        await _herald(db, "HLD-B")
        row = await VouchService().vouch(v, "HLD-B", note="x" * 900, db=db)
        assert len(row.note) == 500


# ══════════════════════════════════════════════════════════════════════════
# Vouch observation
# ══════════════════════════════════════════════════════════════════════════

class TestVouchObservation:
    @pytest.mark.asyncio
    async def test_completion_advances_both_parties(self, db):
        await _herald(db, "HLD-A")
        await _herald(db, "HLD-B")
        a = await _vouch(db, "vch_a", voucher="HLD-C", vouchee="HLD-A")
        b = await _vouch(db, "vch_b", voucher="HLD-C", vouchee="HLD-B")
        deal = await _deal(db)
        n = await vouch_service.observe_deal_completed(db, deal)
        assert n == 2
        assert a.deals_observed == 1 and b.deals_observed == 1

    @pytest.mark.asyncio
    async def test_window_completion_honors_and_pays(self, db):
        await _herald(db, "HLD-A")
        voucher = await _herald(db, "HLD-C", verdict=50)
        v = await _vouch(db, "vch_a", voucher="HLD-C", vouchee="HLD-A",
                         observed=VOUCH_WINDOW_DEALS - 1)
        deal = await _deal(db)
        await vouch_service.observe_deal_completed(db, deal)
        assert v.status == VouchStatus.HONORED
        assert v.outcome_delta == VOUCH_HONORED_DELTA
        assert v.resolved_at is not None
        assert voucher.verdict == 50 + VOUCH_HONORED_DELTA

    @pytest.mark.asyncio
    async def test_resolved_vouch_not_advanced(self, db):
        await _herald(db, "HLD-A")
        await _vouch(db, "vch_a", voucher="HLD-C", vouchee="HLD-A",
                     status=VouchStatus.HONORED)
        deal = await _deal(db)
        assert await vouch_service.observe_deal_completed(db, deal) == 0

    @pytest.mark.asyncio
    async def test_dispute_lost_breaks_all_stakes(self, db):
        await _herald(db, "HLD-A")
        for i, c in enumerate(("HLD-C", "HLD-D")):
            await _herald(db, c, verdict=50)
            await _vouch(db, f"vch_{i}", voucher=c, vouchee="HLD-A")
        n = await vouch_service.observe_dispute_lost(db, "HLD-A")
        assert n == 2
        rows = (await db.execute(select(BazarVouchModel))).scalars().all()
        assert all(r.status == VouchStatus.BROKEN for r in rows)
        assert all(r.outcome_delta == VOUCH_BROKEN_DELTA for r in rows)

    @pytest.mark.asyncio
    async def test_broken_hits_the_voucher_not_the_vouchee(self, db):
        vouchee = await _herald(db, "HLD-A", verdict=50)
        voucher = await _herald(db, "HLD-C", verdict=50)
        await _vouch(db, "vch_a", voucher="HLD-C", vouchee="HLD-A")
        await vouch_service.observe_dispute_lost(db, "HLD-A")
        assert voucher.verdict == 50 + VOUCH_BROKEN_DELTA
        assert vouchee.verdict == 50


class TestVouchRelease:
    @pytest.mark.asyncio
    async def test_release_records_zero_delta(self, db):
        v = await _herald(db, "HLD-A")
        row = await _vouch(db, "vch_a", voucher="HLD-A")
        out = await vouch_service.release("vch_a", v, db=db)
        assert out.status == VouchStatus.RELEASED
        assert out.outcome_delta == 0
        assert v.verdict == STARTING_VERDICT

    @pytest.mark.asyncio
    async def test_only_voucher_may_release(self, db):
        await _herald(db, "HLD-A")
        other = await _herald(db, "HLD-C")
        await _vouch(db, "vch_a", voucher="HLD-A")
        with pytest.raises(VouchNotAllowedError, match="only the voucher"):
            await vouch_service.release("vch_a", other, db=db)

    @pytest.mark.asyncio
    async def test_missing_vouch(self, db):
        v = await _herald(db, "HLD-A")
        with pytest.raises(VouchNotFoundError):
            await vouch_service.release("nope", v, db=db)

    @pytest.mark.asyncio
    async def test_already_resolved(self, db):
        v = await _herald(db, "HLD-A")
        await _vouch(db, "vch_a", voucher="HLD-A", status=VouchStatus.BROKEN)
        with pytest.raises(VouchNotAllowedError, match="already resolved"):
            await vouch_service.release("vch_a", v, db=db)

    @pytest.mark.asyncio
    async def test_listings(self, db):
        await _vouch(db, "vch_a", voucher="HLD-A", vouchee="HLD-B")
        assert [r["vouch_id"] for r in await vouch_service.vouches_for(
            "HLD-B", db=db)] == ["vch_a"]
        assert [r["vouch_id"] for r in await vouch_service.vouches_by(
            "HLD-A", db=db)] == ["vch_a"]


# ══════════════════════════════════════════════════════════════════════════
# Verdict engine — real seals
# ══════════════════════════════════════════════════════════════════════════

class TestVerdictRecompute:
    @pytest.mark.asyncio
    async def test_missing_herald(self, db):
        with pytest.raises(HeraldNotFoundError):
            await VerdictEngine.recompute_from_chains("HLD-GONE", db=db)

    @pytest.mark.asyncio
    async def test_no_history_is_starting_verdict(self, db):
        await _herald(db, "HLD-A", verdict=STARTING_VERDICT)
        out = await VerdictEngine.recompute_from_chains("HLD-A", db=db)
        assert out["recomputed_verdict"] == STARTING_VERDICT
        assert out["agrees"] is True

    @pytest.mark.asyncio
    async def test_agrees_with_a_truthfully_built_projection(self, db,
                                                             signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        await _herald(db, "HLD-A", verdict=44)

        d1 = await _deal(db, "deal_1", deal_no=1)
        await _seal(db, d1, "completed")
        d2 = await _deal(db, "deal_2", deal_no=2)
        await _seal(db, d2, "ruled", {"tier": 1, "outcome": "seller_favored"})
        d3 = await _deal(db, "deal_3", deal_no=3, buyer="HLD-A")
        await _seal(db, d3, "ruled", {"tier": 1, "outcome": "buyer_favored"})
        d4 = await _deal(db, "deal_4", deal_no=4)
        await _seal(db, d4, "ruled", {"tier": 3, "outcome": "contested"})
        d5 = await _deal(db, "deal_5", deal_no=5)
        await _seal(db, d5, "ruled", {"tier": 1, "outcome": "cancel_deal"})
        await _vouch(db, "vch_a", voucher="HLD-A", vouchee="HLD-Z",
                     status=VouchStatus.HONORED, delta=VOUCH_HONORED_DELTA)

        out = await VerdictEngine.recompute_from_chains("HLD-A", db=db)
        # 50 +1 completion -8 lost +2 won -2 contested +0 cancel +1 vouch
        # HLD-A is the buyer: seller_favored is a LOSS for them.
        assert out["recomputed_verdict"] == 44
        assert out["components"]["disputes_won"] == 1
        assert out["components"]["disputes_lost"] == 1
        assert out["components"]["contested_marks"] == 1
        assert out["agrees"] is True

    @pytest.mark.asyncio
    async def test_disagreement_is_reported(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        await _herald(db, "HLD-A", verdict=99)
        d = await _deal(db)
        await _seal(db, d, "completed")
        out = await VerdictEngine.recompute_from_chains("HLD-A", db=db)
        assert out["recomputed_verdict"] == STARTING_VERDICT + 1
        assert out["agrees"] is False

    @pytest.mark.asyncio
    async def test_cancel_ruling_moves_nobody(self, db, signer_env):
        """A cancel is not a win — the gate must come before the side compare."""
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        await _herald(db, "HLD-A", verdict=STARTING_VERDICT)
        d = await _deal(db)
        await _seal(db, d, "ruled", {"tier": 1, "outcome": "cancel_deal"})
        out = await VerdictEngine.recompute_from_chains("HLD-A", db=db)
        assert out["recomputed_verdict"] == STARTING_VERDICT
        assert out["components"]["disputes_won"] == 0
        assert out["components"]["disputes_lost"] == 0

    @pytest.mark.asyncio
    async def test_ceiling_clamped(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        await _herald(db, "HLD-A", verdict=100)
        for i in range(60):
            d = await _deal(db, f"deal_{i}", deal_no=i)
            await _seal(db, d, "completed")
        out = await VerdictEngine.recompute_from_chains("HLD-A", db=db)
        assert out["recomputed_verdict"] == 100

    @pytest.mark.asyncio
    async def test_floor_clamped(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        await _herald(db, "HLD-A", verdict=0)
        for i in range(10):
            d = await _deal(db, f"deal_{i}", deal_no=i, buyer="HLD-A",
                            seller="HLD-B")
            await _seal(db, d, "ruled",
                        {"tier": 1, "outcome": "seller_favored"})
        out = await VerdictEngine.recompute_from_chains("HLD-A", db=db)
        assert out["recomputed_verdict"] == 0

    @pytest.mark.asyncio
    async def test_other_heralds_deals_ignored(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        await _herald(db, "HLD-A", verdict=STARTING_VERDICT)
        d = await _deal(db, buyer="HLD-X", seller="HLD-Y")
        await _seal(db, d, "completed")
        out = await VerdictEngine.recompute_from_chains("HLD-A", db=db)
        assert out["components"]["sealed_deals"] == 0


class TestVerdictRebuild:
    @pytest.mark.asyncio
    async def test_agreeing_rebuild_does_not_write(self, db):
        h = await _herald(db, "HLD-A", verdict=STARTING_VERDICT)
        out = await VerdictEngine.rebuild_projection("HLD-A", db=db)
        assert out["rebuilt"] is False
        assert h.verdict == STARTING_VERDICT

    @pytest.mark.asyncio
    async def test_disagreeing_rebuild_writes_chain_value(self, db,
                                                          signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        h = await _herald(db, "HLD-A", verdict=99)
        d = await _deal(db)
        await _seal(db, d, "completed")
        out = await VerdictEngine.rebuild_projection("HLD-A", db=db)
        assert out["rebuilt"] is True
        assert h.verdict == STARTING_VERDICT + 1

    @pytest.mark.asyncio
    async def test_rebuild_missing_herald(self, db):
        with pytest.raises(HeraldNotFoundError):
            await VerdictEngine.rebuild_projection("HLD-GONE", db=db)


# ══════════════════════════════════════════════════════════════════════════
# Realm score
# ══════════════════════════════════════════════════════════════════════════

class TestRealmScore:
    @pytest.mark.asyncio
    async def test_missing_realm(self, db):
        with pytest.raises(HeraldNotFoundError):
            await RealmScoreService.recompute("rlm_none", db=db)

    @pytest.mark.asyncio
    async def test_no_members_defaults_to_starting(self, db):
        await _realm(db)
        out = await RealmScoreService.recompute(REALM, db=db)
        assert out["avg_verdict"] == STARTING_VERDICT
        assert out["realm_score"] == STARTING_VERDICT
        assert out["dispute_rate_bps"] == 0

    @pytest.mark.asyncio
    async def test_member_average_used(self, db):
        r = await _realm(db)
        await _herald(db, "HLD-A", verdict=80)
        await _herald(db, "HLD-B", verdict=60)
        await _member(db, "HLD-A")
        await _member(db, "HLD-B")
        out = await RealmScoreService.recompute(REALM, db=db)
        assert out["avg_verdict"] == 70.0
        assert r.member_count == 2

    @pytest.mark.asyncio
    async def test_dispute_discount(self, db):
        r = await _realm(db)
        await _herald(db, "HLD-A", verdict=80)
        await _member(db, "HLD-A")
        await _deal(db, "d1", deal_no=1, state=DealState.RESOLVED)
        await _deal(db, "d2", deal_no=2, state=DealState.COMPLETED)
        out = await RealmScoreService.recompute(REALM, db=db)
        # bps 5000 → raw discount 100 → capped at 20 → 80 - 20 = 60
        assert out["dispute_rate_bps"] == 5000
        assert out["realm_score"] == 60
        assert r.realm_score == 60

    @pytest.mark.asyncio
    async def test_inactive_members_excluded(self, db):
        await _realm(db)
        await _herald(db, "HLD-A", verdict=90)
        await _herald(db, "HLD-B", verdict=10)
        await _member(db, "HLD-A")
        await _member(db, "HLD-B", active=False)
        out = await RealmScoreService.recompute(REALM, db=db)
        assert out["avg_verdict"] == 90.0


# ══════════════════════════════════════════════════════════════════════════
# Widgets
# ══════════════════════════════════════════════════════════════════════════

class TestWidgets:
    @pytest.mark.asyncio
    async def test_validation(self, db):
        h = await _herald(db, "HLD-A")
        svc = WidgetService()
        with pytest.raises(BazarReputationError, match="kind"):
            await svc.create_widget(h, kind="bogus", db=db)
        with pytest.raises(BazarReputationError, match="theme"):
            await svc.create_widget(h, theme="bogus", db=db)
        with pytest.raises(BazarReputationError, match="size"):
            await svc.create_widget(h, size="bogus", db=db)

    @pytest.mark.asyncio
    async def test_personal_badge_payload(self, db):
        await _herald(db, "HLD-A", verdict=77, sealed=4)
        await _widget(db)
        out = await WidgetService().badge_payload("key-wdg_1", db=db)
        assert out["verdict"] == 77
        assert out["sealed_deals"] == 4
        assert out["herald_id"] == "HLD-A"

    @pytest.mark.asyncio
    async def test_realm_badge_payload(self, db):
        await _realm(db, score=42)
        await _widget(db, herald=None)
        out = await WidgetService().badge_payload("key-wdg_1", db=db)
        assert out["realm_score"] == 42
        assert out["realm_slug"] == f"s-{REALM}"

    @pytest.mark.asyncio
    async def test_missing_and_revoked(self, db):
        with pytest.raises(WidgetNotFoundError):
            await WidgetService().badge_payload("nope", db=db)
        await _herald(db, "HLD-A")
        await _widget(db, active=False)
        with pytest.raises(WidgetNotFoundError):
            await WidgetService().badge_payload("key-wdg_1", db=db)

    @pytest.mark.asyncio
    async def test_inactive_owner(self, db):
        await _herald(db, "HLD-A", status=HeraldStatus.SUSPENDED)
        await _widget(db)
        with pytest.raises(WidgetNotFoundError, match="owner unavailable"):
            await WidgetService().badge_payload("key-wdg_1", db=db)

    @pytest.mark.asyncio
    async def test_telemetry_increments(self, db):
        w = await _widget(db)
        svc = WidgetService()
        await svc.record_view("key-wdg_1", db=db)
        await svc.record_click("key-wdg_1", db=db)
        assert w.view_count == 1 and w.click_count == 1

    @pytest.mark.asyncio
    async def test_telemetry_missing_key_is_silent(self, db):
        await WidgetService().record_view("nope", db=db)
        await WidgetService().record_click("nope", db=db)

    @pytest.mark.asyncio
    async def test_my_widgets_active_only(self, db):
        h = await _herald(db, "HLD-A")
        await _widget(db, "wdg_1")
        await _widget(db, "wdg_2", active=False)
        rows = await WidgetService().my_widgets(h, db=db)
        assert [r["widget_id"] for r in rows] == ["wdg_1"]

    @pytest.mark.asyncio
    async def test_revoke_requires_owner(self, db):
        await _herald(db, "HLD-A")
        other = await _herald(db, "HLD-C")
        await _widget(db)
        with pytest.raises(WidgetNotFoundError):
            await WidgetService().revoke_widget("wdg_1", other, db=db)


# ══════════════════════════════════════════════════════════════════════════
# Leaderboard and passport
# ══════════════════════════════════════════════════════════════════════════

class TestLeaderboard:
    @pytest.mark.asyncio
    async def test_requires_a_sealed_deal(self, db):
        await _herald(db, "HLD-A", verdict=90, sealed=0)
        await _herald(db, "HLD-B", verdict=60,
                      sealed=LEADERBOARD_MIN_DEALS)
        rows = await LeaderboardService().top_heralds(db=db)
        assert [r["herald_id"] for r in rows] == ["HLD-B"]

    @pytest.mark.asyncio
    async def test_ordering_and_rank(self, db):
        await _herald(db, "HLD-A", verdict=60, sealed=1)
        await _herald(db, "HLD-B", verdict=90, sealed=1)
        rows = await LeaderboardService().top_heralds(db=db)
        assert [r["herald_id"] for r in rows] == ["HLD-B", "HLD-A"]
        assert [r["rank"] for r in rows] == [1, 2]

    @pytest.mark.asyncio
    async def test_inactive_excluded(self, db):
        await _herald(db, "HLD-A", verdict=99, sealed=5,
                      status=HeraldStatus.SUSPENDED)
        assert await LeaderboardService().top_heralds(db=db) == []

    @pytest.mark.asyncio
    async def test_realm_filter(self, db):
        await _realm(db)
        await _herald(db, "HLD-A", sealed=1)
        await _herald(db, "HLD-B", sealed=1)
        await _member(db, "HLD-A")
        rows = await LeaderboardService().top_heralds(realm_id=REALM, db=db)
        assert [r["herald_id"] for r in rows] == ["HLD-A"]

    @pytest.mark.asyncio
    async def test_limit_clamped(self, db):
        for i in range(3):
            await _herald(db, f"HLD-{i}", sealed=1)
        assert len(await LeaderboardService().top_heralds(limit=0, db=db)) == 1

    @pytest.mark.asyncio
    async def test_trust_block_present(self, db):
        await _herald(db, "HLD-A", sealed=1)
        rows = await LeaderboardService().top_heralds(db=db)
        assert "trust" in rows[0]

    @pytest.mark.asyncio
    async def test_passport_shape(self, db):
        await _herald(db, "HLD-A", sealed=3)
        await _vouch(db, "vch_a", voucher="HLD-A", vouchee="HLD-Z")
        out = await LeaderboardService().passport("HLD-A", db=db)
        assert out["phone_e164"] is None
        assert out["vouch_stakes_active"] == 1
        assert "trust" in out

    @pytest.mark.asyncio
    async def test_passport_burned(self, db):
        await _herald(db, "HLD-A", status=HeraldStatus.BURNED)
        with pytest.raises(HeraldNotFoundError):
            await LeaderboardService().passport("HLD-A", db=db)


# ══════════════════════════════════════════════════════════════════════════
# Moderation
# ══════════════════════════════════════════════════════════════════════════

class TestModeration:
    @pytest.mark.asyncio
    async def test_reason_required(self, db):
        await _herald(db, "HLD-A")
        with pytest.raises(ModerationError, match="reason is required"):
            await ModerationService().suspend_herald("HLD-A", "  ", db=db)

    @pytest.mark.asyncio
    async def test_missing_herald(self, db):
        with pytest.raises(HeraldNotFoundError):
            await ModerationService().suspend_herald("HLD-X", "r", db=db)

    @pytest.mark.asyncio
    async def test_burned_cannot_be_suspended(self, db):
        await _herald(db, "HLD-A", status=HeraldStatus.BURNED)
        with pytest.raises(ModerationError, match="burned"):
            await ModerationService().suspend_herald("HLD-A", "r", db=db)

    @pytest.mark.asyncio
    async def test_suspend_revokes_and_releases(self, db):
        h = await _herald(db, "HLD-A")
        db.add(BazarSessionModel(jti="j1", herald_id="HLD-A",
                                 expires_at=utc_now() + 999))
        await _vouch(db, "vch_a", voucher="HLD-C", vouchee="HLD-A")
        out = await ModerationService().suspend_herald("HLD-A", "spam", db=db)
        assert out["sessions_revoked"] == 1
        assert out["vouches_released"] == 1
        assert h.status == HeraldStatus.SUSPENDED
        v = (await db.execute(select(BazarVouchModel))).scalars().one()
        assert v.status == VouchStatus.RELEASED
        assert v.outcome_delta == 0

    @pytest.mark.asyncio
    async def test_suspend_keeps_verdict(self, db):
        h = await _herald(db, "HLD-A", verdict=73, sealed=4)
        await ModerationService().suspend_herald("HLD-A", "r", db=db)
        assert h.verdict == 73 and h.sealed_deals == 4

    @pytest.mark.asyncio
    async def test_already_suspended(self, db):
        await _herald(db, "HLD-A", status=HeraldStatus.SUSPENDED)
        out = await ModerationService().suspend_herald("HLD-A", "r", db=db)
        assert out["already"] is True

    @pytest.mark.asyncio
    async def test_reinstate(self, db):
        h = await _herald(db, "HLD-A", status=HeraldStatus.SUSPENDED)
        await ModerationService().reinstate_herald("HLD-A", "appeal won", db=db)
        assert h.status == HeraldStatus.ACTIVE

    @pytest.mark.asyncio
    async def test_reinstate_requires_suspension(self, db):
        await _herald(db, "HLD-A")
        with pytest.raises(ModerationError, match="not suspended"):
            await ModerationService().reinstate_herald("HLD-A", "r", db=db)

    @pytest.mark.asyncio
    async def test_remove_member_by_owner(self, db):
        r = await _realm(db, owner="HLD-OWN")
        await _member(db, "HLD-B")
        r.member_count = 3
        out = await ModerationService().remove_realm_member(
            REALM, "HLD-B", "HLD-OWN", "rules", db=db)
        assert out["ok"] is True
        assert r.member_count == 2
        m = (await db.execute(select(BazarRealmMemberModel))).scalars().one()
        assert m.is_active is False and m.removed_reason == "rules"

    @pytest.mark.asyncio
    async def test_moderator_may_remove(self, db):
        await _realm(db, owner="HLD-OWN")
        await _member(db, "HLD-MOD", role=MemberRole.MODERATOR)
        await _member(db, "HLD-B")
        await ModerationService().remove_realm_member(
            REALM, "HLD-B", "HLD-MOD", "rules", db=db)

    @pytest.mark.asyncio
    async def test_plain_member_may_not_remove(self, db):
        await _realm(db, owner="HLD-OWN")
        await _member(db, "HLD-PLAIN")
        await _member(db, "HLD-B")
        with pytest.raises(ModerationError, match="owner or a moderator"):
            await ModerationService().remove_realm_member(
                REALM, "HLD-B", "HLD-PLAIN", "rules", db=db)

    @pytest.mark.asyncio
    async def test_owner_cannot_be_removed(self, db):
        await _realm(db, owner="HLD-OWN")
        await _member(db, "HLD-OWN", role=MemberRole.OWNER)
        with pytest.raises(ModerationError, match="owner cannot be removed"):
            await ModerationService().remove_realm_member(
                REALM, "HLD-OWN", "HLD-OWN", "r", db=db)

    @pytest.mark.asyncio
    async def test_no_membership(self, db):
        await _realm(db, owner="HLD-OWN")
        with pytest.raises(ModerationError, match="no active membership"):
            await ModerationService().remove_realm_member(
                REALM, "HLD-B", "HLD-OWN", "r", db=db)

    @pytest.mark.asyncio
    async def test_missing_realm(self, db):
        with pytest.raises(ModerationError, match="realm not found"):
            await ModerationService().remove_realm_member(
                "rlm_none", "HLD-B", "HLD-OWN", "r", db=db)


# ══════════════════════════════════════════════════════════════════════════
# Roster and quota
# ══════════════════════════════════════════════════════════════════════════

class TestRoster:
    @pytest.mark.asyncio
    async def test_roster_embeds_herald(self, db):
        await _realm(db)
        await _herald(db, "HLD-B")
        await _member(db, "HLD-B")
        out = await RosterService().roster(REALM, db=db)
        assert out["total"] == 1
        assert out["items"][0]["herald"]["herald_id"] == "HLD-B"

    @pytest.mark.asyncio
    async def test_active_only_false_includes_removed(self, db):
        await _realm(db)
        await _herald(db, "HLD-B")
        await _member(db, "HLD-B", active=False)
        assert (await RosterService().roster(REALM, db=db))["total"] == 0
        assert (await RosterService().roster(
            REALM, active_only=False, db=db))["total"] == 1

    @pytest.mark.asyncio
    async def test_role_filter(self, db):
        await _realm(db)
        await _herald(db, "HLD-B")
        await _herald(db, "HLD-M")
        await _member(db, "HLD-B")
        await _member(db, "HLD-M", role=MemberRole.MODERATOR)
        out = await RosterService().roster(REALM, role=MemberRole.MODERATOR,
                                           db=db)
        assert [i["herald_id"] for i in out["items"]] == ["HLD-M"]

    @pytest.mark.asyncio
    async def test_pagination(self, db):
        await _realm(db)
        for i in range(3):
            await _herald(db, f"HLD-{i}")
            await _member(db, f"HLD-{i}")
        out = await RosterService().roster(REALM, page=1, per_page=2, db=db)
        assert out["has_more"] is True
        assert out["per_page"] == 2
        assert len(out["items"]) == 2

    @pytest.mark.asyncio
    async def test_per_page_clamped(self, db):
        await _realm(db)
        out = await RosterService().roster(REALM, per_page=999, db=db)
        assert out["per_page"] == 100

    @pytest.mark.asyncio
    async def test_seal_quota_fresh_month(self, db):
        await _realm(db)
        await _herald(db, "HLD-A")
        out = await RosterService().seal_quota("HLD-A", REALM, db=db)
        assert out["used"] == 0
        assert out["remaining"] == out["allowance"]

    @pytest.mark.asyncio
    async def test_seal_quota_stale_month_resets(self, db):
        await _realm(db)
        h = await _herald(db, "HLD-A")
        h.seals_used_this_month = 4
        h.seals_month_key = "1999-01"
        out = await RosterService().seal_quota("HLD-A", REALM, db=db)
        assert out["used"] == 0

    @pytest.mark.asyncio
    async def test_seal_quota_current_month(self, db):
        await _realm(db)
        h = await _herald(db, "HLD-A")
        h.seals_used_this_month = 4
        h.seals_month_key = time.strftime("%Y-%m", time.gmtime())
        out = await RosterService().seal_quota("HLD-A", REALM, db=db)
        assert out["used"] == 4
        assert out["remaining"] == out["allowance"] - 4

    @pytest.mark.asyncio
    async def test_seal_quota_missing_herald(self, db):
        with pytest.raises(HeraldNotFoundError):
            await RosterService().seal_quota("HLD-X", REALM, db=db)


class TestVerdictHistory:
    @pytest.mark.asyncio
    async def test_kinds_and_deltas(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        await _herald(db, "HLD-A")
        d1 = await _deal(db, "deal_1", deal_no=1)
        await _seal(db, d1, "completed")
        d2 = await _deal(db, "deal_2", deal_no=2)
        await _seal(db, d2, "ruled", {"tier": 1, "outcome": "buyer_favored"})
        d3 = await _deal(db, "deal_3", deal_no=3)
        await _seal(db, d3, "ruled", {"tier": 3, "outcome": "contested"})
        d4 = await _deal(db, "deal_4", deal_no=4)
        await _seal(db, d4, "ruled", {"tier": 1, "outcome": "cancel_deal"})
        history = await RosterService().verdict_history("HLD-A", db=db)
        kinds = {h["kind"]: h["delta"] for h in history}
        assert kinds["deal_completed"] == 1
        assert kinds["dispute_won"] == DISPUTE_WON_DELTA
        assert kinds["contested_mark"] == CONTESTED_MARK_DELTA
        assert "cancel" not in "".join(kinds)
        assert len(history) == 3

    @pytest.mark.asyncio
    async def test_limit_clamped(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        await _herald(db, "HLD-A")
        d = await _deal(db)
        await _seal(db, d, "completed")
        assert len(await RosterService().verdict_history("HLD-A", limit=0,
                                                         db=db)) == 1


# ══════════════════════════════════════════════════════════════════════════
# Square stats
# ══════════════════════════════════════════════════════════════════════════

class TestPublicSquare:
    @pytest.mark.asyncio
    async def test_empty_square_is_zero(self, db):
        out = await StatsService().public_square(db=db)
        assert out["ok"] is True
        assert out["scope"] == "all"
        assert out["listings_active"] == 0
        assert out["heralds_total"] == 0
        assert out["deals_sealed"] == 0
        assert out["disputes_open"] == 0
        assert out["flags_open"] == 0
        assert out["realms_total"] == 0
        assert out["newest_listing_at"] is None

    @pytest.mark.asyncio
    async def test_counters(self, db):
        await _realm(db)
        await _herald(db, "HLD-A")
        await _herald(db, "HLD-B", status=HeraldStatus.BURNED)
        await _listing(db, "lst_1", published=123.0)
        await _listing(db, "lst_2", status=ListingStatus.SOLD)
        await _deal(db, "d1", deal_no=1, state=DealState.COMPLETED)
        await _deal(db, "d2", deal_no=2, state=DealState.DRAFT)
        db.add(BazarDisputeModel(dispute_id="dsp_1", deal_id="d1",
                                 realm_id=REALM,
                                 opened_by_herald_id="HLD-A",
                                 reason="other",
                                 state=DisputeState.RULES_REVIEW))
        db.add(BazarModerationFlagModel(herald_id="HLD-A", category="c",
                                        summary="s", dedupe_key="k1"))
        await db.flush()
        out = await StatsService().public_square(db=db)
        assert out["listings_active"] == 1
        assert out["newest_listing_at"] == 123.0
        assert out["heralds_total"] == 1
        assert out["deals_sealed"] == 1
        assert out["disputes_open"] == 1
        assert out["flags_open"] == 1
        assert out["realms_total"] == 1

    @pytest.mark.asyncio
    async def test_realm_scope(self, db):
        await _realm(db, "rlm_x")
        await _listing(db, "lst_1", realm="rlm_x")
        await _listing(db, "lst_2", realm=REALM)
        out = await StatsService().public_square("rlm_x", db=db)
        assert out["scope"] == "rlm_x"
        assert out["listings_active"] == 1


# ══════════════════════════════════════════════════════════════════════════
# Observer wiring
# ══════════════════════════════════════════════════════════════════════════

class TestObserver:
    @pytest.mark.asyncio
    async def test_completed_event_advances(self, db):
        await _herald(db, "HLD-A")
        v = await _vouch(db, "vch_a", voucher="HLD-C", vouchee="HLD-A")
        deal = await _deal(db)
        await _on_deal_event("completed", deal, {}, db=db)
        assert v.deals_observed == 1

    @pytest.mark.asyncio
    async def test_dispute_lost_event_breaks(self, db):
        await _herald(db, "HLD-A")
        v = await _vouch(db, "vch_a", voucher="HLD-C", vouchee="HLD-A")
        deal = await _deal(db)
        await _on_deal_event("dispute_lost", deal,
                             {"loser_herald_id": "HLD-A"}, db=db)
        assert v.status == VouchStatus.BROKEN

    @pytest.mark.asyncio
    async def test_dispute_lost_without_loser_is_noop(self, db):
        await _herald(db, "HLD-A")
        v = await _vouch(db, "vch_a", voucher="HLD-C", vouchee="HLD-A")
        await _on_deal_event("dispute_lost", await _deal(db), {}, db=db)
        assert v.status == VouchStatus.STAKED

    @pytest.mark.asyncio
    async def test_unknown_event_is_noop(self, db):
        await _on_deal_event("opened", await _deal(db), {}, db=db)

    @pytest.mark.asyncio
    async def test_failure_is_swallowed(self, db, monkeypatch):
        class Boom:
            async def observe_deal_completed(self, s, deal):
                raise RuntimeError("boom")

        monkeypatch.setattr(bazar_reputation, "vouch_service", Boom())
        await _on_deal_event("completed", await _deal(db), {}, db=db)


# ══════════════════════════════════════════════════════════════════════════
# Vocabulary
# ══════════════════════════════════════════════════════════════════════════

class TestVocabulary:
    @pytest.mark.parametrize("exc,code,status", [
        (VouchNotAllowedError, "vouch_not_allowed", 409),
        (VouchNotFoundError, "vouch_not_found", 404),
        (WidgetNotFoundError, "widget_not_found", 404),
        (HeraldNotFoundError, "herald_not_found", 404),
        (ModerationError, "moderation_error", 409)])
    def test_codes(self, exc, code, status):
        assert exc.code == code
        assert exc.http_status == status

    def test_base_error(self):
        assert BazarReputationError.code == "reputation_error"
        assert BazarReputationError.http_status == 400
        assert BazarReputationError("m", k=1).to_dict() == {
            "ok": False, "error": "reputation_error", "message": "m",
            "context": {"k": 1}}

    def test_all_exports_resolve(self):
        for name in bazar_reputation.__all__:
            assert hasattr(bazar_reputation, name), name

    def test_vouch_constants(self):
        assert VOUCH_WINDOW_DEALS == 3
        assert VOUCH_HONORED_DELTA == 1
        assert VOUCH_BROKEN_DELTA == -3
        assert VOUCH_MIN_VERDICT == 55
        assert VOUCH_MAX_ACTIVE_PER_VOUCHER == 3
        assert DISPUTE_WON_DELTA == 2 and DISPUTE_LOST_DELTA == -8
        assert STARTING_VERDICT == 50
