# -*- coding: utf-8 -*-
"""bazar_synod — the ward chamber.

Doctrine under test: the chamber must never fabricate a ruling. Every
failure mode is an abstention on the record, quorum shortfall and
buyer/seller deadlock are fog (SynodNotWiredError), and the parser
absorbs whatever a local model emits without crashing the jury.
"""
from __future__ import annotations

import json
import logging
import types

import httpx
import pytest

from harmos.services import bazar_synod as synod_mod
from harmos.services.bazar_court import SynodNotWiredError
from harmos.services.bazar_synod import (
    BASE_TEMPERATURE,
    DEFAULT_KEEP_ALIVE,
    DEFAULT_MAX_TOKENS,
    DEFAULT_OLLAMA_BASE,
    DEFAULT_QUORUM,
    DEFAULT_ROSTER,
    DEFAULT_WARD_TIMEOUT_S,
    MAX_CITES_PER_VOTE,
    MAX_CONFIDENCE,
    MAX_RATIONALE_CHARS,
    MIN_CONFIDENCE,
    OUTCOME_BUYER,
    OUTCOME_CANCEL,
    OUTCOME_SELLER,
    STATS_RING,
    TEMPERATURE_JITTER,
    VOTE_ABSTAIN,
    WARD_COUNT,
    BazarSynod,
    SynodStats,
    WardCallResult,
    WardSpec,
    WardStats,
    _clip,
    _env,
    _env_float,
    _env_int,
    _model_available,
    _synod_not_wired,
    _valid_cites,
    bazar_synod,
    build_case_file,
    build_system_prompt,
    canonical_json,
    keep_alive,
    max_tokens,
    normalize_vote,
    ollama_base,
    parse_vote,
    probe_uplink,
    quorum_size,
    render_case_prompt,
    roster,
    seeded_temperature,
    sha512_hex,
    synod_enabled,
    synod_health,
    synod_stats,
    ward_timeout_s,
)

ENV_KEYS = (
    "OLLAMA_BASE", "BAZAR_SYNOD_ENABLED", "BAZAR_SYNOD_MODEL",
    "BAZAR_SYNOD_WARDS", "BAZAR_SYNOD_QUORUM",
    "BAZAR_SYNOD_WARD_TIMEOUT_S", "BAZAR_SYNOD_MAX_TOKENS",
    "BAZAR_SYNOD_KEEP_ALIVE",
)

LEAF_A = "a" * 64
LEAF_B = "b" * 64


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def _reset_stats() -> None:
    synod_stats.wards.clear()
    synod_stats.deliberations = 0
    synod_stats.quorums = 0
    synod_stats.deadlocks = 0
    synod_stats.no_quorum = 0
    synod_stats.disabled_refusals = 0
    synod_stats.last_deliberation_at = None
    synod_stats.last_transcript_hash = None


@pytest.fixture(autouse=True)
def _fresh_stats():
    """synod_stats is a process-wide singleton and OTHER modules touch it
    (realm renders synod_health, court drives deliberate), so a snapshot
    restore is not enough — by the time this fixture runs the baseline may
    already be dirty. Reset to zero instead."""
    _reset_stats()
    yield
    _reset_stats()


def _dispute(**kw):
    base = {"dispute_id": "dsp_1", "reason": "not_as_described",
            "statement": "the item arrived wrong", "bond_amount": 25.0}
    base.update(kw)
    return types.SimpleNamespace(**base)


def _evidence():
    return [
        {"leaf_hash": LEAF_A, "seq": 1, "kind": "event",
         "event_type": "payment_sealed", "actor_kind": "engine", "ts": 1},
        {"leaf_hash": LEAF_B, "seq": 2, "kind": "event",
         "event_type": "delivered", "actor_kind": "herald", "ts": 2},
    ]


def _v(vote, conf=0.8, cites=None, rationale="because"):
    return json.dumps({"vote": vote, "confidence": conf,
                       "cites": cites if cites is not None else [],
                       "rationale": rationale})


def _script(monkeypatch, results):
    """Install a scripted _call_model. `results` is a queue of
    (text, status, latency_ms). Returns the call log."""
    queue = list(results)
    log = []

    async def fake(spec, system_prompt, user_prompt, temperature):
        log.append({"seat": spec.seat, "model": spec.model,
                    "temperature": temperature,
                    "system": system_prompt, "user": user_prompt})
        return queue.pop(0)

    monkeypatch.setattr(synod_mod, "_call_model", fake)
    return log


def _eight(vote=OUTCOME_BUYER, conf=0.8, cites=None):
    return [(_v(vote, conf, cites), "sealed", 10)] * 8


