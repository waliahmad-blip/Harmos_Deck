# -*- coding: utf-8 -*-
"""Bazar court proof suite — Tier-1 rules, the synod seam, sealed rulings.

Two layers, deliberately separated:

* The rule layer is pure. ``TierOneRules`` takes a dispute and a case dict,
  so every boundary here is exact to the second and cannot pass for the
  wrong reason. Each rule gets a positive, and each gets a neighbouring
  negative that must NOT fire — a rule that fires on everything is no rule.
* The service layer is seal-backed. Real ML-DSA-87 delegated signer, real
  seals, real chain verification. The negative controls are a tampered leaf
  and a deleted leaf, both of which must read unverified.

Doctrine under test: the court reads only sealed leaves, a refusal is
honest, and the fog path (Tier-3) is the one that must never fail.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import sys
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
    BazarDealEventModel, BazarDealMessageModel, BazarDealModel,
    BazarDigitalDeliveryModel, BazarDisputeModel, BazarDisputeRulingModel,
    BazarHeraldModel, BazarListingModel, BazarPaymentProofModel,
    BazarRealmModel, BazarShipmentModel, BazarSignerModel,
    DealState, DisputeState, DisputeTier, ListingStatus, utc_now)
from harmos.services import bazar_court
from harmos.services.bazar_court import (
    APPEAL_WINDOW_HOURS, CONTESTED_MARK_DELTA, CourtService,
    DISPUTE_LOST_DELTA, DISPUTE_REASONS, DISPUTE_WON_DELTA,
    AppealWindowClosedError, DisputeAlreadyOpenError, DisputeNotFoundError,
    DisputeNotAllowedError, EvidenceCollector, InvalidDisputeReasonError,
    OUTCOME_BUYER, OUTCOME_CANCEL, OUTCOME_CONTESTED, OUTCOME_SELLER,
    PROOF_GRACE_HOURS, RuleHit, SHIP_GRACE_HOURS, SynodNotWiredError,
    TierOneRules, TierThreeFallback, UnwiredSynod, _default_synod)
from harmos.services.bazar_deals import (
    ChainWriter, NotPartyError, _deal_observers)


NOW = 2_000_000_000.0
H = 3600.0


# ══════════════════════════════════════════════════════════════════════════
# Fixtures
# ══════════════════════════════════════════════════════════════════════════

@pytest_asyncio.fixture()
async def db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/court.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession,
                               expire_on_commit=False)
    async with maker() as session:
        yield session
    await engine.dispose()


@pytest.fixture()
def signer_env(monkeypatch, g3_genesis, g3_bundle):
    """Real DEV delegated signer — same construction as the signed-event
    suite, so the court suite proves the same crypto path."""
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


async def _register_signer(db, signer, genesis, key_class, now,
                           realm_scope="*", status="ACTIVE"):
    body = {
        "envelope_version": BAZAR_EVENT_VERSION,
        "algorithm_id": BAZAR_EVENT_ALGORITHM,
        "digest_algorithm": BAZAR_EVENT_DIGEST,
        "key_class": key_class,
        "key_id": signer.fingerprint,
        "public_key_hex": signer.public_key_hex,
        "plane": "bazar",
        "realm_scope": realm_scope,
        "sequence": 1,
        "valid_from": str(now - 60),
        "valid_until": str(now + 3600),
    }
    signed = sign_delegation(genesis, body)
    db.add(BazarSignerModel(
        key_id=signer.fingerprint, public_key_hex=signer.public_key_hex,
        key_class=key_class, realm_scope=realm_scope, sequence=1,
        valid_from=str(now - 60), valid_until=str(now + 3600),
        delegation_body_json=json.dumps(signed.body, sort_keys=True),
        delegation_signature_hex=signed.signature_hex, status=status))
    await db.flush()


async def _seed(db, *, state=DealState.PROOF_SEALED, listing_type="physical",
                proof_sealed_at=None, ship_deadline_at=None, agreed_at=None,
                inspection_ends_at=None, delivered_at=None,
                listing_status=ListingStatus.RESERVED, fees_enabled=False,
                dispute_bond=5.0, deal_no=1):
    buyer = BazarHeraldModel(
        herald_id="HLD-BUY", phone_e164="+10000000001",
        phone_sha256="a" * 128, display_name="Buyer")
    seller = BazarHeraldModel(
        herald_id="HLD-SELL", phone_e164="+10000000002",
        phone_sha256="b" * 128, display_name="Seller")
    realm = BazarRealmModel(
        realm_id="realm_test", slug="test-realm", name="Test Realm",
        owner_herald_id="HLD-SELL", fees_enabled=fees_enabled,
        dispute_bond_usd=dispute_bond)
    listing = BazarListingModel(
        listing_id="lst_1", realm_id="realm_test",
        seller_herald_id="HLD-SELL", title="Thing", price=10.0,
        listing_type=listing_type, status=listing_status)
    deal = BazarDealModel(
        deal_id="deal_1", deal_no=deal_no, realm_id="realm_test",
        listing_id="lst_1", seller_herald_id="HLD-SELL",
        buyer_herald_id="HLD-BUY", price=10.0, currency="USD",
        listing_type=listing_type, state=state, price_usd_ref=10.0,
        proof_sealed_at=proof_sealed_at,
        ship_deadline_at=ship_deadline_at, agreed_at=agreed_at,
        inspection_ends_at=inspection_ends_at, delivered_at=delivered_at)
    db.add_all([buyer, seller, realm, listing, deal])
    await db.flush()
    return SimpleNamespace(buyer=buyer, seller=seller, realm=realm,
                           listing=listing, deal=deal)


async def _dispute_row(db, deal, *, reason="other", dispute_id="dsp_1"):
    d = BazarDisputeModel(
        dispute_id=dispute_id, deal_id=deal.deal_id, realm_id=deal.realm_id,
        opened_by_herald_id=deal.buyer_herald_id, reason=reason,
        tier=DisputeTier.RULES, state=DisputeState.RULES_REVIEW)
    db.add(d)
    await db.flush()
    return d


async def _ruling_row(db, dispute, deal, *, tier=DisputeTier.RULES,
                      outcome=OUTCOME_BUYER):
    r = BazarDisputeRulingModel(
        dispute_id=dispute.dispute_id, deal_id=deal.deal_id,
        realm_id=deal.realm_id, tier=tier, outcome=outcome,
        verdict_deltas=CourtService._compute_deltas(tier, outcome),
        bond_disposition=CourtService._bond_disposition(outcome))
    db.add(r)
    await db.flush()
    return r


def _fake_deal(**kw):
    base = dict(listing_type="physical", proof_sealed_at=None,
                ship_deadline_at=None, agreed_at=None,
                inspection_ends_at=None, delivered_at=None)
    base.update(kw)
    return SimpleNamespace(**base)


def _fake_dispute(reason, opened_at=None, dispute_id="dsp_fake"):
    return SimpleNamespace(reason=reason, opened_at=opened_at,
                           dispute_id=dispute_id)


def _case(deal, *, now=NOW, proof=None, shipment=None, delivery=None):
    return {"deal": deal, "proof": proof, "shipment": shipment,
            "delivery": delivery, "message_count": 0, "now": now}


def _shipment(status="label_created", delivered_source=None):
    return SimpleNamespace(status=status, delivered_source=delivered_source)


def _delivery(delivered_at=None, first_accessed_at=None):
    return SimpleNamespace(delivered_at=delivered_at,
                           first_accessed_at=first_accessed_at)


def _parity_id(evidence, want_even, base="dsp_par"):
    joined = "|".join(sorted(str(e.get("leaf_hash", "")) for e in evidence))
    for i in range(20000):
        cand = f"{base}{i}"
        digest = hashlib.sha512(
            (cand + "|" + joined).encode()).hexdigest()
        if (int(digest, 16) % 2 == 0) is want_even:
            return cand
    raise AssertionError("no parity id found")


def _herald(herald_id, sealed=0, lost=0, verdict=50):
    return BazarHeraldModel(herald_id=herald_id, sealed_deals=sealed,
                            disputes_lost=lost, verdict=verdict,
                            phone_e164=f"+{herald_id}",
                            phone_sha256=herald_id * 3,
                            display_name=herald_id)


# ══════════════════════════════════════════════════════════════════════════
# Tier-1 — R-SHIP-01
# ══════════════════════════════════════════════════════════════════════════

class TestRShip01:
    def _case_for(self, now=NOW, **kw):
        deal = _fake_deal(proof_sealed_at=NOW - 100 * H,
                          ship_deadline_at=NOW - 50 * H, **kw)
        return _fake_dispute("not_received"), _case(deal, now=now)

    def test_fires_for_buyer_past_grace(self):
        d, c = self._case_for()
        hit = TierOneRules._r_ship_01(d, c)
        assert hit is not None
        assert hit.outcome == OUTCOME_BUYER
        assert hit.rule == "R-SHIP-01"
        assert hit.confidence == 1.0

    def test_boundary_exactly_at_grace_abstains(self):
        deal = _fake_deal(proof_sealed_at=NOW - 100 * H,
                          ship_deadline_at=NOW - 50 * H)
        d = _fake_dispute("not_received")
        at = deal.ship_deadline_at + SHIP_GRACE_HOURS * H
        assert TierOneRules._r_ship_01(d, _case(deal, now=at)) is None
        assert TierOneRules._r_ship_01(
            d, _case(deal, now=at + 1)) is not None

    def test_seller_silent_also_fires(self):
        d, c = self._case_for()
        d.reason = "seller_silent"
        assert TierOneRules._r_ship_01(d, c) is not None

    @pytest.mark.parametrize("reason", ["not_as_described", "payment_missing",
                                        "dead_payload", "buyer_silent",
                                        "other"])
    def test_other_reasons_abstain(self, reason):
        d, c = self._case_for()
        d.reason = reason
        assert TierOneRules._r_ship_01(d, c) is None

    def test_non_physical_abstains(self):
        d, c = self._case_for(listing_type="digital")
        assert TierOneRules._r_ship_01(d, c) is None

    def test_any_shipment_abstains(self):
        d, c = self._case_for()
        c["shipment"] = _shipment("in_transit")
        assert TierOneRules._r_ship_01(d, c) is None

    def test_missing_proof_abstains(self):
        deal = _fake_deal(ship_deadline_at=NOW - 50 * H)
        d = _fake_dispute("not_received")
        assert TierOneRules._r_ship_01(d, _case(deal)) is None

    def test_missing_deadline_abstains(self):
        deal = _fake_deal(proof_sealed_at=NOW - 100 * H)
        d = _fake_dispute("not_received")
        assert TierOneRules._r_ship_01(d, _case(deal)) is None


# ══════════════════════════════════════════════════════════════════════════
# Tier-1 — R-PAY-01
# ══════════════════════════════════════════════════════════════════════════

class TestRPay01:
    def test_fires_cancel_past_proof_grace(self):
        deal = _fake_deal(agreed_at=NOW - 100 * H)
        d = _fake_dispute("payment_missing")
        hit = TierOneRules._r_pay_01(d, _case(deal))
        assert hit is not None
        assert hit.outcome == OUTCOME_CANCEL
        assert hit.rule == "R-PAY-01"

    def test_boundary_exactly_at_grace_abstains(self):
        deal = _fake_deal(agreed_at=NOW - 100 * H)
        d = _fake_dispute("payment_missing")
        at = deal.agreed_at + PROOF_GRACE_HOURS * H
        assert TierOneRules._r_pay_01(d, _case(deal, now=at)) is None
        assert TierOneRules._r_pay_01(
            d, _case(deal, now=at + 1)) is not None

    def test_proof_present_abstains(self):
        deal = _fake_deal(agreed_at=NOW - 100 * H)
        d = _fake_dispute("payment_missing")
        c = _case(deal)
        c["proof"] = object()
        assert TierOneRules._r_pay_01(d, c) is None

    def test_no_agreement_abstains(self):
        d = _fake_dispute("payment_missing")
        assert TierOneRules._r_pay_01(d, _case(_fake_deal())) is None

    def test_wrong_reason_abstains(self):
        deal = _fake_deal(agreed_at=NOW - 100 * H)
        d = _fake_dispute("not_received")
        assert TierOneRules._r_pay_01(d, _case(deal)) is None


# ══════════════════════════════════════════════════════════════════════════
# Tier-1 — R-DLV-01 and the label predicate
# ══════════════════════════════════════════════════════════════════════════

class TestRDeliver01:
    def _case_for(self, status="label_created", now=NOW, **kw):
        deal = _fake_deal(ship_deadline_at=NOW - 50 * H, **kw)
        return _fake_dispute("not_received"), _case(
            deal, now=now, shipment=_shipment(status))

    def test_label_predicate(self):
        assert TierOneRules._r_ship_label_only(_shipment("label_created"))
        assert not TierOneRules._r_ship_label_only(_shipment("picked_up"))
        assert not TierOneRules._r_ship_label_only(None)

    def test_fires_for_buyer(self):
        d, c = self._case_for()
        hit = TierOneRules._r_dlv_01(d, c)
        assert hit is not None
        assert hit.outcome == OUTCOME_BUYER
        assert hit.rule == "R-DLV-01"
        assert hit.confidence == 0.95

    def test_picked_up_abstains(self):
        d, c = self._case_for(status="picked_up")
        assert TierOneRules._r_dlv_01(d, c) is None

    def test_inside_grace_abstains(self):
        deal = _fake_deal(ship_deadline_at=NOW - 1 * H)
        d = _fake_dispute("not_received")
        c = _case(deal, shipment=_shipment())
        assert TierOneRules._r_dlv_01(d, c) is None

    def test_non_physical_abstains(self):
        d, c = self._case_for(listing_type="digital")
        assert TierOneRules._r_dlv_01(d, c) is None

    def test_label_shipment_beats_ship_rule(self):
        """R-SHIP-01 abstains on any shipment; the label case lands here."""
        d, c = self._case_for()
        c["deal"].proof_sealed_at = NOW - 100 * H
        assert TierOneRules._r_ship_01(d, c) is None
        assert TierOneRules._r_dlv_01(d, c).rule == "R-DLV-01"


# ══════════════════════════════════════════════════════════════════════════
# Tier-1 — R-DLV-02
# ══════════════════════════════════════════════════════════════════════════

class TestRDeliver02:
    def _case_for(self, opened_at, source="carrier"):
        deal = _fake_deal(inspection_ends_at=NOW - 10 * H)
        return (_fake_dispute("not_received", opened_at=opened_at),
                _case(deal, shipment=_shipment("delivered", source)))

    def test_fires_for_seller_after_window(self):
        d, c = self._case_for(NOW - 10 * H + 1)
        hit = TierOneRules._r_dlv_02(d, c)
        assert hit is not None
        assert hit.outcome == OUTCOME_SELLER
        assert hit.rule == "R-DLV-02"

    def test_opened_exactly_at_window_end_abstains(self):
        d, c = self._case_for(NOW - 10 * H)
        assert TierOneRules._r_dlv_02(d, c) is None

    def test_seller_claim_source_abstains(self):
        d, c = self._case_for(NOW - 5 * H, source="seller_claim")
        assert TierOneRules._r_dlv_02(d, c) is None

    def test_no_shipment_abstains(self):
        deal = _fake_deal(inspection_ends_at=NOW - 10 * H)
        d = _fake_dispute("not_received", opened_at=NOW)
        assert TierOneRules._r_dlv_02(d, _case(deal)) is None

    def test_buyer_silent_abstains(self):
        d, c = self._case_for(NOW)
        d.reason = "buyer_silent"
        assert TierOneRules._r_dlv_02(d, c) is None


# ══════════════════════════════════════════════════════════════════════════
# Tier-1 — R-DIG-01
# ══════════════════════════════════════════════════════════════════════════

class TestRDigital01:
    def _deal(self):
        return _fake_deal(listing_type="digital")

    def test_no_delivery_row_is_decisive(self):
        d = _fake_dispute("dead_payload")
        hit = TierOneRules._r_dig_01(d, _case(self._deal()))
        assert hit is not None
        assert hit.outcome == OUTCOME_BUYER
        assert hit.confidence == 1.0

    def test_never_accessed_past_delivery_fires(self):
        d = _fake_dispute("dead_payload")
        c = _case(self._deal(), delivery=_delivery(delivered_at=NOW - 5 * H))
        hit = TierOneRules._r_dig_01(d, c)
        assert hit is not None
        assert hit.outcome == OUTCOME_BUYER
        assert hit.confidence == 0.9

    def test_accessed_abstains_to_tier_two(self):
        d = _fake_dispute("dead_payload")
        c = _case(self._deal(),
                  delivery=_delivery(NOW - 5 * H, first_accessed_at=NOW - 4 * H))
        assert TierOneRules._r_dig_01(d, c) is None

    def test_delivery_without_timestamp_abstains(self):
        d = _fake_dispute("dead_payload")
        c = _case(self._deal(), delivery=_delivery(delivered_at=None))
        assert TierOneRules._r_dig_01(d, c) is None

    def test_non_digital_abstains(self):
        d = _fake_dispute("dead_payload")
        assert TierOneRules._r_dig_01(d, _case(_fake_deal())) is None

    def test_wrong_reason_abstains(self):
        d = _fake_dispute("not_received")
        assert TierOneRules._r_dig_01(d, _case(self._deal())) is None


# ══════════════════════════════════════════════════════════════════════════
# Tier-1 — R-SIL-01 and precedence
# ══════════════════════════════════════════════════════════════════════════

class TestRSilence01:
    def test_fires_for_seller_past_window(self):
        deal = _fake_deal(delivered_at=NOW - 100 * H,
                          inspection_ends_at=NOW - 10 * H)
        d = _fake_dispute("buyer_silent")
        hit = TierOneRules._r_sil_01(d, _case(deal))
        assert hit is not None
        assert hit.outcome == OUTCOME_SELLER
        assert hit.rule == "R-SIL-01"

    def test_inside_window_abstains(self):
        deal = _fake_deal(delivered_at=NOW - 1 * H,
                          inspection_ends_at=NOW + 10 * H)
        d = _fake_dispute("buyer_silent")
        assert TierOneRules._r_sil_01(d, _case(deal)) is None

    def test_no_delivery_abstains(self):
        deal = _fake_deal(inspection_ends_at=NOW - 10 * H)
        d = _fake_dispute("buyer_silent")
        assert TierOneRules._r_sil_01(d, _case(deal)) is None


class TestEvaluatePrecedence:
    def test_first_decisive_rule_wins(self):
        deal = _fake_deal(proof_sealed_at=NOW - 100 * H,
                          ship_deadline_at=NOW - 50 * H)
        d = _fake_dispute("not_received")
        hit = TierOneRules.evaluate(d, _case(deal))
        assert hit is not None
        assert hit.rule == "R-SHIP-01"

    def test_all_abstain_returns_none(self):
        d = _fake_dispute("other")
        assert TierOneRules.evaluate(d, _case(_fake_deal())) is None

    def test_rule_hit_dict_shape(self):
        hit = RuleHit(OUTCOME_SELLER, "R-X", "why", cites=["aa"], confidence=0.4)
        assert hit.to_dict() == {
            "outcome": OUTCOME_SELLER, "rule": "R-X", "rationale": "why",
            "cites": ["aa"], "confidence": 0.4}


# ══════════════════════════════════════════════════════════════════════════
# Tier-3 fallback
# ══════════════════════════════════════════════════════════════════════════

class TestTierThreeFallback:
    EVIDENCE = [{"leaf_hash": "aa"}, {"leaf_hash": "bb"}]

    def test_is_deterministic(self):
        d = _fake_dispute("other", dispute_id="dsp_det")
        b, s = _herald("HLD-A"), _herald("HLD-B")
        first = TierThreeFallback.rule(d, b, s, self.EVIDENCE)
        second = TierThreeFallback.rule(d, b, s, self.EVIDENCE)
        assert first.outcome == second.outcome

    def test_outcome_is_never_contested(self):
        d = _fake_dispute("other", dispute_id="dsp_nc")
        hit = TierThreeFallback.rule(d, _herald("HLD-A"), _herald("HLD-B"),
                                     self.EVIDENCE)
        assert hit.outcome in (OUTCOME_BUYER, OUTCOME_SELLER)

    def test_rule_identity(self):
        d = _fake_dispute("other", dispute_id="dsp_id")
        hit = TierThreeFallback.rule(d, _herald("HLD-A"), _herald("HLD-B"),
                                     self.EVIDENCE)
        assert hit.rule == "T3-FALLBACK"
        assert hit.confidence == 0.5

    def test_even_weight_picks_more_reliable_side(self):
        evidence = [{"leaf_hash": "aa"}]
        d = _fake_dispute("other",
                          dispute_id=_parity_id(evidence, True))
        buyer, seller = _herald("HLD-A", sealed=5), _herald("HLD-B", sealed=1,
                                                            lost=1)
        assert TierThreeFallback.rule(d, buyer, seller,
                                      evidence).outcome == OUTCOME_BUYER

    def test_odd_weight_flips_the_reliable_side(self):
        evidence = [{"leaf_hash": "aa"}]
        d = _fake_dispute("other",
                          dispute_id=_parity_id(evidence, False))
        buyer, seller = _herald("HLD-A", sealed=5), _herald("HLD-B", sealed=1,
                                                            lost=1)
        assert TierThreeFallback.rule(d, buyer, seller,
                                      evidence).outcome == OUTCOME_SELLER

    def test_tie_on_pct_breaks_by_sealed_deals(self):
        evidence = [{"leaf_hash": "aa"}]
        d = _fake_dispute("other", dispute_id=_parity_id(evidence, True))
        buyer, seller = _herald("HLD-A", sealed=0), _herald("HLD-B", sealed=9)
        # both pct 100.0; seller has more sealed deals
        assert TierThreeFallback.rule(d, buyer, seller,
                                      evidence).outcome == OUTCOME_SELLER

    def test_tie_on_both_breaks_by_herald_id(self):
        evidence = [{"leaf_hash": "aa"}]
        d = _fake_dispute("other", dispute_id=_parity_id(evidence, True))
        buyer, seller = _herald("HLD-A"), _herald("HLD-Z")
        assert TierThreeFallback.rule(d, buyer, seller,
                                      evidence).outcome == OUTCOME_SELLER

    def test_cites_sorted_and_capped_at_eight(self):
        evidence = [{"leaf_hash": f"h{i:02d}"} for i in range(12)]
        d = _fake_dispute("other", dispute_id="dsp_cites")
        hit = TierThreeFallback.rule(d, _herald("HLD-A"), _herald("HLD-B"),
                                     evidence)
        assert hit.cites == sorted(hit.cites)
        assert len(hit.cites) == 8

    def test_missing_herald_should_not_crash(self):
        """The fog path must rule even when a herald row is gone."""
        d = _fake_dispute("other", dispute_id="dsp_miss")
        hit = TierThreeFallback.rule(d, None, _herald("HLD-B"), [])
        assert hit.outcome in (OUTCOME_BUYER, OUTCOME_SELLER)


# ══════════════════════════════════════════════════════════════════════════
# Deltas and bonds — totality
# ══════════════════════════════════════════════════════════════════════════

class TestDeltasAndBonds:
    @pytest.mark.parametrize("outcome", [OUTCOME_BUYER, OUTCOME_SELLER,
                                         OUTCOME_CANCEL, OUTCOME_CONTESTED,
                                         "", "garbage"])
    def test_fallback_always_marks_both(self, outcome):
        assert CourtService._compute_deltas(DisputeTier.FALLBACK, outcome) == {
            "buyer": CONTESTED_MARK_DELTA, "seller": CONTESTED_MARK_DELTA}

    def test_buyer_deltas(self):
        assert CourtService._compute_deltas(DisputeTier.RULES,
                                            OUTCOME_BUYER) == {
            "buyer": DISPUTE_WON_DELTA, "seller": DISPUTE_LOST_DELTA}

    def test_seller_deltas(self):
        assert CourtService._compute_deltas(DisputeTier.RULES,
                                            OUTCOME_SELLER) == {
            "buyer": DISPUTE_LOST_DELTA, "seller": DISPUTE_WON_DELTA}

    @pytest.mark.parametrize("outcome", [OUTCOME_CANCEL, "garbage", ""])
    def test_cancel_and_unknown_move_nothing(self, outcome):
        assert CourtService._compute_deltas(DisputeTier.RULES, outcome) == {
            "buyer": 0, "seller": 0}

    @pytest.mark.parametrize("outcome,expected", [
        (OUTCOME_BUYER, "buyer_keeps"), (OUTCOME_SELLER, "seller_keeps"),
        (OUTCOME_CANCEL, "split"), ("garbage", "split")])
    def test_bond_disposition_totality(self, outcome, expected):
        assert CourtService._bond_disposition(outcome) == expected


# ══════════════════════════════════════════════════════════════════════════
# Synod seam
# ══════════════════════════════════════════════════════════════════════════

class TestSynodSeam:
    @pytest.mark.asyncio
    async def test_unwired_refuses(self):
        with pytest.raises(SynodNotWiredError) as exc:
            await UnwiredSynod().deliberate(
                _fake_dispute("other", dispute_id="dsp_u"), [], "seed")
        assert exc.value.code == "synod_not_wired"
        assert exc.value.http_status == 503
        assert exc.value.context["dispute_id"] == "dsp_u"

    def test_unwired_satisfies_protocol(self):
        from harmos.services.bazar_court import SynodDeliberator
        assert isinstance(UnwiredSynod(), SynodDeliberator)

    def test_default_synod_is_callable(self):
        from harmos.services.bazar_court import SynodDeliberator
        assert isinstance(_default_synod(), SynodDeliberator)

    def test_default_synod_degrades_when_import_fails(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "harmos.services.bazar_synod", None)
        assert isinstance(_default_synod(), UnwiredSynod)


# ══════════════════════════════════════════════════════════════════════════
# Opening disputes
# ══════════════════════════════════════════════════════════════════════════

class TestOpenDispute:
    @pytest.mark.asyncio
    async def test_unknown_reason(self, db, signer_env):
        seeded = await _seed(db)
        with pytest.raises(InvalidDisputeReasonError):
            await CourtService(synod=UnwiredSynod()).open_dispute(
                "deal_1", seeded.buyer, "nonsense", db=db)

    @pytest.mark.asyncio
    async def test_deal_not_found(self, db, signer_env):
        seeded = await _seed(db)
        with pytest.raises(DisputeNotFoundError):
            await CourtService(synod=UnwiredSynod()).open_dispute(
                "deal_missing", seeded.buyer, "other", db=db)

    @pytest.mark.asyncio
    async def test_non_party_refused(self, db, signer_env):
        seeded = await _seed(db)
        stranger = _herald("HLD-OTHER")
        with pytest.raises(NotPartyError):
            await CourtService(synod=UnwiredSynod()).open_dispute(
                "deal_1", stranger, "other", db=db)

    @pytest.mark.asyncio
    async def test_second_open_refused(self, db, signer_env):
        seeded = await _seed(db)
        seeded.deal.open_dispute_id = "dsp_existing"
        with pytest.raises(DisputeAlreadyOpenError):
            await CourtService(synod=UnwiredSynod()).open_dispute(
                "deal_1", seeded.buyer, "other", db=db)

    @pytest.mark.asyncio
    async def test_draft_deal_refused(self, db, signer_env):
        seeded = await _seed(db, state=DealState.DRAFT)
        with pytest.raises(DisputeNotAllowedError):
            await CourtService(synod=UnwiredSynod()).open_dispute(
                "deal_1", seeded.buyer, "other", db=db)

    @pytest.mark.asyncio
    async def test_decisive_open_seals_and_resolves(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db, state=DealState.PROOF_SEALED,
                             proof_sealed_at=utc_now() - 100 * H,
                             ship_deadline_at=utc_now() - 50 * H)
        out = await CourtService(synod=UnwiredSynod()).open_dispute(
            "deal_1", seeded.buyer, "not_received", db=db)
        assert out["tier1"]["decisive"] is True
        assert out["tier1"]["hit"]["rule"] == "R-SHIP-01"
        assert seeded.deal.state == DealState.RESOLVED
        assert seeded.deal.open_dispute_id is None
        assert seeded.deal.resolved_at is not None
        assert out["dispute"]["state"] == DisputeState.FINAL

        await db.flush()
        db.expire_all()
        await db.refresh(seeded.deal)
        chain = await ChainWriter.verify_chain(db, seeded.deal.deal_id)
        assert chain["verified"] is True
        assert chain["signed_events"] >= 1
        assert chain["evidence_label"] == "MLDSA87"

        ruled = (await db.execute(
            select(BazarDealEventModel).where(
                BazarDealEventModel.deal_id == "deal_1",
                BazarDealEventModel.event_type == "ruled"))).scalars().all()
        assert len(ruled) == 1
        assert ruled[0].actor_kind == "engine"
        assert ruled[0].actor_herald_id is None

    @pytest.mark.asyncio
    async def test_pilot_bond_is_recorded_waived(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db, dispute_bond=7.5, fees_enabled=False)
        out = await CourtService(synod=UnwiredSynod()).open_dispute(
            "deal_1", seeded.buyer, "other", db=db)
        assert out["dispute"]["bond_amount"] == 7.5
        row = (await db.execute(select(BazarDisputeModel))).scalars().one()
        assert row.bond_buyer_staked is True
        assert row.bond_seller_staked is True

    @pytest.mark.asyncio
    async def test_statement_trimmed_and_empty_is_none(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db)
        court = CourtService(synod=UnwiredSynod())
        await court.open_dispute("deal_1", seeded.buyer, "other",
                                 statement="  ", db=db)
        row = (await db.execute(select(BazarDisputeModel))).scalars().one()
        assert row.statement is None

        seeded.deal.open_dispute_id = None
        seeded.deal.state = DealState.AGREED
        await court.open_dispute("deal_1", seeded.buyer, "other",
                                 statement="x" * 5000, db=db)
        rows = (await db.execute(select(BazarDisputeModel))).scalars().all()
        assert len(rows[1].statement) == 4000


# ══════════════════════════════════════════════════════════════════════════
# Applying a ruling
# ══════════════════════════════════════════════════════════════════════════

class TestApplyRuling:
    def _court(self):
        return CourtService(synod=UnwiredSynod())

    @pytest.mark.asyncio
    async def test_buyer_favored(self, db):
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        ruling = await _ruling_row(db, dispute, seeded.deal,
                                   outcome=OUTCOME_BUYER)
        before_b, before_s = seeded.buyer.verdict, seeded.seller.verdict
        await self._court()._apply_ruling(db, dispute, seeded.deal, ruling)
        assert seeded.deal.state == DealState.RESOLVED
        assert seeded.listing.status == ListingStatus.ACTIVE
        assert seeded.buyer.verdict == before_b + DISPUTE_WON_DELTA
        assert seeded.seller.verdict == before_s + DISPUTE_LOST_DELTA
        assert seeded.buyer.disputes_won == 1
        assert seeded.seller.disputes_lost == 1
        assert dispute.state == DisputeState.FINAL
        assert dispute.ruled_at is not None and dispute.final_at is not None

    @pytest.mark.asyncio
    async def test_seller_favored(self, db):
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        ruling = await _ruling_row(db, dispute, seeded.deal,
                                   outcome=OUTCOME_SELLER)
        await self._court()._apply_ruling(db, dispute, seeded.deal, ruling)
        assert seeded.deal.state == DealState.RESOLVED
        assert seeded.listing.status == ListingStatus.SOLD
        assert seeded.seller.disputes_won == 1
        assert seeded.buyer.disputes_lost == 1

    @pytest.mark.asyncio
    async def test_cancel_restocks_and_moves_no_verdict(self, db):
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        ruling = await _ruling_row(db, dispute, seeded.deal,
                                   outcome=OUTCOME_CANCEL)
        before = (seeded.buyer.verdict, seeded.seller.verdict)
        await self._court()._apply_ruling(db, dispute, seeded.deal, ruling)
        assert seeded.deal.state == DealState.CANCELLED
        assert seeded.deal.cancelled_at is not None
        assert seeded.listing.status == ListingStatus.ACTIVE
        assert (seeded.buyer.verdict, seeded.seller.verdict) == before
        assert seeded.buyer.disputes_won == 0
        assert seeded.seller.disputes_lost == 0

    @pytest.mark.asyncio
    async def test_fallback_marks_both_contested(self, db):
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        ruling = await _ruling_row(db, dispute, seeded.deal,
                                   tier=DisputeTier.FALLBACK,
                                   outcome=OUTCOME_BUYER)
        await self._court()._apply_ruling(db, dispute, seeded.deal, ruling)
        assert seeded.buyer.contested_marks == 1
        assert seeded.seller.contested_marks == 1
        assert seeded.buyer.disputes_won == 0
        assert seeded.seller.disputes_lost == 0

    @pytest.mark.asyncio
    async def test_verdict_clamps_at_zero(self, db):
        seeded = await _seed(db)
        seeded.buyer.verdict = 1
        seeded.seller.verdict = 3
        dispute = await _dispute_row(db, seeded.deal)
        ruling = await _ruling_row(db, dispute, seeded.deal,
                                   outcome=OUTCOME_BUYER)
        await self._court()._apply_ruling(db, dispute, seeded.deal, ruling)
        assert seeded.buyer.verdict == 3
        assert seeded.seller.verdict == 0

    @pytest.mark.asyncio
    async def test_listing_not_reserved_is_left_alone(self, db):
        seeded = await _seed(db, listing_status=ListingStatus.ACTIVE)
        dispute = await _dispute_row(db, seeded.deal)
        ruling = await _ruling_row(db, dispute, seeded.deal,
                                   outcome=OUTCOME_SELLER)
        await self._court()._apply_ruling(db, dispute, seeded.deal, ruling)
        assert seeded.listing.status == ListingStatus.ACTIVE

    @pytest.mark.asyncio
    async def test_observers_fire_loser_then_winner(self, db):
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        ruling = await _ruling_row(db, dispute, seeded.deal,
                                   outcome=OUTCOME_BUYER)
        seen = []

        async def rec(event, deal, ctx, _db):
            seen.append((event, ctx["loser_herald_id"],
                         ctx["winner_herald_id"]))

        _deal_observers.append(rec)
        try:
            await self._court()._apply_ruling(db, dispute, seeded.deal,
                                              ruling)
        finally:
            _deal_observers.remove(rec)
        assert ("dispute_lost", "HLD-SELL", "HLD-BUY") in seen
        assert ("dispute_won", "HLD-SELL", "HLD-BUY") in seen

    @pytest.mark.asyncio
    async def test_cancel_emits_nothing(self, db):
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        ruling = await _ruling_row(db, dispute, seeded.deal,
                                   outcome=OUTCOME_CANCEL)
        seen = []

        async def rec(event, deal, ctx, _db):
            seen.append(event)

        _deal_observers.append(rec)
        try:
            await self._court()._apply_ruling(db, dispute, seeded.deal,
                                              ruling)
        finally:
            _deal_observers.remove(rec)
        assert seen == []

    def test_loser_winner_mapping(self):
        deal = SimpleNamespace(buyer_herald_id="B", seller_herald_id="S")
        assert CourtService._loser_winner(deal, OUTCOME_BUYER) == ("S", "B")
        assert CourtService._loser_winner(deal, OUTCOME_SELLER) == ("B", "S")
        assert CourtService._loser_winner(deal, OUTCOME_CANCEL) == (None, None)


# ══════════════════════════════════════════════════════════════════════════
# Ruling seal — real seals and two tamper controls
# ══════════════════════════════════════════════════════════════════════════

class TestRulingSeal:
    @pytest.mark.asyncio
    async def test_seal_writes_hash_and_leaf(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        ruling = await CourtService(synod=UnwiredSynod())._seal_ruling(
            db, dispute, seeded.deal, tier=DisputeTier.RULES,
            outcome=OUTCOME_BUYER, confidence=1.0, rationale="R-X: why",
            cites=["aa", "bb"])
        assert ruling.ruling_hash is not None
        assert len(ruling.ruling_hash) == 128
        assert ruling.is_final is True
        await db.flush()
        db.expire_all()
        await db.refresh(seeded.deal)
        chain = await ChainWriter.verify_chain(db, seeded.deal.deal_id)
        assert chain["verified"] is True
        assert chain["signed_events"] == 1

    @pytest.mark.asyncio
    async def test_tampered_leaf_reads_unverified(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        await CourtService(synod=UnwiredSynod())._seal_ruling(
            db, dispute, seeded.deal, tier=DisputeTier.RULES,
            outcome=OUTCOME_BUYER, confidence=1.0, rationale="why")
        await db.flush()
        event = (await db.execute(
            select(BazarDealEventModel))).scalars().one()
        event.leaf_hash = "00" * 64
        await db.flush()
        db.expire_all()
        await db.refresh(seeded.deal)
        chain = await ChainWriter.verify_chain(db, seeded.deal.deal_id)
        assert chain["verified"] is False

    @pytest.mark.asyncio
    async def test_deleted_leaf_reads_unverified(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        court = CourtService(synod=UnwiredSynod())
        await court._seal_ruling(db, dispute, seeded.deal,
                                 tier=DisputeTier.RULES,
                                 outcome=OUTCOME_BUYER, confidence=1.0,
                                 rationale="one")
        await court._seal_ruling(db, dispute, seeded.deal,
                                 tier=DisputeTier.RULES,
                                 outcome=OUTCOME_SELLER, confidence=1.0,
                                 rationale="two")
        await db.flush()
        last = (await db.execute(
            select(BazarDealEventModel)
            .order_by(BazarDealEventModel.seq.desc()))).scalars().first()
        await db.delete(last)
        await db.flush()
        db.expire_all()
        await db.refresh(seeded.deal)
        chain = await ChainWriter.verify_chain(db, seeded.deal.deal_id)
        assert chain["verified"] is False

    @pytest.mark.asyncio
    async def test_synod_tier_seals_as_synod_actor(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        await CourtService(synod=UnwiredSynod())._seal_ruling(
            db, dispute, seeded.deal, tier=DisputeTier.SYNOD,
            outcome=OUTCOME_SELLER, confidence=0.7, rationale="jury",
            ward_votes=[{"ward": "W1", "vote": OUTCOME_SELLER, "cites": []}],
            quorum_size=1)
        event = (await db.execute(
            select(BazarDealEventModel))).scalars().one()
        assert event.actor_kind == "synod"


# ══════════════════════════════════════════════════════════════════════════
# Escalation paths through the service
# ══════════════════════════════════════════════════════════════════════════

class _StubSynod:
    def __init__(self, verdict):
        self.verdict = verdict

    async def deliberate(self, dispute, evidence, seed):
        return self.verdict


class TestEscalation:
    @pytest.mark.asyncio
    async def test_abstain_falls_to_tier3_contested(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db, state=DealState.AGREED)
        out = await CourtService(synod=UnwiredSynod()).open_dispute(
            "deal_1", seeded.buyer, "other", db=db)
        assert out["tier1"]["tier"] == DisputeTier.FALLBACK
        assert "degrading to Tier-3" in out["tier1"]["fallback_reason"]
        assert seeded.buyer.contested_marks == 1
        assert seeded.seller.contested_marks == 1

    @pytest.mark.asyncio
    async def test_wired_synod_verdict_is_honoured(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db, state=DealState.AGREED)
        court = CourtService(synod=_StubSynod({
            "outcome": OUTCOME_SELLER, "confidence": 0.8,
            "ward_votes": [{"ward": f"W{i}", "vote": OUTCOME_SELLER,
                            "cites": []} for i in range(5)],
            "transcript_hash": "cc" * 64}))
        out = await court.open_dispute("deal_1", seeded.buyer, "other",
                                       db=db)
        assert out["tier1"]["tier"] == DisputeTier.SYNOD
        assert seeded.seller.disputes_won == 1
        assert seeded.buyer.contested_marks == 0

    @pytest.mark.asyncio
    async def test_synod_without_outcome_falls_to_tier3(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db, state=DealState.AGREED)
        court = CourtService(synod=_StubSynod({"confidence": 0.9}))
        out = await court.open_dispute("deal_1", seeded.buyer, "other",
                                       db=db)
        assert out["tier1"]["tier"] == DisputeTier.FALLBACK
        assert "no outcome" in out["tier1"]["fallback_reason"]

    @pytest.mark.asyncio
    async def test_flags_failure_does_not_sink_ruling(self, db, signer_env,
                                                      monkeypatch):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db, state=DealState.AGREED)

        class Boom:
            async def observe_ruling(self, *a, **k):
                raise RuntimeError("flags down")

        monkeypatch.setattr(bazar_court, "flag_service", Boom(),
                            raising=False)
        import harmos.services.bazar_flags as flags_mod
        monkeypatch.setattr(flags_mod, "flag_service", Boom())
        out = await CourtService(synod=UnwiredSynod()).open_dispute(
            "deal_1", seeded.buyer, "other", db=db)
        assert out["tier1"]["decisive"] is True
        assert seeded.deal.state in (DealState.RESOLVED,
                                     DealState.CANCELLED)


# ══════════════════════════════════════════════════════════════════════════
# Appeals
# ══════════════════════════════════════════════════════════════════════════

class TestAppeal:
    async def _ruled(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        ruling = await _ruling_row(db, dispute, seeded.deal)
        ruling.created_at = utc_now()
        await db.flush()
        return seeded, dispute, ruling

    @pytest.mark.asyncio
    async def test_appeal_chains_and_refreezes(self, db, signer_env):
        seeded, dispute, prior = await self._ruled(db, signer_env)
        out = await CourtService(synod=UnwiredSynod()).appeal(
            dispute.dispute_id, seeded.buyer, db=db)
        assert out["appeal_of"] == prior.ruling_id
        assert out["ruling"]["appeal_of"] == prior.ruling_id
        assert prior.is_final is False
        assert seeded.deal.state == DealState.RESOLVED
        assert dispute.state == DisputeState.FINAL

    @pytest.mark.asyncio
    async def test_window_closed_refused(self, db, signer_env):
        seeded, dispute, prior = await self._ruled(db, signer_env)
        prior.created_at = utc_now() - APPEAL_WINDOW_HOURS * H - 5
        await db.flush()
        with pytest.raises(AppealWindowClosedError):
            await CourtService(synod=UnwiredSynod()).appeal(
                dispute.dispute_id, seeded.buyer, db=db)

    @pytest.mark.asyncio
    async def test_window_open_just_inside(self, db, signer_env):
        seeded, dispute, prior = await self._ruled(db, signer_env)
        prior.created_at = utc_now() - APPEAL_WINDOW_HOURS * H + 5
        await db.flush()
        out = await CourtService(synod=UnwiredSynod()).appeal(
            dispute.dispute_id, seeded.buyer, db=db)
        assert out["ok"] is True

    @pytest.mark.asyncio
    async def test_second_appeal_refused(self, db, signer_env):
        seeded, dispute, prior = await self._ruled(db, signer_env)
        court = CourtService(synod=UnwiredSynod())
        await court.appeal(dispute.dispute_id, seeded.buyer, db=db)
        with pytest.raises(DisputeNotAllowedError,
                           match="already used its one appeal"):
            await court.appeal(dispute.dispute_id, seeded.buyer, db=db)

    @pytest.mark.asyncio
    async def test_nothing_to_appeal(self, db, signer_env):
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        with pytest.raises(DisputeNotAllowedError,
                           match="nothing to appeal"):
            await CourtService(synod=UnwiredSynod()).appeal(
                dispute.dispute_id, seeded.buyer, db=db)

    @pytest.mark.asyncio
    async def test_non_party_cannot_appeal(self, db, signer_env):
        seeded, dispute, prior = await self._ruled(db, signer_env)
        with pytest.raises(NotPartyError):
            await CourtService(synod=UnwiredSynod()).appeal(
                dispute.dispute_id, _herald("HLD-OTHER"), db=db)

    @pytest.mark.asyncio
    async def test_missing_dispute(self, db, signer_env):
        seeded = await _seed(db)
        with pytest.raises(DisputeNotFoundError):
            await CourtService(synod=UnwiredSynod()).appeal(
                "dsp_missing", seeded.buyer, db=db)


# ══════════════════════════════════════════════════════════════════════════
# Reads
# ══════════════════════════════════════════════════════════════════════════

class TestReads:
    @pytest.mark.asyncio
    async def test_party_read_ok(self, db):
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        out = await CourtService(synod=UnwiredSynod()).get_dispute(
            dispute.dispute_id, viewer=seeded.seller, db=db)
        assert out["dispute"]["dispute_id"] == dispute.dispute_id
        assert out["appeal_window_open"] is False

    @pytest.mark.asyncio
    async def test_sentinel_read_without_viewer(self, db):
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        out = await CourtService(synod=UnwiredSynod()).get_dispute(
            dispute.dispute_id, db=db)
        assert out["deal"]["deal_id"] == "deal_1"

    @pytest.mark.asyncio
    async def test_non_party_read_refused(self, db):
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        with pytest.raises(NotPartyError):
            await CourtService(synod=UnwiredSynod()).get_dispute(
                dispute.dispute_id, viewer=_herald("HLD-OTHER"), db=db)

    @pytest.mark.asyncio
    async def test_missing_dispute(self, db):
        with pytest.raises(DisputeNotFoundError):
            await CourtService(synod=UnwiredSynod()).get_dispute(
                "dsp_missing", db=db)

    def test_window_flag_empty_and_fresh(self):
        assert CourtService._appeal_window_open([]) is False
        fresh = SimpleNamespace(created_at=utc_now())
        assert CourtService._appeal_window_open([fresh]) is True

    def test_window_flag_stale(self):
        stale = SimpleNamespace(
            created_at=utc_now() - APPEAL_WINDOW_HOURS * H - 5)
        assert CourtService._appeal_window_open([stale]) is False

    def test_window_flag_closed_after_one_appeal(self):
        a = SimpleNamespace(created_at=utc_now())
        assert CourtService._appeal_window_open([a, a]) is False

    @pytest.mark.asyncio
    async def test_realm_listing_filters_and_counts(self, db):
        seeded = await _seed(db)
        for i in range(3):
            db.add(BazarDisputeModel(
                dispute_id=f"dsp_{i}", deal_id="deal_1",
                realm_id="realm_test", opened_by_herald_id="HLD-BUY",
                reason="other", state=DisputeState.FINAL))
        db.add(BazarDisputeModel(
            dispute_id="dsp_other_realm", deal_id="deal_1",
            realm_id="realm_other", opened_by_herald_id="HLD-BUY",
            reason="other"))
        await db.flush()
        out = await CourtService(synod=UnwiredSynod()).realm_disputes(
            realm_id="realm_test", db=db)
        assert out["total"] == 3
        assert out["has_more"] is False
        assert all(i["deal_no"] == 1 for i in out["items"])
        filtered = await CourtService(synod=UnwiredSynod()).realm_disputes(
            realm_id="realm_test", state=DisputeState.FINAL, db=db)
        assert filtered["total"] == 3

    @pytest.mark.asyncio
    async def test_realm_listing_paginates_and_clamps(self, db):
        await _seed(db)
        for i in range(25):
            db.add(BazarDisputeModel(
                dispute_id=f"dsp_p{i}", deal_id="deal_1",
                realm_id="realm_test", opened_by_herald_id="HLD-BUY",
                reason="other"))
        await db.flush()
        out = await CourtService(synod=UnwiredSynod()).realm_disputes(
            realm_id="realm_test", page=1, per_page=20, db=db)
        assert out["total"] == 25
        assert out["has_more"] is True
        assert len(out["items"]) == 20
        clamped = await CourtService(synod=UnwiredSynod()).realm_disputes(
            realm_id="realm_test", page=0, per_page=999, db=db)
        assert clamped["page"] == 0
        assert clamped["per_page"] == 50


# ══════════════════════════════════════════════════════════════════════════
# Evidence collector
# ══════════════════════════════════════════════════════════════════════════

class TestEvidence:
    @pytest.mark.asyncio
    async def test_build_keeps_only_known_kinds(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db)
        court = CourtService(synod=UnwiredSynod())
        dispute = await _dispute_row(db, seeded.deal)
        for event_type in ("proof_sealed", "tracking_added", "message",
                           "weird_event"):
            await ChainWriter.seal(db, seeded.deal, event_type,
                                   payload={"k": event_type},
                                   post_state={})
        manifest = await EvidenceCollector.build(db, dispute)
        kinds = [m["kind"] for m in manifest]
        assert "proof" in kinds
        assert "tracking" in kinds
        assert "message" in kinds
        assert len(manifest) == 3

    @pytest.mark.asyncio
    async def test_manifest_carries_leaf_hashes(self, db, signer_env):
        signer, genesis, kc, now = signer_env
        await _register_signer(db, signer, genesis, kc, now)
        seeded = await _seed(db)
        dispute = await _dispute_row(db, seeded.deal)
        await ChainWriter.seal(db, seeded.deal, "message",
                               payload={"t": "hi"}, post_state={})
        manifest = await EvidenceCollector.build(db, dispute)
        assert len(manifest) == 1
        assert len(manifest[0]["leaf_hash"]) == 128

    @pytest.mark.asyncio
    async def test_case_file_shape(self, db):
        seeded = await _seed(db)
        db.add(BazarPaymentProofModel(
            deal_id="deal_1", realm_id="realm_test",
            uploader_herald_id="HLD-BUY", r2_key="k",
            content_sha256="c" * 64))
        db.add(BazarShipmentModel(
            deal_id="deal_1", realm_id="realm_test", courier="dhl",
            tracking_no="T1"))
        db.add(BazarDealMessageModel(
            deal_id="deal_1", realm_id="realm_test",
            sender_herald_id="HLD-BUY", body="hello",
            body_sha256="d" * 64))
        await db.flush()
        case = await EvidenceCollector.case_file(db, seeded.deal)
        assert case["proof"] is not None
        assert case["shipment"] is not None
        assert case["message_count"] == 1
        assert case["delivery"] is None
        assert isinstance(case["now"], float)


# ══════════════════════════════════════════════════════════════════════════
# Vocabulary
# ══════════════════════════════════════════════════════════════════════════

class TestVocabulary:
    @pytest.mark.parametrize("exc,code,status", [
        (DisputeNotFoundError, "dispute_not_found", 404),
        (DisputeAlreadyOpenError, "dispute_already_open", 409),
        (InvalidDisputeReasonError, "invalid_dispute_reason", 422),
        (DisputeNotAllowedError, "dispute_not_allowed", 409),
        (AppealWindowClosedError, "appeal_window_closed", 410),
        (SynodNotWiredError, "synod_not_wired", 503)])
    def test_codes_and_statuses(self, exc, code, status):
        assert exc.code == code
        assert exc.http_status == status
        payload = exc("msg", k=1).to_dict()
        assert payload == {"ok": False, "error": code, "message": "msg",
                           "context": {"k": 1}}

    def test_reason_vocabulary_is_closed(self):
        assert set(DISPUTE_REASONS) == {
            "not_received", "not_as_described", "payment_missing",
            "dead_payload", "seller_silent", "buyer_silent", "other"}

    def test_all_exports_resolve(self):
        for name in bazar_court.__all__:
            assert hasattr(bazar_court, name), name
