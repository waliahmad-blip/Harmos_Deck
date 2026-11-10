"""HARMOS PRESENTER - SESSION (the five-state presenter loop).

File 23 of the presenter build. VOICE_PRESENTER §3 line 65 is
the authority: 'voice/session.py # presenting|listening|
thinking|answering|resuming; barge-in; queue'.

The five states, frozen in the tree's order:
  presenting  the session opens here - the disclosure line is
              spoken FIRST (s5A rule 5), then the floor opens
  listening    the audience has the floor (ASR + VAD feed it)
  thinking     a turn ended; retrieval + generation run
  answering    the answer speaks (TTS); the crowd rule governs
  resuming     an interruption was serviced; the held answer
              resumes

Design, binding:
1. A PURE STATE MACHINE - no model calls, no network, no
   clocks: session.py owns POLICY (states, queue, barge-in,
   disclosure); the wiring of asr/vad/tts happens in app.py
   (24). Every transition is validated and named; an illegal
   transition is refused, never guessed.
2. ONE QUEUE, TWO DOORS (s9 rule 1): spoken and typed
   questions enter the SAME FIFO, each tagged with its s9
   transcript label ('asked aloud' / 'asked in writing'); typed
   questions get the same latency budget - the queue enforces
   it by never preferring a door.
3. THE CROWD RULE (s9 rule 4): while ANSWERING, arriving turns
   queue; if MORE THAN ONE is held, the designed line is
   issued - 'one voice at a time' - exactly once per answering
   state, then answers proceed in queue order. The line is
   issued when the SECOND wait arrives, never before.
4. BARGE-IN: audio interruption during ANSWERING cancels the
   spoken answer, moves to RESUMING, and the held answer may
   resume after the interrupting turn is serviced. The flag is
   caller-set (app.py's VAD sees live audio); the state machine
   only validates the legality.
5. DISCLOSURE FIRST (s5A rule 5): the session cannot leave
   PRESENTING without speaking DISCLOSURE_LINE; the flag is
   recorded in the receipt, and the battery proves no path
   skips it.
6. DETERMINISTIC: same inputs, same transcript of events.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .tts import DISCLOSURE_LINE

__all__ = ["SESSION_STATES", "CROWD_LINE", "SessionError",
           "QueuedTurn", "PresenterSession", "MODALITY_LABELS"]

SESSION_STATES: tuple[str, ...] = ("presenting", "listening",
                                   "thinking", "answering", "resuming")
CROWD_LINE = "One voice at a time - questions will be answered in order."
MODALITY_LABELS = ("asked aloud", "asked in writing")

# Legal transitions (the five-state loop + barge-in).
_TRANSITIONS: dict[str, frozenset[str]] = {
    "presenting": frozenset({"listening"}),
    "listening": frozenset({"thinking"}),
    "thinking": frozenset({"answering"}),
    "answering": frozenset({"listening", "resuming"}),
    "resuming": frozenset({"answering"}),
}


class SessionError(RuntimeError):
    """The session refused; names the state, the turn, or the rule."""


@dataclass
class QueuedTurn:
    """One audience turn: its text, its door's s9 label, its id."""
    turn_id: int
    text: str
    modality: str


