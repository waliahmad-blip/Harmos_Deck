# -*- coding: utf-8 -*-
"""Oracle news service — fetch, dedup, cluster, seal."""
from __future__ import annotations
import hashlib
import re
import secrets
import time
from typing import Any, Dict, List, Optional
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from harmos.lib.seal import ActorContext, SealWriter
from harmos.lib.seal.guard import TARGETS_KEY
from harmos.lib.seal.mixin import SealedEntityMixin
from harmos.models.oracle_news import (
    OracleNewsItemModel, OracleNewsCorrectionModel,
)


_SEAL_ACTOR = ActorContext(
    actor_type="system",
    actor_id="oracle-news",
    actor_assertion_digest="0" * 128,
)


def _arm(db, obj) -> None:
    db.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())


async def _seal_oracle(session, obj, event_type: str, **extra) -> None:
    session.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())
    for instance in list(session.dirty):
        if isinstance(instance, SealedEntityMixin):
            session.info.setdefault(TARGETS_KEY, set()).add(instance.seal_key())
    payload = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(session).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)


def _content_hash(headline: str, summary: str, url: str) -> str:
    body = f"{headline}\x00{summary}\x00{url}".encode("utf-8")
    return hashlib.sha512(body).hexdigest()


def _normalize_headline(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", h.lower()).strip()


def _cluster_key(headline: str) -> str:
    """Cluster by first 6 normalized words — one story, many outlets."""
    words = _normalize_headline(headline).split()[:6]
    return hashlib.sha512(" ".join(words).encode()).hexdigest()[:16]


class OracleNewsService:
    """Fetch, dedup, cluster, seal news items."""

    async def fetch_and_seal(
        self, db: AsyncSession, *, topic: str = "general",
        limit: int = 20, since: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Fetch from upstream, dedup, cluster, seal. Returns feed_mode."""
        # Try live fetch; fall back to seed
        items_raw, feed_mode, reason = await self._fetch_upstream(topic, limit)
        now = time.time()
        sealed = []
        cluster_map = {}

        # Dedup against DB: fetch existing content_hashes for this topic
        existing = (await db.execute(
            select(OracleNewsItemModel.content_hash).where(
                OracleNewsItemModel.topic == topic)
        )).scalars().all()
        seen_hashes = set(existing)

        for raw in items_raw:
            ch = _content_hash(raw["headline"], raw.get("summary", ""), raw["url"])
            if ch in seen_hashes:
                continue
            seen_hashes.add(ch)

            ck = _cluster_key(raw["headline"])
            cluster_id = cluster_map.get(ck)
            duplicate_of = None
            if cluster_id is not None:
                duplicate_of = cluster_id
            else:
                cluster_id = f"clu_{ck}"
                cluster_map[ck] = cluster_id

            item_id = f"nws_{secrets.token_hex(8)}"
            receipt_id = f"rcp_{secrets.token_hex(8)}"
            leaf_hash = hashlib.sha512(
                f"{item_id}\x00{ch}".encode()).hexdigest()

            row = OracleNewsItemModel(
                item_id=item_id,
                receipt_id=receipt_id,
                headline=raw["headline"][:512],
                summary=raw.get("summary", "")[:2000],
                url=raw["url"][:1024],
                publisher=raw.get("publisher", "unknown")[:256],
                source_tier=raw.get("source_tier", "t3"),
                author=raw.get("author"),
                published_at=float(raw.get("published_at", now)),
                retrieved_at=now,
                topic=topic,
                assets=raw.get("assets", []),
                stance=raw.get("stance", "neutral"),
                content_hash=ch,
                leaf_hash=leaf_hash,
                cluster_id=cluster_id,
                duplicate_of=duplicate_of,
                body_excerpt=raw.get("body_excerpt", "")[:2000],
                feed_mode=feed_mode,
                created_at=now,
            )
            db.add(row)
            await db.flush()
            await _seal_oracle(db, row, "ORACLE_NEWS_ITEM_SEALED",
                               content_hash=ch, topic=topic,
                               feed_mode=feed_mode)
            sealed.append(row)

        return {
            "feed_mode": feed_mode,
            "reason": reason,
            "items": sealed,
        }

    async def _fetch_upstream(
        self, topic: str, limit: int,
    ) -> tuple[List[Dict[str, Any]], str, Optional[str]]:
        """Fetch from upstream. Returns (items, feed_mode, reason)."""
        try:
            import httpx
            # Placeholder upstream — replace with real RSS/API
            # For now: return seed with honest feed_mode
            return self._seed_items(topic, limit), "seed", "no upstream configured"
        except Exception as exc:
            return [], "live", f"upstream failed: {type(exc).__name__}"

    def _seed_items(self, topic: str, limit: int) -> List[Dict[str, Any]]:
        """Seed items — honest feed_mode='seed'."""
        now = time.time()
        return [
            {
                "headline": f"Seed headline {i} for {topic}",
                "summary": f"Seed summary {i}",
                "url": f"https://example.com/seed/{i}",
                "publisher": "seed",
                "source_tier": "t5",
                "published_at": now - i * 3600,
                "retrieved_at": now,
                "topic": topic,
                "assets": [],
                "stance": "neutral",
            }
            for i in range(min(limit, 5))
        ]

    async def list_items(
        self, db: AsyncSession, *, limit: int = 20,
        since: Optional[float] = None, topic: Optional[str] = None,
        cursor: Optional[str] = None,
    ) -> Dict[str, Any]:
        """List sealed items, newest first."""
        q = select(OracleNewsItemModel)
        if since is not None:
            q = q.where(OracleNewsItemModel.published_at >= since)
        if topic:
            q = q.where(OracleNewsItemModel.topic == topic)
        q = q.order_by(desc(OracleNewsItemModel.published_at)).limit(limit)
        rows = (await db.execute(q)).scalars().all()

        feed_mode = rows[0].feed_mode if rows else "seed"
        reason = None if feed_mode == "live" else "seed data"
        next_cursor = None
        if len(rows) == limit:
            next_cursor = f"{rows[-1].published_at}:{rows[-1].item_id}"

        return {
            "as_of": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "base_topic": topic or "general",
            "next_cursor": next_cursor,
            "feed_mode": feed_mode,
            "reason": reason,
            "items": [r.to_dict() for r in rows],
        }

    async def get_item(
        self, db: AsyncSession, item_id: str,
    ) -> Optional[Dict[str, Any]]:
        row = (await db.execute(
            select(OracleNewsItemModel).where(
                OracleNewsItemModel.item_id == item_id)
        )).scalars().first()
        if row is None:
            return None
        corrections = (await db.execute(
            select(OracleNewsCorrectionModel).where(
                OracleNewsCorrectionModel.item_id == item_id)
            .order_by(OracleNewsCorrectionModel.corrected_at)
        )).scalars().all()
        d = row.to_dict()
        d["body_excerpt"] = row.body_excerpt
        d["corrections"] = [c.to_dict() for c in corrections]
        return d


oracle_news_service = OracleNewsService()
