# -*- coding: utf-8 -*-
"""The Bazar trust vocabulary: the tag rule is total, and flags are counted right.

Tags are derived from the ledger, so the rule is a public contract with fixed
thresholds. These pin every boundary — the rails, the birth state, the flag
override — and prove the flag queries count only open files, batch without
Nones, and never divide by zero on a brand-new herald.
"""
from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from types import SimpleNamespace

from harmos.database import Base
import harmos.models  # noqa: F401
from harmos.models.bazar import BazarHeraldModel, BazarModerationFlagModel
from harmos.services.bazar_trust import (
    TAG_HARMOS_VERIFIED, TAG_SCAM_ALERT, TAG_VERIFY_BEFORE_PAY, TAG_ORDER,
    compute_trust_tags, herald_trust, herald_trust_block, herald_trust_map,
    open_flag_count, open_flag_counts, trust_block)


@pytest_asyncio.fixture()
async def db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/trust.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as session:
        yield session
    await engine.dispose()


async def _herald(db, hid: str, **kw) -> BazarHeraldModel:
    row = BazarHeraldModel(
        herald_id=hid, phone_e164=f"+1555000{hid[-4:]}",
        phone_sha256=hid.ljust(16, "0"), display_name=hid, **kw)
    db.add(row)
    await db.commit()
    return row


async def _flag(db, hid: str, status: str = "open", n: int = 1) -> None:
    db.add(BazarModerationFlagModel(
        herald_id=hid, category="scam", summary="s",
        dedupe_key=f"{hid}:{n}", status=status))
    await db.commit()


# ── The pure rule ───────────────────────────────────────────────────────────

def test_1_the_birth_state_is_verify_before_pay():
    assert compute_trust_tags(0, 0, 0, 0) == [TAG_VERIFY_BEFORE_PAY]


def test_2_a_verdict_below_the_warm_rail_is_verify_before_pay():
    assert compute_trust_tags(59, 5, 0, 0) == [TAG_VERIFY_BEFORE_PAY]


def test_3_the_warm_rail_itself_carries_no_tag():
    assert compute_trust_tags(60, 3, 0, 0) == []


def test_4_a_middling_verdict_above_the_rail_carries_no_tag():
    assert compute_trust_tags(69, 5, 0, 0) == []


def test_5_the_verified_floor_exactly_earns_the_tag():
    assert compute_trust_tags(70, 3, 0, 0) == [TAG_HARMOS_VERIFIED]


def test_6_one_deal_short_of_the_floor_is_verify_before_pay():
    assert compute_trust_tags(70, 2, 0, 0) == [TAG_VERIFY_BEFORE_PAY]


def test_7_a_lost_dispute_blocks_verified_without_falling_to_caution():
    assert compute_trust_tags(100, 3, 1, 0) == []


def test_8_an_open_flag_overrides_a_verified_record():
    assert compute_trust_tags(100, 9, 0, 1) == [TAG_SCAM_ALERT]


def test_9_an_open_flag_on_a_bad_record_is_still_only_scam_alert():
    assert compute_trust_tags(10, 0, 4, 1) == [TAG_SCAM_ALERT]


def test_10_two_open_flags_do_not_repeat_the_tag():
    assert compute_trust_tags(100, 9, 0, 2) == [TAG_SCAM_ALERT]


def test_11_the_darker_axis_always_leads():
    tags = compute_trust_tags(100, 9, 0, 1)
    assert tags[0] == TAG_SCAM_ALERT
    assert TAG_ORDER[0] == TAG_SCAM_ALERT


@pytest.mark.parametrize("verdict", [0, 50, 59, 60, 69, 70, 100])
@pytest.mark.parametrize("deals", [0, 2, 3, 9])
@pytest.mark.parametrize("lost", [0, 1])
@pytest.mark.parametrize("flags", [0, 1])
def test_12_the_rule_never_emits_more_than_one_tag(verdict, deals, lost, flags):
    assert len(compute_trust_tags(verdict, deals, lost, flags)) <= 1


def test_13_the_block_reports_verified_true_only_with_the_tag():
    assert trust_block(70, 3, 0, 100.0, 0)["verified"] is True
    assert trust_block(69, 9, 0, 100.0, 0)["verified"] is False
    assert trust_block(70, 3, 0, 100.0, 1)["verified"] is False


