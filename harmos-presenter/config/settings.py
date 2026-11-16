"""HARMOS PRESENTER — SETTINGS.

Named slots only. No defaults. Fail-closed.

Authority: VOICE_PRESENTER §4 (the gateway link, binding) and the founder's
presenter brief of 2026-11-08. Rules carried:

1. Every value comes from the environment under the HARMOS_PRESENTER_
   prefix. Nothing in this file supplies a default for any slot.
2. If any required slot is unset, empty, or points at a missing path,
   load() raises SettingsError naming EVERY problem in one message. The
   service never starts half-configured.
3. LOCAL roles (chat, intent, embed, rerank) go through the noorix gateway
   at GATEWAY_BASE_URL. TTS goes directly to Fish Audio at TTS_BASE_URL
   (ledger D157).
   Application code NEVER calls an Ollama port directly and never
   hardcodes a host.
4. The TTS key slot holds the NAME of the environment variable holding
   the key — never the key itself. Keys never appear in any file.
5. The voice-clone consent gate: TTS refuses to start unless
   VOICE_CLONE_CONSENT carries the literal word CONSENTED. The owner's
   voice clip is biometric material; this gate has no bypass.
6. Loopback only: HOST must be 127.0.0.1 unless ALLOW_REMOTE carries
   the literal token I-UNDERSTAND-THE-RISK.

D122 decomposition (founder order 2026-11-10): load() was 93 lines —
over the 80-line ceiling. It is now the orchestrator over four cohesive
readers (_read_text_slots, _read_path_slots, _read_gate_slots,
_build_settings). OBSERVABLE BEHAVIOR IS BYTE-IDENTICAL: same missing
list, same order of naming, same error text, same key and language
checks - proven by the before/after diff of the fail-closed output,
which must be empty.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_PREFIX = "HARMOS_PRESENTER_"
_CONSENT_TOKEN = "CONSENTED"
_REMOTE_TOKEN = "I-UNDERSTAND-THE-RISK"
_LOOPBACK = "127.0.0.1"


class SettingsError(RuntimeError):
    """Raised when one or more required slots are unset. Names every one."""


@dataclass(frozen=True)
class Settings:
    """Every field was read from the environment. None has a default."""

    gateway_base_url: str
    chat_model: str
    intent_model: str
    embed_model: str
    rerank_model: str
    asr_model: str
    tts_base_url: str
    tts_model: str
    tts_key_env: str
    voice_clone_consent: bool
    voice_clip_path: Path
    corpus_dir: Path
    dossiers_dir: Path
    ledger_path: Path
    host: str
    port: int
    default_language: str
    supported_languages: tuple[str, ...]

    @property
    def tts_api_key(self) -> str:
        """Read the key from the variable NAMED by tts_key_env — never stored."""
        value = os.environ.get(self.tts_key_env, "").strip()
        if not value:
            raise SettingsError(
                f"TTS key slot points at ${self.tts_key_env}, which is unset. "
                "Set that variable — never paste a key into any file."
            )
        return value


_TEXT_SLOTS: tuple[tuple[str, str], ...] = (
    ("gateway_base_url", "the noorix gateway's OpenAI-compatible base URL"),
    ("chat_model", "the presenter brain — the judge-class local model"),
    ("intent_model", "the small intent-classifier model"),
    ("embed_model", "the embedding model for the corpus"),
    ("rerank_model", "the cross-encoder reranker (set when pulled)"),
    ("asr_model", "the faster-whisper model id for streaming ASR"),
    ("tts_base_url", "the Fish Audio API base URL for TTS (ledger D157)"),
    ("tts_model", "the TTS model id — the owner-voice clone"),
    ("tts_key_env", "the NAME of the environment variable holding the TTS key"),
    ("host", f"bind address — use {_LOOPBACK} (loopback only)"),
    ("port", "a TCP port number"),
    ("default_language", "the default reply language, e.g. en"),
    ("supported_languages", "comma list — PROBE-GATED: a language goes live only after its probe passes (VOICE_PRESENTER 5B)"),
)

_PATH_SLOTS: tuple[tuple[str, str], ...] = (
    ("voice_clip_path", "the owner's voice clip — biometric, gitignored"),
    ("corpus_dir", "the knowledge corpus directory"),
    ("dossiers_dir", "the dossiers + QA banks directory"),
    ("ledger_path", "the master ledger file"),
)


def _read(slot: str) -> str:
    return os.environ.get(_PREFIX + slot.upper(), "").strip()


def _read_text_slots() -> tuple[dict[str, object], list[str]]:
    """The text slots: gateway, models, host, port, languages."""
    values: dict[str, object] = {}
    missing: list[str] = []
    for slot, purpose in _TEXT_SLOTS:
        raw = _read(slot)
        if slot == "port":
            if not raw.isdigit():
                missing.append(f"{_PREFIX}PORT — {purpose}")
            else:
                values["port"] = int(raw)
            continue
        if slot == "host":
            if not raw:
                missing.append(f"{_PREFIX}HOST — {purpose}")
            elif raw != _LOOPBACK and _read("allow_remote") != _REMOTE_TOKEN:
                missing.append(
                    f"{_PREFIX}HOST is {raw!r}. Loopback only, unless "
                    f"{_PREFIX}ALLOW_REMOTE carries the literal {_REMOTE_TOKEN}."
                )
            else:
                values["host"] = raw
            continue
        if not raw:
            missing.append(f"{_PREFIX}{slot.upper()} — {purpose}")
        else:
            values[slot] = raw
    return values, missing


def _read_path_slots() -> tuple[dict[str, object], list[str]]:
    """The path slots: the clip, the corpus, the dossiers, the ledger."""
    values: dict[str, object] = {}
    missing: list[str] = []
    for slot, purpose in _PATH_SLOTS:
        raw = _read(slot)
        if not raw:
            missing.append(f"{_PREFIX}{slot.upper()} — {purpose}")
            continue
        path = Path(raw).expanduser()
        if not path.exists():
            missing.append(
                f"{_PREFIX}{slot.upper()} — {purpose}: set but not found at {path}"
            )
        else:
            values[slot] = path
    return values, missing


def _read_gate_slots(values: dict[str, object]) -> list[str]:
    """The three gates: consent, the named TTS key, the language pair."""
    missing: list[str] = []
    if _read("voice_clone_consent") == _CONSENT_TOKEN:
        values["voice_clone_consent"] = True
    consent = _read("voice_clone_consent")
    if consent == _CONSENT_TOKEN:
        values["voice_clone_consent"] = True
    else:
        missing.append(
            f"{_PREFIX}VOICE_CLONE_CONSENT — the literal word {_CONSENT_TOKEN}. "
            "TTS refuses to start without the owner's recorded consent."
        )
    key_name = str(values.get("tts_key_env", ""))
    if key_name and not os.environ.get(key_name, "").strip():
        missing.append(
            f"TTS key slot names ${key_name}, which is unset — set that variable "
            "before start (its value is never stored or printed)."
        )
    langs_raw = str(values.get("supported_languages", ""))
    default_lang = str(values.get("default_language", ""))
    supported = tuple(x.strip() for x in langs_raw.split(",") if x.strip())
    if langs_raw and default_lang and default_lang not in supported:
        missing.append(
            f"DEFAULT_LANGUAGE {default_lang!r} is not in SUPPORTED_LANGUAGES {langs_raw!r}."
        )
    return missing


def _build_settings(values: dict[str, object]) -> Settings:
    """Assemble the frozen Settings from validated values."""
    return Settings(
        gateway_base_url=str(values["gateway_base_url"]),
        chat_model=str(values["chat_model"]),
        intent_model=str(values["intent_model"]),
        embed_model=str(values["embed_model"]),
        rerank_model=str(values["rerank_model"]),
        asr_model=str(values["asr_model"]),
        tts_base_url=str(values["tts_base_url"]),
        tts_model=str(values["tts_model"]),
        tts_key_env=str(values["tts_key_env"]),
        voice_clone_consent=bool(values["voice_clone_consent"]),
        voice_clip_path=Path(str(values["voice_clip_path"])),
        corpus_dir=Path(str(values["corpus_dir"])),
        dossiers_dir=Path(str(values["dossiers_dir"])),
        ledger_path=Path(str(values["ledger_path"])),
        host=str(values["host"]),
        port=int(values["port"]),
        default_language=str(values.get("default_language", "")),
        supported_languages=tuple(
            x.strip()
            for x in str(values.get("supported_languages", "")).split(",")
            if x.strip()
        ),
    )


def load() -> Settings:
    """Read every slot. Refuse to start if anything is wrong — naming it all."""
    values: dict[str, object] = {}
    missing: list[str] = []
    for part_values, part_missing in (_read_text_slots(), _read_path_slots()):
        values.update(part_values)
        missing.extend(part_missing)
    missing.extend(_read_gate_slots(values))
    if missing:
        raise SettingsError(
            "HARMOS presenter refuses to start. Fix every slot below:\n  - "
            + "\n  - ".join(missing)
        )
    return _build_settings(values)