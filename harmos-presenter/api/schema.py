"""HARMOS PRESENTER - API SCHEMA (versioned request/response).

File 25 of the presenter build, built BEFORE file 24 (app.py
imports these models - a build-order swap only; the tree's
order is unchanged, recorded 2026-11-10). VOICE_PRESENTER §3
line 67 is the authority: 'api/schema.py # request/response
models, versioned'.

Design, binding:
1. VERSIONED: every response carries SCHEMA_VERSION; a schema
   change is a new version, never a silent mutation (C10's
   version-release discipline, applied to the wire).
2. THE PERSONA FIELD (founder order, 2026-11-10): 'harmos' =
   Wali Ahmad's cloned voice (the committed owner route);
   'noorix' = Noorish Sabah - LEGAL IN THE SCHEMA NOW so app.py
   never reworks when his voice lands (end-phase: his clip, his
   CONSENTED token, the s5A-rule-6 D-entry). Personas are the
   product's own three-minds names - never model identities
   (order 3 untouched).
3. ONE QUESTION OBJECT, TWO DOORS (s9): modality is REQUIRED -
   the caller knows which door it came through; both labels are
   §9's own. Same object, same validation, either door.
4. STDlib dataclasses + explicit validate() - no framework
   dependency, the build's zero-dependency law held; validation
   follows the settings.py pattern: EVERY problem named in one
   message.
5. CITATIONS ARE DISPLAY STRINGS - cite.py's (16) resolved
   forms ('Master Ledger, D118'), not raw uids; the wire never
   leaks an unresolvable id.
6. Pure data + validation; no IO, no clocks, no network.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..answer.prompt import MODALITY_LABELS

__all__ = ["SCHEMA_VERSION", "PERSONAS", "SchemaError", "Question",
           "Answer", "HealthResponse"]

SCHEMA_VERSION = "v1"
PERSONAS: tuple[str, ...] = ("harmos", "noorix")


class SchemaError(RuntimeError):
    """The schema refused; names every problem in one message."""


@dataclass
class Question:
    """One audience question through either door (s9)."""
    question: str
    modality: str
    persona: str = "harmos"
    session_id: str = ""
    asker_name: str = ""

    def validate(self) -> None:
        problems: list[str] = []
        if not isinstance(self.question, str) \
                or not self.question.strip():
            problems.append("question: a non-empty string is "
                            "required")
        if self.modality not in MODALITY_LABELS:
            problems.append(
                f"modality {self.modality!r} is not one of "
                f"{MODALITY_LABELS} (s9's two doors)")
        if self.persona not in PERSONAS:
            problems.append(
                f"persona {self.persona!r} is not one of "
                f"{PERSONAS}")
        if not isinstance(self.session_id, str) \
                or not self.session_id.strip():
            problems.append("session_id: a non-empty string is "
                            "required (app.py mints it)")
        if not isinstance(self.asker_name, str):
            problems.append("asker_name: a string "
                            "(blank if unknown)")
        if problems:
            raise SchemaError("Question refused - "
                              + "; ".join(problems))


@dataclass
class Answer:
    """One presenter answer, versioned, cited, persona-tagged."""
    schema_version: str
    session_id: str
    persona: str
    modality: str
    answer: str
    citations: tuple[str, ...] = ()
    intent: str | None = None

    @classmethod
    def build(cls, *, session_id: str, persona: str, modality: str,
              answer: str, citations: tuple[str, ...] = (),
              intent: str | None = None) -> "Answer":
        problems: list[str] = []
        if not isinstance(session_id, str) or not session_id.strip():
            problems.append("session_id: a non-empty string is "
                            "required")
        if persona not in PERSONAS:
            problems.append(f"persona {persona!r} is not one of "
                            f"{PERSONAS}")
        if modality not in MODALITY_LABELS:
            problems.append(
                f"modality {modality!r} is not one of "
                f"{MODALITY_LABELS}")
        if not isinstance(answer, str) or not answer.strip():
            problems.append("answer: a non-empty string is "
                            "required (the guarded text)")
        for i, cite in enumerate(citations):
            if not isinstance(cite, str) or not cite.strip():
                problems.append(f"citations[{i}]: display strings "
                                "only (cite.py resolves them)")
        if intent is not None and (not isinstance(intent, str)
                                   or not intent.strip()):
            problems.append("intent: None or a non-empty string")
        if problems:
            raise SchemaError("Answer refused - "
                              + "; ".join(problems))
        return cls(schema_version=SCHEMA_VERSION, session_id=session_id,
                  persona=persona, modality=modality,
                  answer=answer.strip(), citations=tuple(citations),
                  intent=intent)


@dataclass
class HealthResponse:
    """The health route's reply: versioned, nothing leaked."""
    schema_version: str = SCHEMA_VERSION
    status: str = "ok"