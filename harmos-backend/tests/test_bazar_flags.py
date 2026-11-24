# -*- coding: utf-8 -*-
"""Bazar flags proof suite — ladders, dedupe, the sentinel hammer, the court hook.

The flags plane is where a machine observation becomes a human decision, so
the suite is mostly about two guarantees that are easy to break:

* DEDUPE — one open file per pattern. A repeat must make the file hotter,
  never louder in count. The negative is that a *resolved* file must not
  absorb a recurrence; it opens fresh so the resolution stays in the record.
* FINALITY — acting is once. The negative is a second act on the same file.

`observe_ruling` gets its own attention because the court calls it inside a
ruling transaction: it must stage on the caller's session, compute before it
adds, and be deterministic. The ladders are read as data, so every rung is
pinned at the boundary and one below it.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.models.bazar import (
    BazarDealModel, BazarDisputeModel, BazarDisputeRulingModel,
    BazarHeraldModel, BazarListingModel, BazarModerationFlagModel,
    BazarRealmMemberModel, BazarRealmModel, HeraldStatus, ListingStatus,
    RealmStatus, sha512_hex, utc_now)
from harmos.services import bazar_flags
from harmos.services.bazar_flags import (
    CONTESTED_LADDER, FLAG_ACTIONS, FLAG_CATEGORIES, FLAG_SEVERITIES,
    FLAG_STATUSES, MAX_EVIDENCE_ITEMS, MAX_EVIDENCE_NOTE_LEN, MAX_RAISED_BY_LEN,
    MAX_SUMMARY_LEN, MIN_REASON_LEN, REPEAT_LOSS_LADDER, SECONDS_30D,
    BazarFlagError, FlagAction, FlagAlreadyResolvedError, FlagCategory,
    FlagNoListingRefError, FlagNotFoundError, FlagNotRealmScopedError,
    FlagSeverity, FlagService, FlagStatus, HeraldBurnedError,
    HeraldNotFoundError, InvalidFlagActionError, InvalidFlagCategoryError,
    InvalidFlagReasonError, InvalidFlagSeverityError, ListingNotFoundError,
    MembershipNotFoundError, RealmRowNotFoundError, NotSentinelError,
    _clip, _require_reason, dedupe_key_for, evidence_ref, flag_service,
    hotter_severity, ladder_severity, merge_evidence, normalize_evidence,
    require_sentinel, severity_rank)

REALM = "rlm_bazar_genesis"
SENTINEL = "HLD-SENT"
OTHER = "HLD-B"


# ══════════════════════════════════════════════════════════════════════════
# Fixtures and helpers
# ══════════════════════════════════════════════════════════════════════════

@pytest_asyncio.fixture()
async def db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/flags.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession,
                               expire_on_commit=False)
    async with maker() as session:
        yield session
    await engine.dispose()


@pytest.fixture()
def no_env_pin(monkeypatch):
    monkeypatch.delenv("BAZAR_SENTINEL_HERALD", raising=False)


async def _herald(db, herald_id=OTHER, *, status=HeraldStatus.ACTIVE,
                  lost=0, marks=0, name=None):
    h = BazarHeraldModel(
        herald_id=herald_id, phone_e164=f"+1555{abs(hash(herald_id)) % 10**7}",
        phone_sha256=sha512_hex(herald_id.encode()),
        display_name=name or herald_id, status=status, verdict=50,
        disputes_lost=lost, contested_marks=marks)
    db.add(h)
    await db.flush()
    return h


async def _realm(db, owner=SENTINEL):
    r = BazarRealmModel(realm_id=REALM, slug="genesis", name="Genesis",
                        owner_herald_id=owner, status=RealmStatus.ACTIVE)
    db.add(r)
    await db.flush()
    return r


@pytest_asyncio.fixture()
async def sentinel(db, no_env_pin):
    await _realm(db)
    return await _herald(db, SENTINEL)


async def _flag(db, flag_id="flg_1", *, herald=OTHER, category="manual",
                severity="medium", status=FlagStatus.OPEN, evidence=None,
                raises=1, realm=None, dedupe=None):
    f = BazarModerationFlagModel(
        flag_id=flag_id, herald_id=herald, realm_id=realm,
        raised_by="engine", category=category, severity=severity,
        status=status, summary="s", evidence=evidence,
        dedupe_key=dedupe or f"{category}:{herald}", raise_count=raises)
    db.add(f)
    await db.flush()
    return f


def _deal(buyer=OTHER, seller="HLD-S"):
    return SimpleNamespace(buyer_herald_id=buyer, seller_herald_id=seller,
                           realm_id=REALM, deal_id="deal_1")


def _dispute(dispute_id="dsp_1"):
    return SimpleNamespace(dispute_id=dispute_id)


def _ruling(ruling_id="rul_1", outcome="buyer_favored", tier=1,
            appeal_of=None):
    return SimpleNamespace(ruling_id=ruling_id, outcome=outcome, tier=tier,
                           appeal_of=appeal_of)


# ══════════════════════════════════════════════════════════════════════════
# Severity arithmetic
# ══════════════════════════════════════════════════════════════════════════

class TestSeverity:
    def test_rank_order(self):
        assert severity_rank(FlagSeverity.LOW) < \
            severity_rank(FlagSeverity.MEDIUM) < \
            severity_rank(FlagSeverity.HIGH) < \
            severity_rank(FlagSeverity.CRITICAL)

    def test_unknown_ranks_below_low(self):
        assert severity_rank("nonsense") == 0
        assert severity_rank("nonsense") < severity_rank(FlagSeverity.LOW)

    def test_hotter_picks_the_hotter(self):
        assert hotter_severity(FlagSeverity.LOW,
                               FlagSeverity.CRITICAL) == FlagSeverity.CRITICAL
        assert hotter_severity(FlagSeverity.HIGH,
                               FlagSeverity.LOW) == FlagSeverity.HIGH

    def test_unknown_never_masquerades_as_urgent(self):
        assert hotter_severity("nonsense", FlagSeverity.LOW) == FlagSeverity.LOW

    def test_equal_returns_first(self):
        assert hotter_severity(FlagSeverity.HIGH,
                               FlagSeverity.HIGH) == FlagSeverity.HIGH


class TestLadders:
    @pytest.mark.parametrize("ladder", [REPEAT_LOSS_LADDER, CONTESTED_LADDER])
    def test_below_floor_is_none(self, ladder):
        assert ladder_severity(ladder, 0) is None
        assert ladder_severity(ladder, ladder[-1][0] - 1) is None

    @pytest.mark.parametrize("ladder", [REPEAT_LOSS_LADDER, CONTESTED_LADDER])
    def test_every_rung_reached(self, ladder):
        for threshold, severity in ladder:
            assert ladder_severity(ladder, threshold) == severity

    def test_above_top_stays_critical(self):
        assert ladder_severity(REPEAT_LOSS_LADDER, 99) == FlagSeverity.CRITICAL
        assert ladder_severity(CONTESTED_LADDER, 99) == FlagSeverity.CRITICAL

    def test_repeat_loss_exact_rungs(self):
        assert ladder_severity(REPEAT_LOSS_LADDER, 3) == FlagSeverity.MEDIUM
        assert ladder_severity(REPEAT_LOSS_LADDER, 5) == FlagSeverity.HIGH
        assert ladder_severity(REPEAT_LOSS_LADDER, 8) == FlagSeverity.CRITICAL

    def test_contested_floor_is_higher(self):
        # both parties take a fog mark, so the floor is 2 not 3
        assert ladder_severity(CONTESTED_LADDER, 1) is None
        assert ladder_severity(CONTESTED_LADDER, 2) == FlagSeverity.MEDIUM


# ══════════════════════════════════════════════════════════════════════════
# Helpers
# ══════════════════════════════════════════════════════════════════════════

class TestReason:
    def test_short_refused(self):
        with pytest.raises(InvalidFlagReasonError):
            _require_reason("x" * (MIN_REASON_LEN - 1))

    def test_exactly_floor_accepted(self):
        assert _require_reason("x" * MIN_REASON_LEN) == "x" * MIN_REASON_LEN

    def test_whitespace_stripped(self):
        assert _require_reason("  " + "x" * MIN_REASON_LEN + "  ") == \
            "x" * MIN_REASON_LEN

    def test_blank_refused(self):
        with pytest.raises(InvalidFlagReasonError):
            _require_reason("   ")


class TestClip:
    def test_short_unchanged(self):
        assert _clip("abc", 10) == "abc"

    def test_exact_limit_unchanged(self):
        assert _clip("a" * 10, 10) == "a" * 10

    def test_over_truncates_to_limit(self):
        out = _clip("a" * 50, 10)
        assert len(out) == 10
        assert out.endswith("…")

    def test_none_is_empty(self):
        assert _clip(None, 5) == ""


class TestNormalizeEvidence:
    def test_drops_non_dicts(self):
        assert normalize_evidence(["x", 1, None]) == []

    def test_drops_missing_kind_or_ref(self):
        assert normalize_evidence([{"kind": "deal"}, {"ref": "d1"}]) == []

    def test_keeps_kind_and_ref(self):
        assert normalize_evidence([{"kind": "deal", "ref": "d1"}]) == [
            {"kind": "deal", "ref": "d1"}]

    def test_caps_items(self):
        raw = [{"kind": "k", "ref": str(i)} for i in range(100)]
        assert len(normalize_evidence(raw)) == MAX_EVIDENCE_ITEMS

    def test_clips_note(self):
        out = normalize_evidence([{"kind": "k", "ref": "r",
                                   "note": "n" * 900}])
        assert len(out[0]["note"]) == MAX_EVIDENCE_NOTE_LEN

    def test_none_yields_empty(self):
        assert normalize_evidence(None) == []


class TestMergeEvidence:
    def test_dedupes_on_pair(self):
        existing = [{"kind": "deal", "ref": "d1"}]
        assert merge_evidence(existing, [{"kind": "deal", "ref": "d1"}]) == \
            existing

    def test_appends_new(self):
        out = merge_evidence([{"kind": "deal", "ref": "d1"}],
                             [{"kind": "deal", "ref": "d2"}])
        assert [e["ref"] for e in out] == ["d1", "d2"]

    def test_caps_total(self):
        existing = [{"kind": "k", "ref": str(i)}
                    for i in range(MAX_EVIDENCE_ITEMS)]
        out = merge_evidence(existing, [{"kind": "k", "ref": "new"}])
        assert len(out) == MAX_EVIDENCE_ITEMS

    def test_none_existing(self):
        out = merge_evidence(None, [{"kind": "k", "ref": "r"}])
        assert out == [{"kind": "k", "ref": "r"}]

    def test_ignores_malformed_existing(self):
        out = merge_evidence(["junk"], [{"kind": "k", "ref": "r"}])
        assert len(out) == 2


class TestDedupeKey:
    def test_pattern_key(self):
        assert dedupe_key_for("manual", "HLD-A") == "manual:HLD-A"

    def test_scoped_key(self):
        assert dedupe_key_for("appeal_overturn", "HLD-A", scope="rul_1") == \
            "appeal_overturn:HLD-A:rul_1"

    def test_capped(self):
        assert len(dedupe_key_for("c" * 200, "H", scope="s" * 200)) == 160


class TestEvidenceRef:
    def test_shape(self):
        assert evidence_ref("deal", "d1") == {"kind": "deal", "ref": "d1"}

    def test_note_clipped(self):
        assert len(evidence_ref("k", "r", note="n" * 900)["note"]) == \
            MAX_EVIDENCE_NOTE_LEN


# ══════════════════════════════════════════════════════════════════════════
# Sentinel gate
# ══════════════════════════════════════════════════════════════════════════

class TestSentinelGate:
    @pytest.mark.asyncio
    async def test_genesis_owner_passes(self, db, sentinel):
        await require_sentinel(sentinel, db=db)

    @pytest.mark.asyncio
    async def test_env_pin_passes(self, db, monkeypatch):
        monkeypatch.setenv("BAZAR_SENTINEL_HERALD", OTHER)
        await require_sentinel(await _herald(db), db=db)

    @pytest.mark.asyncio
    async def test_other_herald_refused(self, db, sentinel, no_env_pin):
        stranger = await _herald(db, "HLD-X")
        with pytest.raises(NotSentinelError):
            await require_sentinel(stranger, db=db)

    @pytest.mark.asyncio
    async def test_no_realm_refused(self, db, no_env_pin):
        with pytest.raises(NotSentinelError):
            await require_sentinel(await _herald(db), db=db)

    @pytest.mark.asyncio
    async def test_env_pin_does_not_need_a_realm(self, db, monkeypatch):
        monkeypatch.setenv("BAZAR_SENTINEL_HERALD", OTHER)
        await require_sentinel(await _herald(db), db=db)


# ══════════════════════════════════════════════════════════════════════════
# Raising and merging
# ══════════════════════════════════════════════════════════════════════════

class TestRaiseFlag:
    @pytest.mark.asyncio
    async def test_new_flag(self, db):
        out = await flag_service.raise_flag(
            OTHER, FlagCategory.MANUAL, FlagSeverity.LOW, "first sighting",
            evidence=[{"kind": "deal", "ref": "d1"}], db=db)
        assert out["merged"] is False
        flag = out["flag"]
        assert flag["status"] == FlagStatus.OPEN
        assert flag["raise_count"] == 1
        assert flag["evidence"] == [{"kind": "deal", "ref": "d1"}]

    @pytest.mark.asyncio
    async def test_new_flag_has_an_id(self, db):
        """The caller is handed a projection; an id must already exist."""
        out = await flag_service.raise_flag(
            OTHER, FlagCategory.MANUAL, FlagSeverity.LOW, "s", db=db)
        assert out["flag"]["flag_id"] is not None

    @pytest.mark.asyncio
    async def test_bad_category(self, db):
        with pytest.raises(InvalidFlagCategoryError) as exc:
            await flag_service.raise_flag(OTHER, "nope", FlagSeverity.LOW,
                                          "s", db=db)
        assert exc.value.ctx["allowed"] == list(FLAG_CATEGORIES)

    @pytest.mark.asyncio
    async def test_bad_severity(self, db):
        with pytest.raises(InvalidFlagSeverityError):
            await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                          "nope", "s", db=db)

    @pytest.mark.asyncio
    async def test_merge_ratchets_severity(self, db):
        await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                      FlagSeverity.LOW, "one", db=db)
        out = await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                            FlagSeverity.HIGH, "two", db=db)
        assert out["merged"] is True
        assert out["flag"]["severity"] == FlagSeverity.HIGH

    @pytest.mark.asyncio
    async def test_merge_never_lowers_severity(self, db):
        await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                      FlagSeverity.CRITICAL, "one", db=db)
        out = await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                            FlagSeverity.LOW, "two", db=db)
        assert out["flag"]["severity"] == FlagSeverity.CRITICAL

    @pytest.mark.asyncio
    async def test_merge_counts_and_accumulates(self, db):
        await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                      FlagSeverity.LOW, "one",
                                      evidence=[{"kind": "deal", "ref": "d1"}],
                                      db=db)
        out = await flag_service.raise_flag(
            OTHER, FlagCategory.MANUAL, FlagSeverity.LOW, "two",
            evidence=[{"kind": "deal", "ref": "d2"}], db=db)
        assert out["flag"]["raise_count"] == 2
        assert [e["ref"] for e in out["flag"]["evidence"]] == ["d1", "d2"]

    @pytest.mark.asyncio
    async def test_merge_keeps_one_row(self, db):
        await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                      FlagSeverity.LOW, "one", db=db)
        await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                      FlagSeverity.LOW, "two", db=db)
        rows = (await db.execute(select(BazarModerationFlagModel))).scalars().all()
        assert len(rows) == 1

    @pytest.mark.asyncio
    async def test_resolved_file_opens_fresh(self, db):
        await _flag(db, status=FlagStatus.ACTED)
        out = await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                            FlagSeverity.LOW, "again", db=db)
        assert out["merged"] is False

    @pytest.mark.asyncio
    async def test_realm_filled_only_when_absent(self, db):
        first = await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                             FlagSeverity.LOW, "s", db=db)
        assert first["flag"]["realm_id"] is None
        out = await flag_service.raise_flag(OTHER, FlagCategory.MANUAL,
                                            FlagSeverity.LOW, "s",
                                            realm_id=REALM, db=db)
        assert out["flag"]["realm_id"] == REALM

    @pytest.mark.asyncio
    async def test_summary_and_raised_by_clipped(self, db):
        out = await flag_service.raise_flag(
            OTHER, FlagCategory.MANUAL, FlagSeverity.LOW, "s" * 900,
            raised_by="w" * 200, db=db)
        assert len(out["flag"]["summary"]) == MAX_SUMMARY_LEN
        assert len(out["flag"]["raised_by"]) == MAX_RAISED_BY_LEN


# ══════════════════════════════════════════════════════════════════════════
# Listing and inspection
# ══════════════════════════════════════════════════════════════════════════

class TestListFlags:
    @pytest.mark.asyncio
    async def test_gated(self, db, no_env_pin):
        with pytest.raises(NotSentinelError):
            await flag_service.list_flags(await _herald(db, "HLD-X"), db=db)

    @pytest.mark.asyncio
    async def test_filters(self, db, sentinel):
        await _flag(db, "flg_1", category="manual", severity="low")
        await _flag(db, "flg_2", category="contested_pattern", severity="high",
                    status=FlagStatus.ACTED)
        out = await flag_service.list_flags(sentinel, category="manual", db=db)
        assert [i["flag_id"] for i in out["items"]] == ["flg_1"]
        out = await flag_service.list_flags(sentinel, severity="high", db=db)
        assert [i["flag_id"] for i in out["items"]] == ["flg_2"]
        out = await flag_service.list_flags(sentinel, status="acted", db=db)
        assert [i["flag_id"] for i in out["items"]] == ["flg_2"]

    @pytest.mark.asyncio
    async def test_herald_filter_and_counts(self, db, sentinel):
        await _flag(db, "flg_1", herald="HLD-A")
        await _flag(db, "flg_2", herald=OTHER)
        out = await flag_service.list_flags(sentinel, herald_id="HLD-A", db=db)
        assert out["total"] == 1
        assert [i["flag_id"] for i in out["items"]] == ["flg_1"]

    @pytest.mark.asyncio
    async def test_pagination(self, db, sentinel):
        for i in range(3):
            await _flag(db, f"flg_{i}")
        out = await flag_service.list_flags(sentinel, page=1, per_page=2, db=db)
        assert out["has_more"] is True
        assert len(out["items"]) == 2
        assert out["per_page"] == 2

    @pytest.mark.asyncio
    async def test_per_page_clamped(self, db, sentinel):
        out = await flag_service.list_flags(sentinel, per_page=999, db=db)
        assert out["per_page"] == 100

    @pytest.mark.asyncio
    async def test_page_floored(self, db, sentinel):
        out = await flag_service.list_flags(sentinel, page=0, db=db)
        assert out["page"] == 1


class TestGetFlag:
    @pytest.mark.asyncio
    async def test_found(self, db, sentinel):
        await _flag(db, "flg_1")
        out = await flag_service.get_flag("flg_1", sentinel, db=db)
        assert out["flag"]["flag_id"] == "flg_1"

    @pytest.mark.asyncio
    async def test_missing(self, db, sentinel):
        with pytest.raises(FlagNotFoundError):
            await flag_service.get_flag("nope", sentinel, db=db)

    @pytest.mark.asyncio
    async def test_gated(self, db, no_env_pin):
        await _flag(db, "flg_1")
        with pytest.raises(NotSentinelError):
            await flag_service.get_flag("flg_1", await _herald(db, "HLD-X"),
                                        db=db)


# ══════════════════════════════════════════════════════════════════════════
# Acting
# ══════════════════════════════════════════════════════════════════════════

class TestActOnFlag:
    @pytest.mark.asyncio
    async def test_gated(self, db, no_env_pin):
        await _flag(db, "flg_1")
        with pytest.raises(NotSentinelError):
            await flag_service.act_on_flag("flg_1", await _herald(db, "HLD-X"),
                                           FlagAction.DISMISS,
                                           "a good enough reason", db=db)

    @pytest.mark.asyncio
    async def test_bad_action(self, db, sentinel):
        await _flag(db, "flg_1")
        with pytest.raises(InvalidFlagActionError):
            await flag_service.act_on_flag("flg_1", sentinel, "nope",
                                           "a good enough reason", db=db)

    @pytest.mark.asyncio
    async def test_short_reason(self, db, sentinel):
        await _flag(db, "flg_1")
        with pytest.raises(InvalidFlagReasonError):
            await flag_service.act_on_flag("flg_1", sentinel,
                                           FlagAction.DISMISS, "short", db=db)

    @pytest.mark.asyncio
    async def test_missing_flag(self, db, sentinel):
        with pytest.raises(FlagNotFoundError):
            await flag_service.act_on_flag("nope", sentinel, FlagAction.DISMISS,
                                           "a good enough reason", db=db)

    @pytest.mark.asyncio
    async def test_already_resolved_carries_context(self, db, sentinel):
        await _flag(db, "flg_1", status=FlagStatus.ACTED)
        with pytest.raises(FlagAlreadyResolvedError) as exc:
            await flag_service.act_on_flag("flg_1", sentinel,
                                           FlagAction.DISMISS,
                                           "a good enough reason", db=db)
        assert "resolution_action" in exc.value.ctx

    @pytest.mark.asyncio
    async def test_dismiss_sets_dismissed(self, db, sentinel):
        f = await _flag(db, "flg_1")
        out = await flag_service.act_on_flag(
            "flg_1", sentinel, FlagAction.DISMISS,
            "nothing to see on inspection", db=db)
        assert f.status == FlagStatus.DISMISSED
        assert f.resolution_action == FlagAction.DISMISS
        assert f.resolved_by == SENTINEL
        assert f.resolved_at is not None
        assert out["effect"]["kind"] == "dismiss"

    @pytest.mark.asyncio
    async def test_note_sets_acted(self, db, sentinel):
        f = await _flag(db, "flg_1")
        await flag_service.act_on_flag("flg_1", sentinel, FlagAction.NOTE,
                                       "worth watching next quarter", db=db)
        assert f.status == FlagStatus.ACTED
        assert f.resolution_reason == "worth watching next quarter"

    @pytest.mark.asyncio
    async def test_second_act_refused(self, db, sentinel):
        await _flag(db, "flg_1")
        await flag_service.act_on_flag("flg_1", sentinel, FlagAction.NOTE,
                                       "a good enough reason", db=db)
        with pytest.raises(FlagAlreadyResolvedError):
            await flag_service.act_on_flag("flg_1", sentinel,
                                           FlagAction.DISMISS,
                                           "another good reason", db=db)


# ══════════════════════════════════════════════════════════════════════════
# Effect handlers
# ══════════════════════════════════════════════════════════════════════════

class TestSuspendEffect:
    @pytest.mark.asyncio
    async def test_suspends_and_records_previous(self, db, sentinel):
        target = await _herald(db, OTHER)
        await _flag(db, "flg_1")
        out = await flag_service.act_on_flag(
            "flg_1", sentinel, FlagAction.SUSPEND_HERALD,
            "repeated no-shows", db=db)
        assert target.status == HeraldStatus.SUSPENDED
        assert out["effect"]["previous_status"] == HeraldStatus.ACTIVE

    @pytest.mark.asyncio
    async def test_burned_refused(self, db, sentinel):
        await _herald(db, OTHER, status=HeraldStatus.BURNED)
        await _flag(db, "flg_1")
        with pytest.raises(HeraldBurnedError):
            await flag_service.act_on_flag(
                "flg_1", sentinel, FlagAction.SUSPEND_HERALD,
                "repeated no-shows", db=db)

    @pytest.mark.asyncio
    async def test_missing_herald(self, db, sentinel):
        await _flag(db, "flg_1", herald="HLD-GONE")
        with pytest.raises(HeraldNotFoundError):
            await flag_service.act_on_flag(
                "flg_1", sentinel, FlagAction.SUSPEND_HERALD,
                "repeated no-shows", db=db)

    @pytest.mark.asyncio
    async def test_verdict_untouched(self, db, sentinel):
        target = await _herald(db, OTHER)
        target.verdict = 77
        await _flag(db, "flg_1")
        await flag_service.act_on_flag("flg_1", sentinel,
                                       FlagAction.SUSPEND_HERALD,
                                       "repeated no-shows", db=db)
        assert target.verdict == 77


class TestReinstateEffect:
    @pytest.mark.asyncio
    async def test_reinstates(self, db, sentinel):
        target = await _herald(db, OTHER, status=HeraldStatus.SUSPENDED)
        await _flag(db, "flg_1")
        out = await flag_service.act_on_flag(
            "flg_1", sentinel, FlagAction.REINSTATE_HERALD,
            "appeal upheld by operator", db=db)
        assert target.status == HeraldStatus.ACTIVE
        assert out["effect"]["previous_status"] == HeraldStatus.SUSPENDED

    @pytest.mark.asyncio
    async def test_already_active_is_a_noop_receipt(self, db, sentinel):
        await _herald(db, OTHER)
        await _flag(db, "flg_1")
        out = await flag_service.act_on_flag(
            "flg_1", sentinel, FlagAction.REINSTATE_HERALD,
            "appeal upheld by operator", db=db)
        assert out["effect"]["new_status"] == HeraldStatus.ACTIVE
        assert "already active" in out["effect"]["summary"]

    @pytest.mark.asyncio
    async def test_burned_refused(self, db, sentinel):
        await _herald(db, OTHER, status=HeraldStatus.BURNED)
        await _flag(db, "flg_1")
        with pytest.raises(HeraldBurnedError):
            await flag_service.act_on_flag(
                "flg_1", sentinel, FlagAction.REINSTATE_HERALD,
                "appeal upheld by operator", db=db)


class TestRemoveMemberEffect:
    @pytest.mark.asyncio
    async def test_platform_scoped_refused(self, db, sentinel):
        await _herald(db, OTHER)
        await _flag(db, "flg_1", realm=None)
        with pytest.raises(FlagNotRealmScopedError):
            await flag_service.act_on_flag(
                "flg_1", sentinel, FlagAction.REMOVE_MEMBER,
                "broke the realm rules", db=db)

    @pytest.mark.asyncio
    async def test_no_roster_row(self, db, sentinel):
        await _herald(db, OTHER)
        await _flag(db, "flg_1", realm=REALM)
        with pytest.raises(MembershipNotFoundError):
            await flag_service.act_on_flag(
                "flg_1", sentinel, FlagAction.REMOVE_MEMBER,
                "broke the realm rules", db=db)

    @pytest.mark.asyncio
    async def test_closes_the_row(self, db, sentinel):
        await _herald(db, OTHER)
        member = BazarRealmMemberModel(realm_id=REALM, herald_id=OTHER)
        db.add(member)
        await db.flush()
        await _flag(db, "flg_1", realm=REALM)
        out = await flag_service.act_on_flag(
            "flg_1", sentinel, FlagAction.REMOVE_MEMBER,
            "broke the realm rules", db=db)
        assert member.is_active is False
        assert member.removed_reason == "broke the realm rules"
        assert out["effect"]["was_active"] is True

    @pytest.mark.asyncio
    async def test_already_closed(self, db, sentinel):
        await _herald(db, OTHER)
        member = BazarRealmMemberModel(realm_id=REALM, herald_id=OTHER,
                                       is_active=False)
        db.add(member)
        await db.flush()
        await _flag(db, "flg_1", realm=REALM)
        out = await flag_service.act_on_flag(
            "flg_1", sentinel, FlagAction.REMOVE_MEMBER,
            "broke the realm rules", db=db)
        assert out["effect"]["was_active"] is False


class TestRemoveListingEffect:
    @pytest.mark.asyncio
    async def test_no_listing_ref(self, db, sentinel):
        await _flag(db, "flg_1", evidence=[{"kind": "deal", "ref": "d1"}])
        with pytest.raises(FlagNoListingRefError):
            await flag_service.act_on_flag(
                "flg_1", sentinel, FlagAction.REMOVE_LISTING,
                "counterfeit photographs", db=db)

    @pytest.mark.asyncio
    async def test_missing_listing(self, db, sentinel):
        await _flag(db, "flg_1",
                    evidence=[{"kind": "listing", "ref": "lst_gone"}])
        with pytest.raises(ListingNotFoundError):
            await flag_service.act_on_flag(
                "flg_1", sentinel, FlagAction.REMOVE_LISTING,
                "counterfeit photographs", db=db)

    @pytest.mark.asyncio
    async def test_removes_from_evidence_ref(self, db, sentinel):
        listing = BazarListingModel(
            listing_id="lst_1", realm_id=REALM, seller_herald_id=OTHER,
            title="t", price=1.0, listing_type="physical",
            status=ListingStatus.ACTIVE)
        db.add(listing)
        await db.flush()
        await _flag(db, "flg_1",
                    evidence=[{"kind": "deal", "ref": "d1"},
                              {"kind": "listing", "ref": "lst_1"}])
        out = await flag_service.act_on_flag(
            "flg_1", sentinel, FlagAction.REMOVE_LISTING,
            "counterfeit photographs", db=db)
        assert listing.status == ListingStatus.REMOVED
        assert out["effect"]["listing_id"] == "lst_1"

    @pytest.mark.asyncio
    async def test_already_removed(self, db, sentinel):
        listing = BazarListingModel(
            listing_id="lst_1", realm_id=REALM, seller_herald_id=OTHER,
            title="t", price=1.0, listing_type="physical",
            status=ListingStatus.REMOVED)
        db.add(listing)
        await db.flush()
        await _flag(db, "flg_1",
                    evidence=[{"kind": "listing", "ref": "lst_1"}])
        out = await flag_service.act_on_flag(
            "flg_1", sentinel, FlagAction.REMOVE_LISTING,
            "counterfeit photographs", db=db)
        assert "already removed" in out["effect"]["summary"]


class TestSuspendRealmEffect:
    @pytest.mark.asyncio
    async def test_platform_scoped_refused(self, db, sentinel):
        await _flag(db, "flg_1", realm=None)
        with pytest.raises(FlagNotRealmScopedError):
            await flag_service.act_on_flag(
                "flg_1", sentinel, FlagAction.SUSPEND_REALM,
                "marketplace-wide fraud ring", db=db)

    @pytest.mark.asyncio
    async def test_missing_realm(self, db, sentinel):
        await _flag(db, "flg_1", realm="rlm_gone")
        with pytest.raises(RealmRowNotFoundError):
            await flag_service.act_on_flag(
                "flg_1", sentinel, FlagAction.SUSPEND_REALM,
                "marketplace-wide fraud ring", db=db)

    @pytest.mark.asyncio
    async def test_suspends(self, db, sentinel):
        realm = await db.get(BazarRealmModel, REALM)
        await _flag(db, "flg_1", realm=REALM)
        out = await flag_service.act_on_flag(
            "flg_1", sentinel, FlagAction.SUSPEND_REALM,
            "marketplace-wide fraud ring", db=db)
        assert realm.status == RealmStatus.SUSPENDED
        assert out["effect"]["previous_status"] == RealmStatus.ACTIVE

    @pytest.mark.asyncio
    async def test_already_suspended(self, db, sentinel):
        realm = await db.get(BazarRealmModel, REALM)
        realm.status = RealmStatus.SUSPENDED
        await db.flush()
        await _flag(db, "flg_1", realm=REALM)
        out = await flag_service.act_on_flag(
            "flg_1", sentinel, FlagAction.SUSPEND_REALM,
            "marketplace-wide fraud ring", db=db)
        assert "already suspended" in out["effect"]["summary"]


# ══════════════════════════════════════════════════════════════════════════
# The court hook
# ══════════════════════════════════════════════════════════════════════════

class TestObserveRuling:
    @pytest.mark.asyncio
    async def test_below_ladders_raises_nothing(self, db):
        await _herald(db, OTHER, lost=2, marks=1)
        await _herald(db, "HLD-S", lost=0, marks=0)
        out = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling(), )
        assert out == []

    @pytest.mark.asyncio
    async def test_repeat_loss_at_threshold(self, db):
        await _herald(db, OTHER, lost=3)
        await _herald(db, "HLD-S")
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling(outcome="seller_favored"))
        assert len(raised) == 1
        assert raised[0]["category"] == FlagCategory.REPEAT_DISPUTE_LOSS
        assert raised[0]["severity"] == FlagSeverity.MEDIUM
        assert raised[0]["raised_by"] == "court"

    @pytest.mark.asyncio
    async def test_loss_ladder_escalates(self, db):
        await _herald(db, OTHER, lost=8)
        await _herald(db, "HLD-S")
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling(outcome="seller_favored"))
        assert raised[0]["severity"] == FlagSeverity.CRITICAL

    @pytest.mark.asyncio
    async def test_contested_at_threshold(self, db):
        await _herald(db, OTHER, marks=2)
        await _herald(db, "HLD-S")
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling(tier=3, outcome="contested"))
        assert [r["category"] for r in raised] == [FlagCategory.CONTESTED_PATTERN]
        assert raised[0]["severity"] == FlagSeverity.MEDIUM

    @pytest.mark.asyncio
    async def test_both_parties_evaluated(self, db):
        await _herald(db, OTHER, lost=3)
        await _herald(db, "HLD-S", lost=3)
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling())
        assert {r["herald_id"] for r in raised} == {OTHER, "HLD-S"}

    @pytest.mark.asyncio
    async def test_evidence_carries_the_counter(self, db):
        await _herald(db, OTHER, lost=3)
        await _herald(db, "HLD-S")
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling())
        kinds = {e["kind"]: e.get("note") for e in raised[0]["evidence"]}
        assert kinds["counter"] == "3"
        assert "ruling" in kinds and "dispute" in kinds and "deal" in kinds

    @pytest.mark.asyncio
    async def test_raised_flags_have_ids(self, db):
        await _herald(db, OTHER, lost=3)
        await _herald(db, "HLD-S")
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling())
        assert raised[0]["flag_id"] is not None

    @pytest.mark.asyncio
    async def test_missing_party_skipped(self, db):
        await _herald(db, "HLD-S", lost=3)
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(buyer="HLD-GONE"), _ruling())
        assert [r["herald_id"] for r in raised] == ["HLD-S"]

    @pytest.mark.asyncio
    async def test_repeat_observation_merges(self, db):
        await _herald(db, OTHER, lost=3)
        await _herald(db, "HLD-S")
        await flag_service.observe_ruling(db, _dispute("d1"), _deal(), _ruling())
        await flag_service.observe_ruling(db, _dispute("d2"), _deal(), _ruling())
        rows = (await db.execute(
            select(BazarModerationFlagModel))).scalars().all()
        assert len(rows) == 1
        assert rows[0].raise_count == 2


class TestOverturn:
    async def _prior(self, db, outcome="buyer_favored"):
        prior = BazarDisputeRulingModel(
            ruling_id="rul_prior", dispute_id="dsp_1", deal_id="deal_1",
            realm_id=REALM, tier=1, outcome=outcome)
        db.add(prior)
        await db.flush()
        return prior

    @pytest.mark.asyncio
    async def test_flip_flags_the_originally_favored(self, db):
        await _herald(db, OTHER)
        await _herald(db, "HLD-S")
        await self._prior(db, "buyer_favored")
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling("rul_new", "seller_favored",
                                             appeal_of="rul_prior"))
        assert [r["category"] for r in raised] == [FlagCategory.APPEAL_OVERTURN]
        assert raised[0]["herald_id"] == OTHER
        assert raised[0]["severity"] == FlagSeverity.LOW
        row = (await db.execute(
            select(BazarModerationFlagModel))).scalars().one()
        assert row.dedupe_key == (
            f"{FlagCategory.APPEAL_OVERTURN}:{OTHER}:rul_prior")

    @pytest.mark.asyncio
    async def test_same_outcome_says_nothing(self, db):
        await _herald(db, OTHER)
        await _herald(db, "HLD-S")
        await self._prior(db, "buyer_favored")
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling("rul_new", "buyer_favored",
                                             appeal_of="rul_prior"))
        assert raised == []

    @pytest.mark.asyncio
    async def test_missing_prior_is_defensive(self, db):
        await _herald(db, OTHER)
        await _herald(db, "HLD-S")
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling("rul_new", "seller_favored",
                                             appeal_of="rul_missing"))
        assert raised == []

    @pytest.mark.asyncio
    async def test_cancel_original_favors_nobody(self, db):
        await _herald(db, OTHER)
        await _herald(db, "HLD-S")
        await self._prior(db, "cancel_deal")
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling("rul_new", "seller_favored",
                                             appeal_of="rul_prior"))
        assert raised == []

    @pytest.mark.asyncio
    async def test_same_reversal_never_double_counts(self, db):
        await _herald(db, OTHER)
        await _herald(db, "HLD-S")
        await self._prior(db, "buyer_favored")
        await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling("rul_new", "seller_favored",
                                             appeal_of="rul_prior"))
        # resolve the file, then the same reversal recurs
        row = (await db.execute(
            select(BazarModerationFlagModel))).scalars().one()
        row.status = FlagStatus.ACTED
        await db.flush()
        raised = await flag_service.observe_ruling(
            db, _dispute(), _deal(), _ruling("rul_new2", "seller_favored",
                                             appeal_of="rul_prior"))
        assert raised == []


# ══════════════════════════════════════════════════════════════════════════
# Stats
# ══════════════════════════════════════════════════════════════════════════

class TestFlagStats:
    @pytest.mark.asyncio
    async def test_empty_is_honest_zeros(self, db, sentinel):
        out = await flag_service.flag_stats(sentinel, db=db)
        assert out["open_total"] == 0
        assert out["resolved_30d"] == 0
        assert out["hottest"] == []
        assert set(out["open_by_severity"]) == set(FLAG_SEVERITIES)
        assert set(out["open_by_category"]) == set(FLAG_CATEGORIES)

    @pytest.mark.asyncio
    async def test_counts_by_severity_and_category(self, db, sentinel):
        await _flag(db, "flg_1", severity="high", category="manual")
        await _flag(db, "flg_2", severity="high", category="manual")
        await _flag(db, "flg_3", severity="low", category="appeal_overturn")
        out = await flag_service.flag_stats(sentinel, db=db)
        assert out["open_total"] == 3
        assert out["open_by_severity"]["high"] == 2
        assert out["open_by_category"]["manual"] == 2

    @pytest.mark.asyncio
    async def test_resolved_window(self, db, sentinel):
        old = await _flag(db, "flg_1", status=FlagStatus.ACTED)
        old.resolved_at = utc_now() - SECONDS_30D - 100
        new = await _flag(db, "flg_2", status=FlagStatus.DISMISSED)
        new.resolved_at = utc_now() - 10
        await db.flush()
        out = await flag_service.flag_stats(sentinel, db=db)
        assert out["resolved_30d"] == 1

    @pytest.mark.asyncio
    async def test_hottest_is_by_raise_count(self, db, sentinel):
        await _flag(db, "flg_1", raises=1)
        await _flag(db, "flg_2", raises=9)
        out = await flag_service.flag_stats(sentinel, db=db)
        assert out["hottest"][0]["flag_id"] == "flg_2"

    @pytest.mark.asyncio
    async def test_hottest_capped_at_five(self, db, sentinel):
        for i in range(8):
            await _flag(db, f"flg_{i}")
        out = await flag_service.flag_stats(sentinel, db=db)
        assert len(out["hottest"]) == 5

    @pytest.mark.asyncio
    async def test_gated(self, db, no_env_pin):
        with pytest.raises(NotSentinelError):
            await flag_service.flag_stats(await _herald(db, "HLD-X"), db=db)


# ══════════════════════════════════════════════════════════════════════════
# Vocabulary
# ══════════════════════════════════════════════════════════════════════════

class TestVocabulary:
    @pytest.mark.parametrize("exc,code,status", [
        (FlagAlreadyResolvedError, "flag_already_resolved", 409),
        (InvalidFlagActionError, "invalid_flag_action", 422),
        (InvalidFlagReasonError, "invalid_flag_reason", 422),
        (FlagNotRealmScopedError, "flag_not_realm_scoped", 409),
        (FlagNoListingRefError, "flag_no_listing_ref", 409),
        (ListingNotFoundError, "listing_not_found", 404),
        (RealmRowNotFoundError, "realm_not_found", 404),
        (HeraldNotFoundError, "herald_not_found", 404),
        (HeraldBurnedError, "herald_burned", 409),
        (MembershipNotFoundError, "membership_not_found", 404),
        (InvalidFlagCategoryError, "invalid_flag_category", 422),
        (InvalidFlagSeverityError, "invalid_flag_severity", 422)])
    def test_codes(self, exc, code, status):
        assert exc.code == code
        assert exc.http_status == status
        assert exc("m", k=1).to_dict() == {"error": code, "message": "m",
                                           "k": 1}

    def test_vocabularies_are_closed_and_total(self):
        assert set(FLAG_CATEGORIES) == {
            "repeat_dispute_loss", "contested_pattern", "appeal_overturn",
            "manual"}
        assert set(FLAG_SEVERITIES) == {"low", "medium", "high", "critical"}
        assert set(FLAG_STATUSES) == {"open", "dismissed", "acted"}
        assert len(FLAG_ACTIONS) == 7

    def test_all_exports_resolve(self):
        for name in bazar_flags.__all__:
            assert hasattr(bazar_flags, name), name
