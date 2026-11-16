"""HARMOS PRESENTER - TTS (the owner's cloned voice, strictly gated).

File 22 of the presenter build. VOICE_PRESENTER §3 line 64 and
§5A (read complete 2026-11-10) are the authority: FishSpeech
clone via Fish Audio direct (ledger D157) - the owner's voice,
consent-gated, disclosed, never third-party.

Design, binding (§5A, rule by rule):
1. CONSENT GATE (§5A rule 3): this module refuses every call
   unless consent == CONSENTED - the caller reads settings'
   VOICE_CLONE_CONSENT slot and passes the value here; the gate
   has NO bypass, and the consent TEXT names the destination
   (Fish Audio direct). The clip itself never moves
   without it.
2. THE CLIP IS BIOMETRIC MATERIAL - settings' voice_clip_path
   slot points at harmos-presenter/voice/owner.wav (gitignored,
   never committed, never in RAG - §5A rule 2; the repo carries
   voice/README describing the slot, never the clip). This
   module reads the clip bytes ONLY to hand them to the
   synthesizer - never stores, never logs, never writes.
3. PERSISTENT REFERENCE (ledger D157, decided): the founder's
   voice is uploaded to Fish Audio once and referenced by an id
   held in the environment variable HARMOS_PRESENTER_TTS_REFERENCE_ID
   (no default, never in source). Requests are text-only. The voice
   model is held by the provider: a FLAGGED custody item (D157 3b).
4. FISH AUDIO DIRECT (D157): synthesis goes to the Fish Audio API only.
   The API key comes from the environment variable NAMED by
   settings' tts_key_env slot - the NAME travels, never the
   value; the key is read once per call, never stored, never
   logged. base_url + model are caller slots.
5. NO THIRD-PARTY CLONING (§5A rule 6): this module clones the
   owner's voice only; the refusal is structural - there is no
   parameter for another voice.
6. DISCLOSURE (§5A rule 5): every session opens with
   DISCLOSURE_LINE - session.py (23) speaks it first; it is
   part of the design, not an option.
7. THE FREE TIER IS BANNED (§5A rule 7): s2.1-pro-free's
   training clause is the opposite of strictly gated - the
   battery proves the free model id is refused by name.
8. INJECTABLE speak_fn (the battery law): batteries fake the
   HTTP call; NO test touches Fish Audio, NO test reads a real
   clip. The battery uses synthetic bytes.
9. NO CLOCKS; the request is deterministic for the same inputs.
"""
from __future__ import annotations

import base64
import binascii
import functools
import json
import os
import urllib.request
from pathlib import Path

__all__ = ["CONSENT_TOKEN", "DISCLOSURE_LINE", "CLIP_MAX_BYTES",
           "BANNED_MODEL_IDS", "TtsError", "build_speech_payload",
           "read_clip_b64", "speak"]

CONSENT_TOKEN = "CONSENTED"
DISCLOSURE_LINE = (
    "This presentation is spoken in my founder's cloned voice, "
    "with his consent."
)
CLIP_MAX_BYTES = 20 * 1024 * 1024
BANNED_MODEL_IDS = ("fish-audio/s2.1-pro-free",)
REFERENCE_ID_ENV = "HARMOS_PRESENTER_TTS_REFERENCE_ID"

_UA = "harmos-presenter-tts/1.0 (fish-audio-direct)"


class TtsError(RuntimeError):
    """TTS refused; names the gate, the slot, or the input."""


def build_speech_payload(text: str, *, reference_id: str) -> dict:
    """The Fish Audio /v1/tts body. Pure. The model travels in the
    request header, not the body (see _http_speak).

    reference_id carries the founder's uploaded voice (ledger D157;
    the clip traveled ONCE via the dashboard; requests are text-only).
    """
    return {"text": text,
            "reference_id": reference_id,
            "format": "mp3"}