# ══════════════════════════════════════════════════════════════════
class TestEnvKnobs:
    def test_defaults(self):
        assert ollama_base() == DEFAULT_OLLAMA_BASE
        assert quorum_size() == DEFAULT_QUORUM
        assert ward_timeout_s() == DEFAULT_WARD_TIMEOUT_S
        assert max_tokens() == DEFAULT_MAX_TOKENS
        assert keep_alive() == DEFAULT_KEEP_ALIVE

    def test_ollama_base_strips_trailing_slash(self, monkeypatch):
        monkeypatch.setenv("OLLAMA_BASE", "http://box:11434///")
        assert ollama_base() == "http://box:11434"

    def test_quorum_clamped_low(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_QUORUM", "0")
        assert quorum_size() == 1

    def test_quorum_clamped_high(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_QUORUM", "99")
        assert quorum_size() == WARD_COUNT

    def test_timeout_floor(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_WARD_TIMEOUT_S", "1")
        assert ward_timeout_s() == 10.0

    def test_max_tokens_floor(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_MAX_TOKENS", "4")
        assert max_tokens() == 128

    def test_env_float_bad_value_falls_back(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_WARD_TIMEOUT_S", "soon")
        assert ward_timeout_s() == DEFAULT_WARD_TIMEOUT_S

    def test_env_int_truncates_float(self):
        assert _env_int("NOPE_MISSING", 7) == 7
        assert _env_float("NOPE_MISSING", 2.5) == 2.5

    def test_env_blank_returns_default(self, monkeypatch):
        monkeypatch.setenv("OLLAMA_BASE", "   ")
        assert _env("OLLAMA_BASE", "fallback") == "fallback"

    def test_enabled_default_true(self):
        assert synod_enabled() is True

    @pytest.mark.parametrize("value", ["false", "FALSE", "0", "off", "no"])
    def test_disable_spellings(self, monkeypatch, value):
        monkeypatch.setenv("BAZAR_SYNOD_ENABLED", value)
        assert synod_enabled() is False

    def test_other_values_stay_enabled(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_ENABLED", "yes")
        assert synod_enabled() is True


# ══════════════════════════════════════════════════════════════════
class TestRoster:
    def test_default_chamber_is_eight_unique_seats(self):
        seats = roster()
        assert len(seats) == WARD_COUNT
        assert [s.seat for s in seats] == list(range(1, WARD_COUNT + 1))

    def test_every_seat_has_persona_and_focus(self):
        for spec in roster():
            assert spec.persona and spec.focus and spec.name

    def test_returns_tuple(self):
        assert isinstance(roster(), tuple)

    def test_model_pin_hits_every_seat(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_MODEL", "pinned:latest")
        seats = roster()
        assert {s.model for s in seats} == {"pinned:latest"}
        assert seats[0].persona == DEFAULT_ROSTER[0].persona

    def test_roster_override_replaces_model_only(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_WARDS", json.dumps(
            [{"seat": 2, "model": "custom:7b", "name": "Custom"}])
        )
        spec = roster()[1]
        assert spec.model == "custom:7b"
        assert spec.name == "Custom"
        assert spec.persona == DEFAULT_ROSTER[1].persona

    def test_override_without_model_is_ignored(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_WARDS",
                           json.dumps([{"seat": 3, "name": "Nope"}]))
        assert roster()[2].model == DEFAULT_ROSTER[2].model

    def test_unknown_seat_ignored(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_WARDS",
                           json.dumps([{"seat": 99, "model": "x:1"}]))
        assert roster()[0].model == DEFAULT_ROSTER[0].model

    def test_bad_json_falls_back_and_warns(self, monkeypatch, caplog):
        monkeypatch.setenv("BAZAR_SYNOD_WARDS", "{not json")
        with caplog.at_level(logging.WARNING, logger="harmos.bazar.synod"):
            seats = roster()
        assert len(seats) == WARD_COUNT
        assert "BAZAR_SYNOD_WARDS ignored" in caplog.text

    def test_non_dict_entries_skipped(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_WARDS",
                           json.dumps(["junk", {"seat": 1, "model": "ok:1"}]))
        assert roster()[0].model == "ok:1"

    def test_name_and_model_clipped(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_WARDS", json.dumps(
            [{"seat": 1, "model": "m" * 300, "name": "n" * 300}]))
        spec = roster()[0]
        assert len(spec.model) == 128
        assert len(spec.name) == 64

    def test_persona_never_overridable(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_WARDS", json.dumps(
            [{"seat": 1, "model": "x:1", "persona": "hijack",
              "focus": "hijack"}]))
        spec = roster()[0]
        assert spec.persona == DEFAULT_ROSTER[0].persona
        assert spec.focus == DEFAULT_ROSTER[0].focus


# ══════════════════════════════════════════════════════════════════
class TestCaseFile:
    def test_shape(self):
        cf = build_case_file(_dispute(), _evidence(), "seed123")
        assert set(cf) == {"case", "manifest", "seed_prefix"}
        assert cf["case"]["tier_reached"] == "synod"

    def test_leaf_truncated_to_sixteen(self):
        cf = build_case_file(_dispute(), _evidence(), "s")
        assert cf["manifest"][0]["leaf"] == LEAF_A[:16]

    def test_manifest_capped_at_sixty_four(self):
        rows = [{"leaf_hash": f"{i:064x}", "seq": i, "kind": "event",
                 "event_type": "e", "actor_kind": "herald", "ts": i}
                for i in range(100)]
        assert len(build_case_file(_dispute(), rows, "s")["manifest"]) == 64

    def test_engine_actor_is_named_engine(self):
        cf = build_case_file(_dispute(), _evidence(), "s")
        assert cf["manifest"][0]["actor"] == "the engine"
        assert cf["manifest"][1]["actor"] == "a party"

    def test_statement_and_reason_clipped(self):
        cf = build_case_file(_dispute(statement="s" * 5000,
                                      reason="r" * 500), [], "s")
        assert len(cf["case"]["statement"]) == 1200
        assert len(cf["case"]["reason"]) == 64

    def test_bond_none_becomes_zero(self):
        cf = build_case_file(_dispute(bond_amount=None), [], "s")
        assert cf["case"]["bond_usd"] == 0.0

    def test_seed_prefix_is_twelve(self):
        assert build_case_file(_dispute(), [], "s" * 40)["seed_prefix"] == "s" * 12

    def test_bare_object_tolerated(self):
        cf = build_case_file(types.SimpleNamespace(), [], "s")
        assert cf["case"]["reason"] == ""
        assert cf["case"]["bond_usd"] == 0.0

    def test_empty_evidence_is_empty_manifest(self):
        assert build_case_file(_dispute(), None, "s")["manifest"] == []

    def test_manifest_row_defaults(self):
        cf = build_case_file(_dispute(), [{}], "s")
        assert cf["manifest"][0]["kind"] == "event"
        assert cf["manifest"][0]["event"] == ""
        assert cf["manifest"][0]["leaf"] == ""


# ══════════════════════════════════════════════════════════════════
class TestRenderCasePrompt:
    def _prompt(self, **kw):
        return render_case_prompt(build_case_file(_dispute(**kw),
                                                  _evidence(), "s"))

    def test_carries_reason_and_statement(self):
        p = self._prompt()
        assert "not_as_described" in p
        assert "the item arrived wrong" in p

    def test_missing_statement_placeholder(self):
        assert "(no statement given)" in self._prompt(statement="")

    def test_empty_manifest_noted(self):
        p = render_case_prompt(build_case_file(_dispute(), [], "s"))
        assert "the manifest is empty" in p

    def test_leaf_prefixes_rendered(self):
        assert LEAF_A[:16] in self._prompt()

    def test_all_four_votes_described(self):
        p = self._prompt()
        for vote in (OUTCOME_BUYER, OUTCOME_SELLER, OUTCOME_CANCEL,
                     VOTE_ABSTAIN):
            assert vote in p

    def test_role_note_present(self):
        assert "not the dispute's opener" in self._prompt()

    def test_schema_instruction_present(self):
        assert "ONLY this JSON object" in self._prompt()

    def test_no_identity_leak(self):
        p = self._prompt()
        assert "HLD-" not in p
        assert "herald_id" not in p


# ══════════════════════════════════════════════════════════════════
class TestSystemPrompt:
    def test_persona_and_focus_lead(self):
        spec = DEFAULT_ROSTER[2]
        p = build_system_prompt(spec)
        assert p.startswith(spec.persona)
        assert spec.focus in p

    def test_five_chamber_rules(self):
        p = build_system_prompt(DEFAULT_ROSTER[0])
        for n in range(1, 6):
            assert f"{n}. " in p

    def test_schema_included(self):
        assert "buyer_favored|seller_favored" in build_system_prompt(
            DEFAULT_ROSTER[0])

    def test_reputation_blindness_stated(self):
        assert "reputations" in build_system_prompt(DEFAULT_ROSTER[0])

    def test_seats_differ(self):
        assert build_system_prompt(DEFAULT_ROSTER[0]) != build_system_prompt(
            DEFAULT_ROSTER[1])


# ══════════════════════════════════════════════════════════════════
class TestNormalizeVote:
    @pytest.mark.parametrize("raw,expected", [
        ("buyer", OUTCOME_BUYER), ("buyer_favored", OUTCOME_BUYER),
        ("buyer_favoured", OUTCOME_BUYER), ("favor_buyer", OUTCOME_BUYER),
        ("seller", OUTCOME_SELLER), ("seller_favored", OUTCOME_SELLER),
        ("favour_seller", OUTCOME_SELLER), ("respondent_favored",
                                           OUTCOME_SELLER),
        ("cancel", OUTCOME_CANCEL), ("cancelled", OUTCOME_CANCEL),
        ("split", OUTCOME_CANCEL), ("neither", OUTCOME_CANCEL),
        ("staged", OUTCOME_CANCEL), ("abstain", VOTE_ABSTAIN),
        ("abstention", VOTE_ABSTAIN), ("undecided", VOTE_ABSTAIN),
    ])
    def test_aliases(self, raw, expected):
        assert normalize_vote(raw) == expected

    def test_case_and_punctuation(self):
        assert normalize_vote("BUYER FAVORED!") == OUTCOME_BUYER

    def test_substring_carries_vote(self):
        assert normalize_vote("buyer_advocate_reading") == OUTCOME_BUYER

    def test_none_is_none(self):
        assert normalize_vote(None) is None

    def test_blank_is_none(self):
        assert normalize_vote("   ") is None

    def test_garbage_is_none(self):
        assert normalize_vote("banana") is None

    def test_opener_alias_is_buyer(self):
        assert normalize_vote("opener_favored") == OUTCOME_BUYER

    def test_first_alias_wins_on_compound(self):
        # document the ordering quirk: a text naming both parties
        # resolves to whichever alias is matched first (buyer).
        assert normalize_vote("buyer_seller_split") == OUTCOME_BUYER


# ══════════════════════════════════════════════════════════════════
class TestValidCites:
    KNOWN = {LEAF_A[:16], LEAF_B[:16]}

    def test_known_prefix_kept(self):
        assert _valid_cites([LEAF_A[:16]], self.KNOWN) == [LEAF_A[:16]]

    def test_uppercase_lowered(self):
        assert _valid_cites([LEAF_A[:16].upper()], self.KNOWN) == [
            LEAF_A[:16]]

    def test_longer_cite_accepted(self):
        assert _valid_cites([LEAF_A], self.KNOWN) == [LEAF_A[:16]]

    def test_shorter_cite_accepted(self):
        assert _valid_cites([LEAF_A[:4]], self.KNOWN) == [LEAF_A[:16]]

    def test_invented_hash_dropped(self):
        assert _valid_cites(["f" * 16], self.KNOWN) == []

    def test_non_hex_dropped(self):
        assert _valid_cites(["leaf_one"], self.KNOWN) == []

    def test_non_list_is_empty(self):
        assert _valid_cites("nope", self.KNOWN) == []
        assert _valid_cites(None, self.KNOWN) == []

    def test_capped(self):
        cites = [LEAF_A[:16]] * 20
        assert len(_valid_cites(cites, self.KNOWN)) == MAX_CITES_PER_VOTE

    def test_empty_known_set(self):
        assert _valid_cites([LEAF_A[:16]], set()) == []


# ══════════════════════════════════════════════════════════════════
class TestParseVote:
    KNOWN = {LEAF_A[:16]}

    def test_clean_json(self):
        ballot, note = parse_vote(_v(OUTCOME_BUYER, 0.7, [LEAF_A[:16]]),
                                  self.KNOWN)
        assert note == ""
        assert ballot["vote"] == OUTCOME_BUYER
        assert ballot["confidence"] == 0.7
        assert ballot["cites"] == [LEAF_A[:16]]

    def test_fenced_json_stripped(self):
        ballot, note = parse_vote("```json\n" + _v(OUTCOME_SELLER) + "\n```",
                                  self.KNOWN)
        assert note == "" and ballot["vote"] == OUTCOME_SELLER

    def test_prose_around_json_tolerated(self):
        ballot, note = parse_vote("Here you go: " + _v(OUTCOME_CANCEL),
                                  self.KNOWN)
        assert note == "" and ballot["vote"] == OUTCOME_CANCEL

    def test_no_json_spoils(self):
        ballot, note = parse_vote("the buyer wins", self.KNOWN)
        assert note == "no_json"
        assert ballot["vote"] == VOTE_ABSTAIN
        assert ballot["confidence"] == 0.0

    def test_empty_text_spoils(self):
        _, note = parse_vote("", self.KNOWN)
        assert note == "no_json"

    def test_trailing_comma_repaired(self):
        raw = '{"vote": "buyer", "confidence": 0.5, "cites": [],}'
        ballot, note = parse_vote(raw, self.KNOWN)
        assert note == "" and ballot["vote"] == OUTCOME_BUYER

    def test_bad_json_spoils(self):
        ballot, note = parse_vote('{"vote": "buyer", oops}', self.KNOWN)
        assert note == "bad_json"
        assert ballot["vote"] == VOTE_ABSTAIN

    def test_two_objects_is_bad_json(self):
        _, note = parse_vote('{"a": 1} then {"vote": "buyer"}', self.KNOWN)
        assert note == "bad_json"

    def test_unknown_vote_spoiled_with_rationale(self):
        ballot, note = parse_vote(_v("banana", 0.9, [], "why not"),
                                  self.KNOWN)
        assert note == "spoiled_vote"
        assert ballot["vote"] == VOTE_ABSTAIN
        assert ballot["rationale"] == "why not"

    def test_confidence_above_one_clamped(self):
        ballot, _ = parse_vote(_v(OUTCOME_BUYER, 4.2), self.KNOWN)
        assert ballot["confidence"] == 1.0

    def test_confidence_below_zero_clamped(self):
        ballot, _ = parse_vote(_v(OUTCOME_BUYER, -3), self.KNOWN)
        assert ballot["confidence"] == 0.0

    def test_non_numeric_confidence_is_half(self):
        ballot, _ = parse_vote('{"vote": "buyer", "confidence": "high"}',
                               self.KNOWN)
        assert ballot["confidence"] == 0.5

    def test_abstain_forces_zero_confidence(self):
        ballot, _ = parse_vote(_v(VOTE_ABSTAIN, 0.9), self.KNOWN)
        assert ballot["confidence"] == 0.0

    def test_rationale_clipped(self):
        ballot, _ = parse_vote(_v(OUTCOME_BUYER, 0.5, [], "x" * 900),
                               self.KNOWN)
        assert len(ballot["rationale"]) == MAX_RATIONALE_CHARS

    def test_cites_filtered_through_manifest(self):
        ballot, _ = parse_vote(_v(OUTCOME_BUYER, 0.5, ["deadbeefdeadbeef"]),
                               self.KNOWN)
        assert ballot["cites"] == []


# ══════════════════════════════════════════════════════════════════
class TestSeededTemperature:
    def test_deterministic(self):
        assert seeded_temperature("s", "ward-1") == seeded_temperature(
            "s", "ward-1")

    def test_ward_changes_value(self):
        assert seeded_temperature("s", "ward-1") != seeded_temperature(
            "s", "ward-2")

    def test_seed_changes_value(self):
        assert seeded_temperature("s1", "ward-1") != seeded_temperature(
            "s2", "ward-1")

    def test_within_jitter_band(self):
        for seat in range(1, 9):
            t = seeded_temperature("seed", f"ward-{seat}")
            assert BASE_TEMPERATURE - TEMPERATURE_JITTER <= t <= \
                BASE_TEMPERATURE + TEMPERATURE_JITTER

    def test_three_decimals(self):
        assert round(seeded_temperature("s", "ward-5"), 3) == \
            seeded_temperature("s", "ward-5")


# ══════════════════════════════════════════════════════════════════
class TestHashingHelpers:
    def test_canonical_json_sorted(self):
        assert canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}'

    def test_canonical_json_tight(self):
        assert " " not in canonical_json({"a": [1, 2]})

    def test_canonical_json_default_str(self):
        assert "obj" in canonical_json({"a": object()}).lower() or \
            "object" in canonical_json({"a": object()})

    def test_sha512_is_128_hex(self):
        digest = sha512_hex(b"x")
        assert len(digest) == 128 and int(digest, 16) >= 0

    def test_clip_bounds_and_strips(self):
        assert _clip("  abc  ", 2) == "ab"
        assert _clip(None, 4) == ""
        assert _clip(12, 4) == "12"


# ══════════════════════════════════════════════════════════════════
class TestWardStats:
    def _r(self, status="sealed", vote=OUTCOME_BUYER, note="", lat=5):
        return WardCallResult(ward="ward-1", seat=1, model="m",
                              vote=vote, confidence=0.5, cites=[],
                              rationale="", latency_ms=lat,
                              status=status, note=note)

    def test_sealed_counts(self):
        st = WardStats()
        st.record(self._r())
        assert (st.calls, st.sealed, st.abstained) == (1, 1, 0)
        assert st.last_vote == OUTCOME_BUYER

    def test_sealed_abstain_counted(self):
        st = WardStats()
        st.record(self._r(vote=VOTE_ABSTAIN))
        assert (st.sealed, st.abstained) == (1, 1)

    def test_timeout_counted(self):
        st = WardStats()
        st.record(self._r(status="timeout", vote=VOTE_ABSTAIN))
        assert st.timeouts == 1

    @pytest.mark.parametrize("status", ["offline", "model_missing"])
    def test_offline_family_counted(self, status):
        st = WardStats()
        st.record(self._r(status=status, vote=VOTE_ABSTAIN))
        assert st.offline == 1

    @pytest.mark.parametrize("note", ["no_json", "bad_json", "spoiled_vote"])
    def test_spoiled_notes_counted(self, note):
        st = WardStats()
        st.record(self._r(status="spoiled", vote=VOTE_ABSTAIN, note=note))
        assert st.spoiled == 1

    def test_last_vote_cleared_on_failure(self):
        st = WardStats()
        st.record(self._r())
        st.record(self._r(status="timeout", vote=VOTE_ABSTAIN))
        assert st.last_vote is None

    def test_ring_buffer_capped(self):
        st = WardStats()
        for i in range(STATS_RING + 20):
            st.record(self._r(lat=i))
        assert len(st.latencies_ms) == STATS_RING
        assert st.latencies_ms[-1] == STATS_RING + 19

    def test_p50_none_when_empty(self):
        assert WardStats().p50_ms() is None

    def test_p50_median(self):
        st = WardStats()
        for lat in (10, 20, 30):
            st.record(self._r(lat=lat))
        assert st.p50_ms() == 20

    def test_label_never_called(self):
        assert WardStats().health_label() == "never_called"

    def test_label_sealed(self):
        st = WardStats()
        st.record(self._r())
        assert st.health_label() == "sealed"

    def test_label_degraded_on_timeout(self):
        st = WardStats()
        st.record(self._r(status="timeout", vote=VOTE_ABSTAIN))
        assert st.health_label() == "degraded"

    def test_label_degraded_on_spoiled(self):
        # docstring: "degraded: spoke but muddy (spoiled) or slow"
        st = WardStats()
        st.record(self._r(status="spoiled", vote=VOTE_ABSTAIN,
                          note="bad_json"))
        assert st.health_label() == "degraded"

    def test_label_offline(self):
        st = WardStats()
        st.record(self._r(status="offline", vote=VOTE_ABSTAIN))
        assert st.health_label() == "offline"


# ══════════════════════════════════════════════════════════════════
class TestSynodStats:
    def test_ward_memoized(self):
        st = SynodStats()
        assert st.ward("ward-1") is st.ward("ward-1")

    def test_distinct_wards_distinct(self):
        st = SynodStats()
        assert st.ward("ward-1") is not st.ward("ward-2")

    def test_counters_start_zero(self):
        st = SynodStats()
        assert (st.deliberations, st.quorums, st.deadlocks,
                st.no_quorum, st.disabled_refusals) == (0, 0, 0, 0, 0)

    def test_singleton_exists(self):
        assert isinstance(bazar_synod, BazarSynod)


# ══════════════════════════════════════════════════════════════════
class TestSynodNotWired:
    def test_returns_court_error_with_context(self):
        exc = _synod_not_wired("no jury", dispute_id="dsp_9", quorum=5)
        assert isinstance(exc, SynodNotWiredError)
        assert exc.code == "synod_not_wired"
        assert exc.context == {"dispute_id": "dsp_9", "quorum": 5}


# ══════════════════════════════════════════════════════════════════
class TestDeliberate:
    @pytest.mark.asyncio
    async def test_disabled_raises_without_convening(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_ENABLED", "false")
        log = _script(monkeypatch, [])
        with pytest.raises(SynodNotWiredError) as ei:
            await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert "BAZAR_SYNOD_ENABLED" in str(ei.value)
        assert synod_stats.disabled_refusals == 1
        assert synod_stats.deliberations == 0
        assert log == []

    @pytest.mark.asyncio
    async def test_unanimous_verdict(self, monkeypatch):
        _script(monkeypatch, _eight(OUTCOME_BUYER, 0.9, [LEAF_A[:16]]))
        verdict = await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert verdict["outcome"] == OUTCOME_BUYER
        assert len(verdict["ward_votes"]) == 8
        assert len(verdict["transcript_hash"]) == 128
        assert verdict["ward_votes"][0]["cites"] == [LEAF_A[:16]]

    @pytest.mark.asyncio
    async def test_hash_is_reproducible_for_same_input(self, monkeypatch):
        _script(monkeypatch, _eight())
        first = await bazar_synod.deliberate(_dispute(), _evidence(), "seed")
        _script(monkeypatch, _eight())
        second = await bazar_synod.deliberate(_dispute(), _evidence(), "seed")
        assert first["transcript_hash"] == second["transcript_hash"]

    @pytest.mark.asyncio
    async def test_hash_changes_with_seed(self, monkeypatch):
        _script(monkeypatch, _eight())
        first = await bazar_synod.deliberate(_dispute(), _evidence(), "aaa")
        _script(monkeypatch, _eight())
        second = await bazar_synod.deliberate(_dispute(), _evidence(), "bbb")
        assert first["transcript_hash"] != second["transcript_hash"]

    @pytest.mark.asyncio
    async def test_quorum_shortfall_is_fog(self, monkeypatch):
        _script(monkeypatch, [(_v(OUTCOME_BUYER), "sealed", 5)] * 4
                + [("", "timeout", 5)] * 4)
        with pytest.raises(SynodNotWiredError) as ei:
            await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert "quorum not reached" in str(ei.value)
        assert ei.value.context["decisive"] == 4
        assert synod_stats.no_quorum == 1
        assert synod_stats.quorums == 0

    @pytest.mark.asyncio
    async def test_abstentions_do_not_reach_quorum(self, monkeypatch):
        _script(monkeypatch, [(_v(VOTE_ABSTAIN), "sealed", 5)] * 8)
        with pytest.raises(SynodNotWiredError):
            await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert synod_stats.no_quorum == 1

    @pytest.mark.asyncio
    async def test_spoiled_ballots_do_not_reach_quorum(self, monkeypatch):
        _script(monkeypatch, [("garbage", "sealed", 5)] * 8)
        with pytest.raises(SynodNotWiredError):
            await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert synod_stats.no_quorum == 1

    @pytest.mark.asyncio
    async def test_party_deadlock_is_fog(self, monkeypatch):
        _script(monkeypatch, [(_v(OUTCOME_BUYER), "sealed", 5)] * 4
                + [(_v(OUTCOME_SELLER), "sealed", 5)] * 4)
        with pytest.raises(SynodNotWiredError) as ei:
            await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert "deadlocked" in str(ei.value)
        assert synod_stats.deadlocks == 1

    @pytest.mark.asyncio
    async def test_tie_including_cancel_rules_cancel(self, monkeypatch):
        _script(monkeypatch, [(_v(OUTCOME_BUYER), "sealed", 5)] * 4
                + [(_v(OUTCOME_CANCEL), "sealed", 5)] * 4)
        verdict = await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert verdict["outcome"] == OUTCOME_CANCEL
        assert synod_stats.deadlocks == 0

    @pytest.mark.asyncio
    async def test_plain_majority(self, monkeypatch):
        _script(monkeypatch, [(_v(OUTCOME_BUYER), "sealed", 5)] * 5
                + [(_v(OUTCOME_SELLER), "sealed", 5)] * 3)
        verdict = await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert verdict["outcome"] == OUTCOME_BUYER
        assert len(verdict["ward_votes"]) == 8

    @pytest.mark.asyncio
    async def test_ward_votes_exclude_abstentions(self, monkeypatch):
        _script(monkeypatch, [(_v(OUTCOME_SELLER), "sealed", 5)] * 5
                + [(_v(VOTE_ABSTAIN), "sealed", 5)] * 3)
        verdict = await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert len(verdict["ward_votes"]) == 5
        assert {v["vote"] for v in verdict["ward_votes"]} == {OUTCOME_SELLER}

    @pytest.mark.asyncio
    async def test_confidence_floor(self, monkeypatch):
        _script(monkeypatch, [(_v(OUTCOME_BUYER, 0.05), "sealed", 5)] * 3
                + [(_v(OUTCOME_SELLER, 0.05), "sealed", 5)] * 2
                + [(_v(VOTE_ABSTAIN), "sealed", 5)] * 3)
        verdict = await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert verdict["confidence"] == MIN_CONFIDENCE

    @pytest.mark.asyncio
    async def test_confidence_ceiling(self, monkeypatch):
        _script(monkeypatch, _eight(OUTCOME_BUYER, 1.0))
        verdict = await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert verdict["confidence"] == MAX_CONFIDENCE

    @pytest.mark.asyncio
    async def test_confidence_scales_with_agreement(self, monkeypatch):
        _script(monkeypatch, [(_v(OUTCOME_BUYER, 0.8), "sealed", 5)] * 5
                + [(_v(OUTCOME_SELLER, 0.8), "sealed", 5)] * 3)
        verdict = await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert verdict["confidence"] == pytest.approx(0.625 * 0.8, abs=1e-3)

    @pytest.mark.asyncio
    async def test_counters_advance_on_success(self, monkeypatch):
        _script(monkeypatch, _eight())
        await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert synod_stats.deliberations == 1
        assert synod_stats.quorums == 1
        assert synod_stats.last_deliberation_at is not None
        assert synod_stats.last_transcript_hash is not None

    @pytest.mark.asyncio
    async def test_per_ward_stats_recorded(self, monkeypatch):
        _script(monkeypatch, _eight())
        await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert synod_stats.ward("ward-1").calls == 1
        assert synod_stats.ward("ward-8").sealed == 1

    @pytest.mark.asyncio
    async def test_quorum_env_honoured(self, monkeypatch):
        monkeypatch.setenv("BAZAR_SYNOD_QUORUM", "3")
        _script(monkeypatch, [(_v(OUTCOME_BUYER), "sealed", 5)] * 3
                + [("", "timeout", 5)] * 5)
        verdict = await bazar_synod.deliberate(_dispute(), _evidence(), "s")
        assert verdict["outcome"] == OUTCOME_BUYER


# ══════════════════════════════════════════════════════════════════
class TestSeatWard:
    async def _seat(self, monkeypatch, result):
        _script(monkeypatch, [result])
        return await bazar_synod._seat_ward(
            DEFAULT_ROSTER[0], "prompt", "seed", {LEAF_A[:16]})

    @pytest.mark.asyncio
    async def test_sealed_ballot(self, monkeypatch):
        r = await self._seat(monkeypatch, (_v(OUTCOME_BUYER, 0.7), "sealed", 9))
        assert r.status == "sealed" and r.vote == OUTCOME_BUYER
        assert r.latency_ms == 9

    @pytest.mark.asyncio
    async def test_model_missing_is_abstained(self, monkeypatch):
        r = await self._seat(monkeypatch, (None, "model_missing", 4))
        assert r.status == "abstained"
        assert r.note == "chair empty: model_missing"
        assert r.vote == VOTE_ABSTAIN

    @pytest.mark.asyncio
    async def test_timeout_status_kept(self, monkeypatch):
        r = await self._seat(monkeypatch, (None, "timeout", 120000))
        assert r.status == "timeout"
        assert r.vote == VOTE_ABSTAIN

    @pytest.mark.asyncio
    async def test_offline_status_kept(self, monkeypatch):
        r = await self._seat(monkeypatch, (None, "offline", 3))
        assert r.status == "offline"

    @pytest.mark.asyncio
    async def test_empty_text_abstains(self, monkeypatch):
        r = await self._seat(monkeypatch, (None, "empty", 3))
        assert r.vote == VOTE_ABSTAIN and r.status == "empty"

    @pytest.mark.asyncio
    async def test_spoiled_output_marked(self, monkeypatch):
        r = await self._seat(monkeypatch, ("no json here", "sealed", 3))
        assert r.status == "spoiled"
        assert r.note == "no_json"
        assert r.raw_chars == len("no json here")

    @pytest.mark.asyncio
    async def test_abstain_vote_gets_reason(self, monkeypatch):
        r = await self._seat(
            monkeypatch, (_v(VOTE_ABSTAIN, 0.0, [], ""), "sealed", 3))
        assert r.note == "declined by judgment"

    @pytest.mark.asyncio
    async def test_abstain_vote_rationale_wins(self, monkeypatch):
        r = await self._seat(
            monkeypatch, (_v(VOTE_ABSTAIN, 0, [], "no proof"), "sealed", 3))
        assert r.note == "no proof"

    @pytest.mark.asyncio
    async def test_temperature_is_seeded_per_ward(self, monkeypatch):
        log = _script(monkeypatch, [(_v(OUTCOME_BUYER), "sealed", 3)])
        await bazar_synod._seat_ward(DEFAULT_ROSTER[2], "p", "seed", set())
        assert log[0]["temperature"] == seeded_temperature("seed", "ward-3")

    @pytest.mark.asyncio
    async def test_cites_filtered_against_manifest(self, monkeypatch):
        r = await self._seat(
            monkeypatch, (_v(OUTCOME_BUYER, 0.5, [LEAF_A[:16], "f" * 16]),
                          "sealed", 3))
        assert r.cites == [LEAF_A[:16]]


# ══════════════════════════════════════════════════════════════════
class _Resp:
    def __init__(self, status_code=200, payload=None, json_exc=False):
        self.status_code = status_code
        self._payload = payload
        self._json_exc = json_exc

    def json(self):
        if self._json_exc:
            raise ValueError("not json")
        return self._payload


class _Client:
    def __init__(self, resp=None, exc=None):
        self._resp = resp
        self._exc = exc
        self.posted = None
        self.url = None
        self.kwargs = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, url, json=None):
        self.url, self.posted = url, json
        if self._exc:
            raise self._exc
        return self._resp

    async def get(self, url):
        self.url = url
        if self._exc:
            raise self._exc
        return self._resp


def _install_client(monkeypatch, **kw):
    client = _Client(**kw)
    captured = {}

    def factory(**kwargs):
        captured.update(kwargs)
        return client

    monkeypatch.setattr(httpx, "AsyncClient", factory)
    client.kwargs = captured
    return client


class TestCallModel:
    async def _call(self, monkeypatch, **kw):
        _install_client(monkeypatch, **kw)
        return await synod_mod._call_model(
            DEFAULT_ROSTER[0], "sys", "user", 0.21)

    @pytest.mark.asyncio
    async def test_success(self, monkeypatch):
        text, status, _ = await self._call(
            monkeypatch, resp=_Resp(payload={"response": '{"vote":"buyer"}'}))
        assert status == "sealed" and '"buyer"' in text

    @pytest.mark.asyncio
    async def test_404_is_model_missing(self, monkeypatch):
        _, status, _ = await self._call(monkeypatch, resp=_Resp(404))
        assert status == "model_missing"

    @pytest.mark.asyncio
    async def test_other_http_is_coded(self, monkeypatch):
        _, status, _ = await self._call(monkeypatch, resp=_Resp(503))
        assert status == "http_503"

    @pytest.mark.asyncio
    async def test_bad_json(self, monkeypatch):
        _, status, _ = await self._call(
            monkeypatch, resp=_Resp(payload=None, json_exc=True))
        assert status == "bad_response"

    @pytest.mark.asyncio
    async def test_empty_response(self, monkeypatch):
        _, status, _ = await self._call(
            monkeypatch, resp=_Resp(payload={"response": "   "}))
        assert status == "empty"

    @pytest.mark.asyncio
    async def test_timeout(self, monkeypatch):
        _, status, _ = await self._call(
            monkeypatch, exc=httpx.TimeoutException("slow"))
        assert status == "timeout"

    @pytest.mark.asyncio
    async def test_connect_error_is_offline(self, monkeypatch):
        _, status, _ = await self._call(
            monkeypatch, exc=httpx.ConnectError("down"))
        assert status == "offline"

    @pytest.mark.asyncio
    async def test_unexpected_error_coded(self, monkeypatch):
        _, status, _ = await self._call(
            monkeypatch, exc=RuntimeError("boom"))
        assert status == "error:RuntimeError"

    @pytest.mark.asyncio
    async def test_payload_shape(self, monkeypatch):
        client = _install_client(
            monkeypatch, resp=_Resp(payload={"response": "x"}))
        await synod_mod._call_model(DEFAULT_ROSTER[0], "sys", "user", 0.21)
        assert client.posted["model"] == DEFAULT_ROSTER[0].model
        assert client.posted["system"] == "sys"
        assert client.posted["prompt"] == "user"
        assert client.posted["stream"] is False
        assert client.posted["keep_alive"] == keep_alive()
        assert client.posted["options"]["temperature"] == 0.21
        assert client.posted["options"]["num_predict"] == max_tokens()

    @pytest.mark.asyncio
    async def test_url_uses_ollama_base(self, monkeypatch):
        monkeypatch.setenv("OLLAMA_BASE", "http://box:9999")
        client = _install_client(monkeypatch,
                                 resp=_Resp(payload={"response": "x"}))
        await synod_mod._call_model(DEFAULT_ROSTER[0], "s", "u", 0.2)
        assert client.url == "http://box:9999/api/generate"


# ══════════════════════════════════════════════════════════════════
class TestProbeUplink:
    @pytest.mark.asyncio
    async def test_sealed_lists_models(self, monkeypatch):
        _install_client(monkeypatch, resp=_Resp(
            payload={"models": [{"name": "aegis:latest"}, {"name": "noorix"}]}))
        out = await probe_uplink()
        assert out["status"] == "sealed"
        assert out["models"] == ["aegis:latest", "noorix"]
        assert isinstance(out["latency_ms"], int)

    @pytest.mark.asyncio
    async def test_non_200_is_degraded(self, monkeypatch):
        _install_client(monkeypatch, resp=_Resp(500))
        out = await probe_uplink()
        assert out["status"] == "degraded" and out["models"] == []

    @pytest.mark.asyncio
    async def test_exception_is_offline(self, monkeypatch):
        _install_client(monkeypatch, exc=httpx.ConnectError("down"))
        out = await probe_uplink()
        assert out["status"] == "offline"
        assert out["latency_ms"] is None

    @pytest.mark.asyncio
    async def test_non_dict_models_filtered(self, monkeypatch):
        _install_client(monkeypatch, resp=_Resp(
            payload={"models": ["junk", {"name": "ok:1"}, {}]}))
        assert (await probe_uplink())["models"] == ["ok:1"]

    @pytest.mark.asyncio
    async def test_missing_models_key(self, monkeypatch):
        _install_client(monkeypatch, resp=_Resp(payload={}))
        assert (await probe_uplink())["models"] == []


# ══════════════════════════════════════════════════════════════════
class TestModelAvailable:
    def test_exact_match(self):
        assert _model_available("aegis", ["aegis"]) is True

    def test_tag_ignored(self):
        assert _model_available("aegis:latest", ["aegis:7b"]) is True

    def test_case_insensitive(self):
        assert _model_available("AEGIS", ["aegis:latest"]) is True

    def test_absent(self):
        assert _model_available("noorix", ["aegis:latest"]) is False

    def test_empty_pulled(self):
        assert _model_available("noorix", []) is False


# ══════════════════════════════════════════════════════════════════
class TestSynodHealth:
    def _probe(self, monkeypatch, models=None, status="sealed"):
        async def fake(timeout_s=3.0):
            return {"status": status, "models": models or [],
                    "latency_ms": 4}
        monkeypatch.setattr(synod_mod, "probe_uplink", fake)

    @pytest.mark.asyncio
    async def test_one_card_per_seat(self, monkeypatch):
        self._probe(monkeypatch)
        out = await synod_health()
        assert len(out["wards"]) == WARD_COUNT
        assert out["chamber_size"] == WARD_COUNT

    @pytest.mark.asyncio
    async def test_card_keys(self, monkeypatch):
        self._probe(monkeypatch)
        card = (await synod_health())["wards"][0]
        assert set(card) == {"ward", "name", "specialty", "model",
                             "model_available", "status", "p50_ms", "calls",
                             "sealed_ballots", "last_vote", "last_call_at"}

    @pytest.mark.asyncio
    async def test_enabled_reflects_env(self, monkeypatch):
        self._probe(monkeypatch)
        monkeypatch.setenv("BAZAR_SYNOD_ENABLED", "false")
        assert (await synod_health())["enabled"] is False

    @pytest.mark.asyncio
    async def test_quorum_reported(self, monkeypatch):
        self._probe(monkeypatch)
        assert (await synod_health())["quorum_required"] == DEFAULT_QUORUM

    @pytest.mark.asyncio
    async def test_fog_rate_zero_without_deliberations(self, monkeypatch):
        self._probe(monkeypatch)
        assert (await synod_health())["fog_rate_pct"] == 0.0

    @pytest.mark.asyncio
    async def test_fog_rate_computed(self, monkeypatch):
        self._probe(monkeypatch)
        synod_stats.deliberations = 4
        synod_stats.no_quorum = 1
        assert (await synod_health())["fog_rate_pct"] == 25.0

    @pytest.mark.asyncio
    async def test_transcript_hash_reported(self, monkeypatch):
        self._probe(monkeypatch)
        assert (await synod_health())["last_transcript_hash"] is None

    @pytest.mark.asyncio
    async def test_unpulled_never_called_is_offline(self, monkeypatch):
        self._probe(monkeypatch, models=[])
        card = (await synod_health())["wards"][0]
        assert card["model_available"] is False
        assert card["status"] == "offline"

    @pytest.mark.asyncio
    async def test_unpulled_sealed_stays_sealed(self, monkeypatch):
        self._probe(monkeypatch, models=[])
        synod_stats.ward("ward-1").record(WardCallResult(
            ward="ward-1", seat=1, model="m", vote=OUTCOME_BUYER,
            confidence=0.5, cites=[], rationale="", latency_ms=3,
            status="sealed"))
        assert (await synod_health())["wards"][0]["status"] == "sealed"

    @pytest.mark.asyncio
    async def test_pulled_model_available(self, monkeypatch):
        self._probe(monkeypatch,
                    models=[s.model for s in DEFAULT_ROSTER])
        assert (await synod_health())["wards"][0]["model_available"] is True

    @pytest.mark.asyncio
    async def test_uplink_fields_passed_through(self, monkeypatch):
        self._probe(monkeypatch, models=["aegis"], status="degraded")
        out = await synod_health()
        assert out["uplink"] == "degraded"
        assert out["models_available"] == 1