def test_14_the_block_publishes_the_exact_thresholds():
    rules = trust_block(50, 0, 0, 0.0, 0)["rules"]
    assert rules["verified"] == {
        "verdict_gte": 70, "sealed_deals_gte": 3,
        "disputes_lost_eq": 0, "flags_open_eq": 0}
    assert rules["verify_before_pay"] == {"verdict_lt": 60, "sealed_deals_lt": 3}
    assert rules["scam_alert"] == {"flags_open_gte": 1}


def test_15_the_block_carries_the_raw_numbers_alongside_the_tags():
    block = trust_block(72, 4, 1, 80.0, 0)
    assert (block["verdict"], block["sealed_deals"], block["disputes_lost"],
            block["kept_word_pct"], block["flags_open"]) == (72, 4, 1, 80.0, 0)


def test_16_none_fields_on_a_row_read_as_zero():
    row = SimpleNamespace(verdict=None, sealed_deals=None, disputes_lost=None,
                          kept_word_pct=0.0)
    assert herald_trust_block(row, 0)["tags"] == [TAG_VERIFY_BEFORE_PAY]


# ── The flag counter ────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_17_a_herald_with_no_flags_counts_zero(db):
    await _herald(db, "h_a")
    assert await open_flag_count("h_a", db=db) == 0


@pytest.mark.asyncio
async def test_18_only_open_flags_are_counted(db):
    await _herald(db, "h_b")
    await _flag(db, "h_b", status="open", n=1)
    await _flag(db, "h_b", status="resolved", n=2)
    assert await open_flag_count("h_b", db=db) == 1


@pytest.mark.asyncio
async def test_19_the_batch_form_defaults_unflagged_ids_to_zero(db):
    await _herald(db, "h_c")
    await _herald(db, "h_d")
    await _flag(db, "h_d")
    assert await open_flag_counts(["h_c", "h_d"], db=db) == {"h_c": 0, "h_d": 1}


@pytest.mark.asyncio
async def test_20_the_batch_form_dedupes_and_drops_empties(db):
    await _herald(db, "h_e")
    await _flag(db, "h_e")
    assert await open_flag_counts(["h_e", "h_e", "", None], db=db) == {"h_e": 1}


@pytest.mark.asyncio
async def test_21_an_empty_batch_is_an_empty_map(db):
    assert await open_flag_counts([], db=db) == {}


@pytest.mark.asyncio
async def test_22_herald_trust_folds_the_count_into_the_block(db):
    await _herald(db, "h_f", verdict=95, sealed_deals=5)
    await _flag(db, "h_f")
    block = await herald_trust(await db.get(BazarHeraldModel, "h_f"), db=db)
    assert block["tags"] == [TAG_SCAM_ALERT]
    assert block["flags_open"] == 1


@pytest.mark.asyncio
async def test_23_the_map_gives_one_block_per_herald(db):
    await _herald(db, "h_g", verdict=95, sealed_deals=5)
    await _herald(db, "h_h")
    rows = [await db.get(BazarHeraldModel, "h_g"),
            await db.get(BazarHeraldModel, "h_h")]
    result = await herald_trust_map(rows, db=db)
    assert set(result) == {"h_g", "h_h"}
    assert result["h_g"]["tags"] == [TAG_HARMOS_VERIFIED]
    assert result["h_h"]["tags"] == [TAG_VERIFY_BEFORE_PAY]


@pytest.mark.asyncio
async def test_24_a_brand_new_herald_reports_a_hundred_percent_and_no_crash(db):
    """No closed deals means no evidence of a broken word, so the percentage
    guards at 100.0 rather than dividing by zero. It is not a claim of proof:
    sealed_deals rides beside it at 0 and the tag is VERIFY BEFORE PAY."""
    await _herald(db, "h_i")
    block = await herald_trust(await db.get(BazarHeraldModel, "h_i"), db=db)
    assert block["kept_word_pct"] == 100.0
    assert block["sealed_deals"] == 0
    assert block["tags"] == [TAG_VERIFY_BEFORE_PAY]
