"""ASK consensus panel (ledger D158 §2): independent legs, judged, quantity-guarded.

Model calls are replaced by fakes here; the live run against real local models
is recorded in the ledger entry with raw output.
"""
from __future__ import annotations

import asyncio

import pytest

from harmos.services import ask_pipeline as P
from harmos.services.ask_pipeline import GeneratedAnswer


def _answer(text: str, model: str) -> GeneratedAnswer:
    return GeneratedAnswer(text=text, model=model, provider="test")


@pytest.mark.parametrize("a, b, expected", [
    ("The limit is 4000 mg.", "Take no more than 4 grams a day.", "MATCH"),
    ("The limit is 4000 mg.", "The limit is 8,000 milligrams.", "CONFLICT"),
    ("Use 5 ml.", "Use 0.005 l.", "MATCH"),
    ("It is 40%.", "It is 41%.", "CONFLICT"),
    ("Founded in 1998 with 12 staff.", "Founded in 2001.", None),   # unit-less numbers are not compared
    ("Between 2 g and 4 g.", "Up to 3 g.", "MISMATCH"),
])
def test_quantity_ruling(a: str, b: str, expected) -> None:
    assert P._quantity_ruling(a, b) == expected


def _run(coro):
    return asyncio.run(coro)


def test_quantity_conflict_outranks_a_judge_that_says_agree(monkeypatch) -> None:
    async def judge_agrees(question, first, second):
        return "AGREE"
    monkeypatch.setattr(P, "_judge_pair", judge_agrees)
    verdict, detail = _run(P.adjudicate("dose?", ["4000 mg per day.", "8000 mg per day."]))
    assert verdict == "conflict"
    assert detail["rulings"] == ["AGREE"] and detail["after_quantity_guard"] == ["CONFLICT"]


def test_all_agree_after_guard_is_agree(monkeypatch) -> None:
    async def judge_agrees(question, first, second):
        return "AGREE"
    monkeypatch.setattr(P, "_judge_pair", judge_agrees)
    verdict, _ = _run(P.adjudicate("dose?", ["4000 mg.", "4 grams.", "4,000 milligrams."]))
    assert verdict == "agree"


def test_a_judge_conflict_is_conflict(monkeypatch) -> None:
    async def judge_conflicts(question, first, second):
        return "CONFLICT"
    monkeypatch.setattr(P, "_judge_pair", judge_conflicts)
    verdict, _ = _run(P.adjudicate("is it safe?", ["Yes.", "No."]))
    assert verdict == "conflict"


def _configure(monkeypatch, models: str, judge: str = "") -> None:
    monkeypatch.setattr(P.settings, "HARMOS_CONSENSUS_BASE", "http://panel.test/v1")
    monkeypatch.setattr(P.settings, "HARMOS_CONSENSUS_MODELS", models)
    monkeypatch.setattr(P.settings, "HARMOS_CONSENSUS_JUDGE_MODEL", judge)


def test_panel_skips_the_primary_model_and_compares_independent_answers(monkeypatch) -> None:
    _configure(monkeypatch, "model-b, model-a, model-b")
    calls = []

    async def leg(question, model):
        calls.append(model)
        return _answer("The limit is 4000 mg per day.", model)
    monkeypatch.setattr(P, "_generate_panel_leg", leg)
    consensus, detail, used = _run(P.gather_consensus("dose?", _answer("The limit is 4000 mg per day.", "model-a"), "high"))
    assert calls == ["model-b"], "the primary's own model and duplicates are not independent legs"
    assert used == ["model-a", "model-b"] and detail["models_compared"] == 2
    assert consensus == "agree"


def test_low_risk_asks_do_not_pay_for_a_panel(monkeypatch) -> None:
    _configure(monkeypatch, "model-b")

    async def leg(question, model):
        raise AssertionError("no leg may run on a low-risk ask")
    monkeypatch.setattr(P, "_generate_panel_leg", leg)
    consensus, detail, used = _run(P.gather_consensus("hi", _answer("hello", "model-a"), "low"))
    assert (consensus, detail, used) == ("", {}, ["model-a"])


def test_a_failed_leg_is_recorded_not_faked(monkeypatch) -> None:
    _configure(monkeypatch, "model-b")

    async def leg(question, model):
        raise RuntimeError("upstream down")
    monkeypatch.setattr(P, "_generate_panel_leg", leg)
    consensus, detail, used = _run(P.gather_consensus("dose?", _answer("4000 mg", "model-a"), "high"))
    assert consensus == "" and used == ["model-a"]
    assert "model-b" in detail["leg_errors"]


def test_judge_from_a_leg_family_is_not_used(monkeypatch) -> None:
    _configure(monkeypatch, "model-b", judge="model-b")

    async def leg(question, model):
        return _answer("4000 mg", model)

    async def judge(*_a):
        raise AssertionError("a judge that answered as a leg is not independent")
    monkeypatch.setattr(P, "_generate_panel_leg", leg)
    monkeypatch.setattr(P, "_judge_pair", judge)
    consensus, detail, _ = _run(P.gather_consensus("dose?", _answer("4000 mg", "model-a"), "high"))
    assert detail.get("method") == "token_overlap"
