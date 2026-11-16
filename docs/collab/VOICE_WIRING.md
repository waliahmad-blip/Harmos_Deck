# Voice wiring: what is designed, what is wired, what is not

Authority: `HARMOS_MASTER_LEDGER_v1.6.md` (D157 for TTS), then `docs/collab/VOICE_PRESENTER.md`.
Status date: system clock 2026-11-15 UTC.

## 1. The designed voice stack (founder's design, not changed here)

| Role | Design | Where it runs | Status |
|---|---|---|---|
| Speech out (TTS) | Fish Audio direct, persistent `reference_id`, founder's cloned voice (D157) | Fish Audio API (cloud) | Wired in `voice/tts.py`; gated by consent |
| Speech in (ASR) | faster-whisper, streaming, multilingual; audience audio never leaves the machine | Local | Module present (`voice/asr.py`); package NOT installed; no endpoint |
| Voice activity (VAD) | silence and completeness endpointing | Local | Module present (`voice/vad.py`); no endpoint |
| Session | presenting, listening, thinking, answering, resuming; barge-in; queue | Local | Module present (`voice/session.py`); no endpoint |
| Answers (LLM) | local models through the noorix gateway | Local | Wired in `answer/generate.py` |
| TTS fallbacks | Piper, Indic Parler-TTS | Local | NOT in the code; design only |

The presenter binds to loopback only (`127.0.0.1`). The frontend cannot reach it directly.

## 2. What is wired now (verified by batteries)

| Piece | File | Proof |
|---|---|---|
| Text answers `POST /ask` | `api/app.py` | `battery/prove_app.py` 14/14 |
| Speech out `POST /speak` (new) | `api/app.py`, `__main__.py` | `battery/prove_speak_route.py` 5/5 |
| Speech engine (consent gate, Fish direct) | `voice/tts.py` | `battery/prove_tts.py` 17/17 |
| Settings (no defaults, fail-closed) | `config/settings.py` | `battery/prove_settings.py` 13/13 |

`/speak` returns `{"format": "mp3", "audio_base64": ...}`. With no speaker it returns 503.
A consent refusal returns 400 and names the gate. The startup path (`__main__.py`) builds the
speaker from settings: the model, base URL, key-variable name, consent flag and clip path.

## 3. What is NOT wired (and why)

1. **The H button (frontend).** `HarmosAgent.svelte` still talks to the backend's
   `/v1/agent/chat`. The design says the H button is added "when this service has an API to call".
   It now has one (`/speak`, and `/ask`). The missing piece is a backend proxy and a public route.
   The backend's default-deny rule blocks anonymous POSTs, so the public H button needs a founder
   decision (section 4, D-V1).
2. **Speech in.** Needs `faster-whisper` installed on the server (design says "absent, to install").
   Needs an audio endpoint, and a VAD call. Not started.
3. **The session state machine.** `voice/session.py` exists but no route drives it.
4. **Local TTS fallbacks** (Piper, Indic Parler-TTS). Design only.
5. **`clip_path`.** `speak()` accepts and ignores it (D157: the clip is uploaded once through the
   provider's dashboard). It should be removed from the call and from the settings slot. Not done.

## 4. Decisions needed from the founder

- **D-V1: public access to the presenter.** Choose one:
  (a) `/speak` and `/ask` public, through the backend, on the default-deny allowlist, with
      rate limits; or
  (b) authenticated visitors only.
  Recommended: (a), with rate limits and the disclosure line shown before the first answer.
- **D-V2: install faster-whisper on the server.** Needed for speech in. A machine action: the
  founder runs it, or approves the agent to run it in the presenter venv.
- **D-V3: consent.** The speech gate refuses unless `VOICE_CLONE_CONSENT` is set to the consent
  token. Setting it is the founder's act.
- **D-V4: confirm the Fish base URL on the server.** `printenv HARMOS_PRESENTER_TTS_BASE_URL`
  (not a secret). The ledger records the founder's earlier check.

## 5. Next steps, in order (after the decisions)

1. Backend proxy routes: `POST /v1/presenter/ask` and `POST /v1/presenter/speak`, forwarding to the
   presenter's loopback URL from a settings value. Tests first, using the presenter's loopback server.
2. Frontend H button: call the proxy; play `audio_base64` as MP3. Test in a browser, golden path and
   the refusal paths.
3. Install faster-whisper (D-V2); add speech in; add a battery.
4. Remove `clip_path` (section 3.5).

## 6. What this file does not claim

- That speech is post-quantum. Speech is not a cryptographic object. It sits outside the
  post-quantum claim (founder decision D).
- That the Fish Audio destination is confirmed on the server. That is D-V4.
- That the H button works. It is not wired yet.
