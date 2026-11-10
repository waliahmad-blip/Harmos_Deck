"""HARMOS PRESENTER - VAD (endpointing: silence + semantic completeness).

File 21 of the presenter build. VOICE_PRESENTER §3 line 63 is the
authority: 'voice/vad.py # endpointing: silence + semantic
completeness'.

Design, binding:
1. THE TWO GATES, IN ORDER (the line's own order): SILENCE first
   (pure local signal math - RMS energy over frames, no model, no
   network, no clock), then SEMANTIC COMPLETENESS (delegated to an
   injected checker: session.py (23) supplies one, built on the
   intent router's vocabulary and terminal-word heuristics - never
   a model call inside VAD itself; the s9 crowd rule needs VAD
   fast and predictable).
2. A TURN ENDS WHEN: speech was seen, then silence runs for the
   silence threshold, AND the semantic checker (if supplied)
   approves the utterance. Either gate alone never ends a turn:
   silence without completeness holds the floor open (the speaker
   is thinking mid-sentence); completeness without silence holds
   it too (the speaker is still adding words). BOTH gates - the
   line's 'and', made structural.
3. STATELESS STEP API: feed_frames consumes a stream of PCM
   frames and yields turn events; a TurnState object carries the
   accumulator so the caller (session.py) owns the policy - VAD
   decides the endpoint, never the conversation flow.
4. THRESHOLDS ARE CALLER SLOTS (the settings law): silence_ms,
   speech_ms, energy_floor - no defaults hidden in math; each has
   a sanity band and every refusal names the slot.
5. ENERGY IS RMS OVER THE FRAME (16-bit mono little-endian PCM,
   the asr.py contract); frames are fixed-size bytes; the floor is
   caller-set so mic gain calibrates once, in settings.
6. NO CLOCKS: all timing derives from sample_rate and frame
   sizes - deterministic for the same audio, battery-provable on
   synthetic PCM.
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from typing import Callable, Iterator

__all__ = ["SILENCE_MS_BAND", "SPEECH_MS_BAND", "ENERGY_FLOOR_BAND",
           "VadError", "TurnState", "feed_frames"]

SILENCE_MS_BAND = (200, 3000)
SPEECH_MS_BAND = (50, 2000)
ENERGY_FLOOR_BAND = (1, 30000)


class VadError(RuntimeError):
    """VAD refused; names the slot or the frame."""


@dataclass
class TurnState:
    """The endpointing accumulator - session.py owns the policy."""
    speech_seen_ms: int = 0
    trailing_silence_ms: int = 0
    last_utterance_ms: int = 0
    turn_open: bool = False


def _validate_slots(sample_rate: int, frame_ms: int, silence_ms: int,
                    speech_ms: int, energy_floor: int,
                    semantic_check: Callable | None) -> None:
    label = "feed_frames"
    for name, value, band in (("silence_ms", silence_ms, SILENCE_MS_BAND),
                              ("speech_ms", speech_ms, SPEECH_MS_BAND),
                              ("energy_floor", energy_floor,
                               ENERGY_FLOOR_BAND)):
        if not isinstance(value, int) or isinstance(value, bool) \
                or not band[0] <= value <= band[1]:
            raise VadError(
                f"{label}: {name}={value!r} is outside its band "
                f"{band[0]}-{band[1]} (a caller slot - settings "
                "calibrates, VAD never invents)")
    if not isinstance(sample_rate, int) or sample_rate <= 0:
        raise VadError(f"{label}: sample_rate must be a positive int")
    if not isinstance(frame_ms, int) or frame_ms <= 0:
        raise VadError(f"{label}: frame_ms must be a positive int")
    if semantic_check is not None \
            and not callable(semantic_check):
        raise VadError(f"{label}: semantic_check must be callable or "
                      "None")


def _frame_rms(frame: bytes) -> int:
    """RMS of one 16-bit mono little-endian frame (pure math -
    audioop is deprecated for removal in 3.13; same result)."""
    if len(frame) < 2 or len(frame) % 2:
        raise VadError(
            f"_frame_rms: a frame must be whole 16-bit samples, got "
            f"{len(frame)} bytes")
    count = len(frame) // 2
    total = 0
    for (sample,) in struct.iter_unpack("<h", frame):
        total += sample * sample
    mean_square = total / count
    return int(math.sqrt(mean_square))


def feed_frames(frames: Iterator[bytes], *, sample_rate: int,
                frame_ms: int, silence_ms: int, speech_ms: int,
                energy_floor: int,
                semantic_check: Callable[[str], bool] | None = None,
                transcript_so_far: Callable[[], str] | None = None
                ) -> Iterator[tuple[int, TurnState]]:
    """The endpointing stream: frames in, (end_ms, state) events out.

    Yields one event when BOTH gates pass: speech of >= speech_ms
    was seen, then silence of >= silence_ms, and the semantic
    checker (if supplied) approves transcript_so_far(). end_ms is
    the silence's last sample in ms (deterministic: derived from
    frame counts and sample_rate, never a clock). The state after
    each event resets speech/silence accumulators for the next
    turn; the caller (session.py) owns queueing policy.
    """
    _validate_slots(sample_rate, frame_ms, silence_ms, speech_ms,
                    energy_floor, semantic_check)
    state = TurnState()
    bytes_per_frame = sample_rate * 2 * frame_ms // 1000
    elapsed_ms = 0
    for frame in frames:
        if not isinstance(frame, (bytes, bytearray)) or len(frame) != bytes_per_frame:
            raise VadError(
                f"feed_frames: frame must be exactly {bytes_per_frame} "
                f"bytes ({frame_ms} ms at {sample_rate} Hz 16-bit "
                f"mono), got {len(frame) if isinstance(frame, (bytes, bytearray)) else type(frame).__name__}")
        elapsed_ms += frame_ms
        if _frame_rms(bytes(frame)) >= energy_floor:
            state.speech_seen_ms += frame_ms
            state.trailing_silence_ms = 0
            if not state.turn_open and state.speech_seen_ms >= speech_ms:
                state.turn_open = True
        else:
            if state.turn_open:
                state.trailing_silence_ms += frame_ms
                if state.trailing_silence_ms >= silence_ms:
                    utterance_ms = elapsed_ms - state.trailing_silence_ms
                    if semantic_check is None:
                        state.last_utterance_ms = utterance_ms
                        yield elapsed_ms, state
                        state = TurnState()
                    else:
                        if transcript_so_far is None:
                            raise VadError(
                                "feed_frames: semantic_check supplied "
                                "without transcript_so_far - the "
                                "completeness gate needs the words")
                        if semantic_check(transcript_so_far()):
                            state.last_utterance_ms = utterance_ms
                            yield elapsed_ms, state
                            state = TurnState()
                        else:
                            state.trailing_silence_ms = 0
    return


def _struct_size(n: int) -> int:
    """bytes for n 16-bit samples (battery helper)."""
    return struct.calcsize(f"<{n}h")


def _tone_pcm(ms: int, sample_rate: int, amp: int) -> bytes:
    """Synthetic PCM: nonzero-amp speech-like or silent (amp=0)."""
    import math
    count = ms * sample_rate // 1000
    out = bytearray()
    for i in range(count):
        if amp:
            value = int(amp * math.sin(2 * math.pi * 220 * i / sample_rate))
        else:
            value = 0
        out += struct.pack("<h", value)
    return bytes(out)