# -*- coding: utf-8 -*-
"""Q4a/b/c — batch-rule error_code + overflow honesty + 503 contract."""
from __future__ import annotations
import pytest
from unittest.mock import AsyncMock, patch
from harmos.services.verdict_service import batch_rule, _classify_batch_error
from harmos.lib.seal.exceptions import SignerUnavailableError


def test_classify_signer_unavailable():
    code, retry = _classify_batch_error(SignerUnavailableError("no signer"))
    assert code == "signer_unavailable"
    assert retry == 30


def test_classify_dispute_not_found():
    code, retry = _classify_batch_error(Exception("dispute not found"))
    assert code == "dispute_not_found"
    assert retry is None


def test_classify_already_ruled():
    code, retry = _classify_batch_error(Exception("already ruled"))
    assert code == "already_ruled"
    assert retry is None


def test_classify_invalid_state():
    code, retry = _classify_batch_error(Exception("dispute in state CLOSED cannot be ruled"))
    assert code == "invalid_state"
    assert retry is None


def test_classify_unknown():
    code, retry = _classify_batch_error(Exception("something weird"))
    assert code == "unknown"
    assert retry is None


@pytest.mark.asyncio
async def test_batch_rule_not_found_carries_code():
    with patch("harmos.services.verdict_service.get_dispute",
               new=AsyncMock(return_value=None)):
        result = await batch_rule(db=AsyncMock(), tenant_id="T1",
                                  dispute_ids=["dsp_missing"])
    assert result["ruled_count"] == 0
    assert result["failed_count"] == 1
    entry = result["failed"][0]
    assert entry["error_code"] == "dispute_not_found"
    assert "retry_after_s" not in entry


@pytest.mark.asyncio
async def test_batch_rule_signer_unavailable_carries_retry():
    fake_dispute = object()
    with patch("harmos.services.verdict_service.get_dispute",
               new=AsyncMock(return_value=fake_dispute)):
        with patch("harmos.services.verdict_service.rule_dispute",
                   new=AsyncMock(side_effect=SignerUnavailableError("no signer"))):
            result = await batch_rule(db=AsyncMock(), tenant_id="T1",
                                      dispute_ids=["dsp_1"])
    entry = result["failed"][0]
    assert entry["error_code"] == "signer_unavailable"
    assert entry["retry_after_s"] == 30


@pytest.mark.asyncio
async def test_batch_rule_overflow_reported():
    with patch("harmos.services.verdict_service.get_dispute",
               new=AsyncMock(return_value=None)):
        ids = [f"dsp_{i}" for i in range(55)]
        result = await batch_rule(db=AsyncMock(), tenant_id="T1",
                                  dispute_ids=ids)
    assert result["failed_count"] == 55
    assert len(result["over_batch_cap"]) == 5
    overflow = [f for f in result["failed"] if f["error_code"] == "over_batch_cap"]
    assert len(overflow) == 5
