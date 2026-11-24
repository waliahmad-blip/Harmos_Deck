# -*- coding: utf-8 -*-
"""Harmos Studio ORM Models — Visual agent builder guardrails.
USPTO Patent #63/915,788

Guardrail rule payload kept as JSON so the visual builder can evolve rule
shapes without migrations; the compliance engine reads typed columns and
falls back to rule_json for extended attributes.
"""
from __future__ import annotations

from sqlalchemy import JSON, Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from harmos.database import Base


class StudioAgentGuardrail(Base):
    """Per-agent guardrail rules configured in the Studio visual builder."""

    __tablename__ = "studio_agent_guardrails"

    guardrail_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    agent_id: Mapped[str] = mapped_column(String(128), index=True)
    rule_name: Mapped[str] = mapped_column(String(128))
    rule_type: Mapped[str] = mapped_column(String(128), default="threshold")
    rule_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