def read_clip_b64(clip_path: Path) -> tuple[str, str]:
    """Read the owner's clip -> (base64, transcript-filename).

    The clip is read ONCE here, size-checked against the 20 MiB
    contract, and never written anywhere by this module. The
    transcript is read from clip_path with '.transcript.txt'
    appended - the voice/README convention (§5A rule 2's slot
    description); both files must exist.
    """
    label = f"read_clip_b64({clip_path})"
    if not isinstance(clip_path, Path):
        raise TtsError(f"{label}: clip_path must be a pathlib.Path, "
                       f"got {type(clip_path).__name__}")
    if not clip_path.is_file():
        raise TtsError(
            f"{label}: the owner clip is missing - record it to "
            f"{clip_path} first (order 4: 10-30s clean "
            "single-speaker; gitignored; consent-gated)")
    size = clip_path.stat().st_size
    if size == 0:
        raise TtsError(f"{label}: zero-byte clip - nothing to clone")
    if size > CLIP_MAX_BYTES:
        raise TtsError(
            f"{label}: {size} bytes exceeds the 20 MiB contract "
            f"(got {size}, cap {CLIP_MAX_BYTES}) - re-record shorter "
            "or re-encode smaller")
    transcript_path = clip_path.with_name(
        clip_path.name + ".transcript.txt")
    if not transcript_path.is_file():
        raise TtsError(
            f"{label}: the transcript file is missing - "
            f"{transcript_path.name} must sit beside the clip "
            "(§5A rule 1: a transcript is recorded with it)")
    try:
        voice_b64 = base64.b64encode(
            clip_path.read_bytes()).decode("ascii")
    except (OSError, binascii.Error) as exc:
        raise TtsError(f"{label}: the clip could not be read: {exc}"
                       ) from exc
    transcript = transcript_path.read_text(encoding="utf-8").strip()
    if not transcript:
        raise TtsError(f"{label}: empty transcript - refusing")
    return voice_b64, transcript


def _http_speak(payload: dict, *, base_url: str, api_key: str,
                timeout: float, model: str) -> bytes:
    """One plain POST to Fish Audio's /v1/tts. Key in the
    Authorization header only - never stored, never logged."""
    url = base_url.rstrip("/") + "/v1/tts"
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {api_key}",
                 "model": model,
                 "User-Agent": _UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _validate(text: str, model: str, base_url: str,
              api_key_env_value: str, consent: str) -> None:
    label = "speak"
    if not isinstance(text, str) or not text.strip():
        raise TtsError(f"{label}: text must be a non-empty string, "
                       f"got {text!r}")
    if not isinstance(model, str) or not model.strip():
        raise TtsError(f"{label}: model is a settings slot - got "
                       f"{model!r}")
    for banned in BANNED_MODEL_IDS:
        if model == banned:
            raise TtsError(
                f"{label}: model {banned!r} is BANNED - the free "
                "tier's training clause is the opposite of "
                "strictly gated (§5A rule 7)")
    if not isinstance(base_url, str) or not base_url.strip():
        raise TtsError(f"{label}: base_url is a settings slot - got "
                      f"{base_url!r}")
    if not isinstance(api_key_env_value, str) or not api_key_env_value.strip():
        raise TtsError(
            f"{label}: the tts_key_env-named variable is unset - set "
            "that variable (settings' key-as-name law: the NAME "
            "travels, the VALUE is never stored or printed)")
    if consent != CONSENT_TOKEN:
        raise TtsError(
            f"{label}: VOICE_CLONE_CONSENT is not {CONSENT_TOKEN} - "
            "the consent gate has no bypass (§5A rule 3); the "
            "owner's voice is biometric material")


def _reference_id() -> str:
    value = os.environ.get(REFERENCE_ID_ENV, "").strip()
    if not value:
        raise TtsError(
            f"speak: {REFERENCE_ID_ENV} is unset - set the Fish Audio "
            "voice reference id in the environment (ledger D157); it is "
            "never stored in source")
    return value


def speak(text: str, *, model: str, base_url: str, api_key_env: str,
          consent: str, clip_path: Path, speak_fn=None,
          timeout: float = 120.0) -> bytes:
    """Speak text in the owner's cloned voice -> audio bytes.

    consent: the value read from settings'
        VOICE_CLONE_CONSENT slot - anything other than
        CONSENTED refuses. api_key_env: settings' tts_key_env
        slot - the NAME of the variable holding the key. clip_path:
        settings' voice_clip_path slot (owner.wav). speak_fn:
        injectable for batteries; None = the Fish Audio POST.
    """
    _validate(text, model, base_url,
              os.environ.get(api_key_env, ""), consent)
    reference_id = _reference_id()
    payload = build_speech_payload(text, reference_id=reference_id)
    if speak_fn is not None:
        fetch = speak_fn
    else:
        fetch = functools.partial(_http_speak, model=model)
    try:
        return fetch(payload, base_url=base_url,
                     api_key=os.environ.get(api_key_env, ""),
                     timeout=timeout)
    except TtsError:
        raise
    except Exception as exc:
        raise TtsError(f"speak: the Fish Audio call failed: "
                      f"{type(exc).__name__}: {exc}") from exc