@dataclass
class PresenterSession:
    """The state machine + the queue + the event receipt."""
    state: str = "presenting"
    disclosure_spoken: bool = False
    queue: list[QueuedTurn] = field(default_factory=list)
    next_turn_id: int = 1
    crowd_line_issued: bool = False
    resumed_after_barge_in: bool = False
    events: list[str] = field(default_factory=list)
    current_answer: str | None = None

    def _log(self, event: str) -> None:
        self.events.append(f"{self.state}: {event}")

    def open_floor(self, *, disclosure_spoken: bool) -> None:
        """PRESENTING -> LISTENING. The disclosure must have been
        spoken (s5A rule 5); the caller reports having done so."""
        if self.state != "presenting":
            raise SessionError(
                f"open_floor: state is {self.state!r}, not "
                "'presenting' - the session opens once")
        if not disclosure_spoken:
            raise SessionError(
                "open_floor: the disclosure line has not been "
                "spoken - s5A rule 5: every session opens with it; "
                f"the line is: {DISCLOSURE_LINE!r}")
        self.disclosure_spoken = True
        self.state = "listening"
        self._log("floor opened (disclosure spoken first)")

    def enqueue(self, text: str, modality: str) -> QueuedTurn:
        """A turn arrives through one of the two doors (s9). The
        crowd rule fires when the SECOND wait stacks up during
        answering."""
        if self.state not in ("listening", "answering"):
            raise SessionError(
                f"enqueue: state is {self.state!r} - turns arrive "
                "only while listening or answering")
        if modality not in MODALITY_LABELS:
            raise SessionError(
                f"enqueue: modality {modality!r} is not one of "
                f"{MODALITY_LABELS} (s9's two doors)")
        if not isinstance(text, str) or not text.strip():
            raise SessionError("enqueue: a turn needs text")
        turn = QueuedTurn(turn_id=self.next_turn_id, text=text.strip(),
                          modality=modality)
        self.next_turn_id += 1
        self.queue.append(turn)
        if self.state == "answering" and len(self.queue) > 1 \
                and not self.crowd_line_issued:
            self.crowd_line_issued = True
            self._log(f"crowd line issued: {CROWD_LINE!r}")
        self._log(f"queued turn {turn.turn_id} ({modality})")
        return turn

    def end_of_turn(self) -> QueuedTurn:
        """LISTENING -> THINKING: pop the next turn (FIFO - the
        queue never prefers a door)."""
        if self.state != "listening":
            raise SessionError(
                f"end_of_turn: state is {self.state!r}, not "
                "'listening'")
        if not self.queue:
            raise SessionError(
                "end_of_turn: no turn to take - the floor is open")
        turn = self.queue.pop(0)
        self.state = "thinking"
        self.crowd_line_issued = False
        self._log(f"took turn {turn.turn_id} from the queue")
        return turn

    def begin_answer(self, answer_text: str) -> None:
        """THINKING -> ANSWERING: the generated, guarded answer."""
        if self.state != "thinking":
            raise SessionError(
                f"begin_answer: state is {self.state!r}, not "
                "'thinking'")
        if not isinstance(answer_text, str) or not answer_text.strip():
            raise SessionError("begin_answer: an answer needs text")
        self.current_answer = answer_text.strip()
        self.state = "answering"
        self._log("answer started")

    def finish_answer(self) -> QueuedTurn | None:
        """ANSWERING -> LISTENING (queue empty) or -> THINKING
        (next turn held). Returns the next turn, if any."""
        if self.state != "answering":
            raise SessionError(
                f"finish_answer: state is {self.state!r}, not "
                "'answering'")
        self.current_answer = None
        self._log("answer finished")
        if self.queue:
            self.state = "thinking"
            turn = self.queue.pop(0)
            self.crowd_line_issued = False
            self._log(f"took held turn {turn.turn_id}")
            return turn
        self.state = "listening"
        self._log("floor open")
        return None

    def barge_in(self) -> None:
        """Audio interruption during ANSWERING -> RESUMING. The
        held answer resumes after the interrupt is serviced."""
        if self.state != "answering":
            raise SessionError(
                f"barge_in: state is {self.state!r} - barge-in "
                "interrupts an answer, nothing else")
        self.state = "resuming"
        self.resumed_after_barge_in = True
        self._log("barge-in: answer paused")

    def resume(self) -> None:
        """RESUMING -> ANSWERING: the held answer continues."""
        if self.state != "resuming":
            raise SessionError(
                f"resume: state is {self.state!r}, not 'resuming'")
        self.state = "answering"
        self._log("answer resumed")