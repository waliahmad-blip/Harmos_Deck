# -*- coding: utf-8 -*-
"""Oracle news models — sealed, append-only corrections."""
from __future__ import annotations
from typing import Any, Dict, Optional
from sqlalchemy import Float, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from harmos.database import Base
from harmos.lib.seal.mixin import SealedEntityMixin


class OracleNewsItemModel(Base, SealedEntityMixin):
    """A news item — sealed into the day tree, Bitcoin-anchored."""
    __seal_plane__ = "oracle"
    __seal_object_type__ = "ORACLE_NEWS_ITEM"
    __tablename__ = "oracle_news_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    item_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    receipt_id: Mapped[str] = mapped_column(String(128), index=True)
    headline: Mapped[str] = mapped_column(String(512))
    summary: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(String(1024))
    publisher: Mapped[str] = mapped_column(String(256))
    source_tier: Mapped[str] = mapped_column(String(8), default="t3")
    author: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    published_at: Mapped[float] = mapped_column(Float, index=True)
    retrieved_at: Mapped[float] = mapped_column(Float)
    topic: Mapped[str] = mapped_column(String(128), index=True)
    assets: Mapped[list] = mapped_column(JSON, default=list)
    stance: Mapped[str] = mapped_column(String(16), default="neutral")
    content_hash: Mapped[str] = mapped_column(String(128), index=True)
    leaf_hash: Mapped[str] = mapped_column(String(128))
    cluster_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    duplicate_of: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    body_excerpt: Mapped[str] = mapped_column(Text, default="")
    feed_mode: Mapped[str] = mapped_column(String(16), default="live")
    created_at: Mapped[float] = mapped_column(Float)

    def seal_object_id(self) -> str:
        return self.item_id

    def seal_realm_id(self) -> str:
        return "rlm_oracle_plane"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_id": self.item_id,
            "receipt_id": self.receipt_id,
            "headline": self.headline,
            "summary": self.summary,
            "url": self.url,
            "publisher": self.publisher,
            "source_tier": self.source_tier,
            "author": self.author,
            "published_at": self.published_at,
            "retrieved_at": self.retrieved_at,
            "topic": self.topic,
            "assets": list(self.assets or []),
            "stance": self.stance,
            "content_hash": self.content_hash,
            "leaf_hash": self.leaf_hash,
            "cluster_id": self.cluster_id,
            "duplicate_of": self.duplicate_of,
        }


class OracleNewsCorrectionModel(Base, SealedEntityMixin):
    """Append-only correction — original content_hash preserved."""
    __seal_plane__ = "oracle"
    __seal_object_type__ = "ORACLE_NEWS_CORRECTION"
    __tablename__ = "oracle_news_corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    correction_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    item_id: Mapped[str] = mapped_column(String(128), index=True)
    original_content_hash: Mapped[str] = mapped_column(String(128))
    new_content_hash: Mapped[str] = mapped_column(String(128))
    reason: Mapped[str] = mapped_column(Text)
    corrected_at: Mapped[float] = mapped_column(Float)

    def seal_object_id(self) -> str:
        return self.correction_id

    def seal_realm_id(self) -> str:
        return "rlm_oracle_plane"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "correction_id": self.correction_id,
            "item_id": self.item_id,
            "original_content_hash": self.original_content_hash,
            "new_content_hash": self.new_content_hash,
            "reason": self.reason,
            "corrected_at": self.corrected_at,
        }
