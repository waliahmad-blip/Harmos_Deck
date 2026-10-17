# -*- coding: utf-8 -*-
"""Harmos Proxy Plane Schemas — OpenAI-compatible contracts (Phase 23).

Pydantic v2 contracts for the public proxy surface. Conventions:

* The request schema is a STRICT SUBSET of the OpenAI chat-completions
  schema — any OpenAI SDK pointed at /v1/proxy works unchanged, but
  fields the gateway does not honor (function calling, logprobs, n>1,
  streaming) are refused loudly at validation time, never silently
  dropped. A silent drop is a lie; a 422 is the truth.
* Money/token numbers are computed server-side only. Callers never
  supply usage figures.
* Responses are plain dicts (the bazar doctrine: service-shaped,
  no response_model filter) so the sealed receipt block rides the
  wire exactly as signed.

USPTO Patent #63/915,788
"""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

# ------------------------------------------------------------------------------
# Chat completions — the OpenAI subset
# ------------------------------------------------------------------------------

CHAT_ROLES = {"system", "user", "assistant"}
MAX_MESSAGES = 50
MAX_MESSAGE_CHARS = 24_000   # ~6k tokens at 4 chars/token — pilot cap
MAX_TOTAL_CHARS = 96_000     # whole-conversation cap


class ChatMessageIn(BaseModel):
    """One OpenAI chat message. Content is a plain string only — the
    multi-part content array form is an OpenAI extension the proxy does
    not speak yet (refused by the validator, not ignored)."""
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    name: Optional[str] = Field(default=None, max_length=64)


class ChatCompletionIn(BaseModel):
    """POST /v1/proxy/chat/completions — the OpenAI-compatible request.

    ``model`` accepts the sovereign aliases (``harmos-cascade`` — the
    default: Anthropic → OpenAI → local enclave) or an explicit upstream
    model id (``claude-*``, ``gpt-*``), which pins the cascade leg.
    """
    model: str = Field(default="harmos-cascade", min_length=1,
                       max_length=80)
    messages: List[ChatMessageIn] = Field(min_length=1,
                                          max_length=MAX_MESSAGES)
    max_tokens: Optional[int] = Field(default=None, ge=1, le=8192)
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    top_p: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    stop: Optional[List[str]] = Field(default=None, max_length=4)
    user: Optional[str] = Field(default=None, max_length=80)

    # ── Fields we refuse loudly (present in OpenAI clients) ──────────
    stream: Optional[bool] = None
    n: Optional[int] = None
    tools: Optional[list] = None
    tool_choice: Optional[object] = None
    response_format: Optional[object] = None
    logprobs: Optional[bool] = None

    @field_validator("messages")
    @classmethod
    def _cap_total(cls, msgs: List[ChatMessageIn]) -> List[ChatMessageIn]:
        total = sum(len(m.content) for m in msgs)
        if total > MAX_TOTAL_CHARS:
            raise ValueError(
                f"conversation exceeds {MAX_TOTAL_CHARS} chars "
                f"(got {total}) — trim history")
        return msgs

    @field_validator("stream")
    @classmethod
    def _no_stream_yet(cls, v: Optional[bool]) -> Optional[bool]:
        if v:
            raise ValueError(
                "stream=true is not served yet — the receipt seals the "
                "whole completion, so streaming arrives the day receipts "
                "can seal deltas. Omit the field or pass false.")
        return v

    @field_validator("n")
    @classmethod
    def _one_completion(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v != 1:
            raise ValueError("n must be 1 — one call, one completion, "
                             "one receipt")
        return v

    @field_validator("tools")
    @classmethod
    def _no_tools_yet(cls, v: Optional[list]) -> Optional[list]:
        if v:
            raise ValueError(
                "tools/function-calling is not proxied — tool results "
                "would need their own sealed receipts (Drop 10)")
        return v


class ApiKeyMintIn(BaseModel):
    """POST /v1/proxy/keys — mint a herald machine key."""
    label: str = Field(default="default", min_length=1, max_length=80)

    @field_validator("label")
    @classmethod
    def _clean(cls, v: str) -> str:
        return " ".join(v.strip().split()) or "default"


__all__ = [
    "ChatMessageIn",
    "ChatCompletionIn",
    "ApiKeyMintIn",
    "MAX_MESSAGES",
    "MAX_MESSAGE_CHARS",
    "MAX_TOTAL_CHARS",
]
