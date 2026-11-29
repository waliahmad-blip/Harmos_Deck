# -*- coding: utf-8 -*-
"""Oracle news service — fetch, dedup, cluster, seal."""
from __future__ import annotations
import hashlib
import re
import secrets
import time
from typing import Any, Dict, List, Optional
from sqlalchemy import select, desc, func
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
    """Seal an oracle transition. Caller owns the transaction.

    Arms the object for the guard (mutation check) AND removes covered
    objects from creation tracking (commit check). The guard's _unsealed
    set accumulates new sealed objects at flush time and is never cleared
    automatically — _before_commit raises if it's non-empty. After
    SealWriter.append, the leaf exists, so any object in _unsealed whose
    seal_key is in TARGETS is covered and must be discarded.
    """
    from harmos.lib.seal import SealWriter
    from harmos.lib.seal.guard import TARGETS_KEY, _unsealed
    from harmos.lib.seal.mixin import SealedEntityMixin
    session.info.setdefault(TARGETS_KEY, set()).add(obj.seal_key())
    for instance in list(session.dirty):
        if isinstance(instance, SealedEntityMixin):
            session.info.setdefault(TARGETS_KEY, set()).add(instance.seal_key())
    payload = {"object_id": obj.seal_object_id()}
    for k, v in extra.items():
        payload[k] = v if isinstance(v, str) else str(v)
    await SealWriter(session).append(
        obj, event_type=event_type, actor=_SEAL_ACTOR, payload=payload)
    # The leaf now exists — discard covered objects from creation tracking
    targets = session.info.get(TARGETS_KEY, set())
    unsealed = _unsealed(session)
    covered = {o for o in unsealed if o.seal_key() in targets}
    unsealed -= covered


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


    async def correct_item(
        self, db: AsyncSession, *, item_id: str, reason: str,
        new_headline: Optional[str] = None,
        new_summary: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Append-only correction. Original content_hash preserved in
        correction row. Item updated, but history is never lost."""
        item = (await db.execute(
            select(OracleNewsItemModel).where(
                OracleNewsItemModel.item_id == item_id)
        )).scalars().first()
        if item is None:
            raise ValueError(f"item {item_id} not found")

        original_hash = item.content_hash
        final_headline = (new_headline or item.headline)[:512]
        final_summary = (new_summary or item.summary)[:2000]
        new_hash = _content_hash(final_headline, final_summary, item.url)

        if new_hash == original_hash:
            raise ValueError("correction produces identical content_hash")

        correction_id = f"cor_{secrets.token_hex(8)}"
        correction = OracleNewsCorrectionModel(
            correction_id=correction_id,
            item_id=item_id,
            original_content_hash=original_hash,
            new_content_hash=new_hash,
            reason=reason[:2000],
            corrected_at=time.time(),
        )
        db.add(correction)
        await db.flush()
        await _seal_oracle(db, correction, "ORACLE_NEWS_CORRECTION_SEALED",
                           original_hash=original_hash,
                           new_hash=new_hash,
                           reason=reason[:200])

        _arm(db, item)
        item.headline = final_headline
        item.summary = final_summary
        item.content_hash = new_hash
        await _seal_oracle(db, item, "ORACLE_NEWS_ITEM_CORRECTED",
                           original_hash=original_hash,
                           new_hash=new_hash,
                           correction_id=correction_id)

        return correction.to_dict()

    async def _fetch_upstream(
        self, topic: str, limit: int,
    ) -> tuple[List[Dict[str, Any]], str, Optional[str]]:
        """Fetch from upstream RSS. Returns (items, feed_mode, reason).

        feed_mode:
          - "live": RSS fetched + parsed successfully
          - "seed": HARMOS_NEWS_RSS_URL not set, or fetch failed
        """
        import os
        rss_url = os.environ.get("HARMOS_NEWS_RSS_URL")
        if not rss_url:
            return self._seed_items(topic, limit), "seed", \
                "HARMOS_NEWS_RSS_URL not set — using seed items"

        try:
            import httpx
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(rss_url)
            if resp.status_code != 200:
                return [], "live", f"upstream HTTP {resp.status_code}"
            items = self._parse_rss(resp.text, topic, limit)
            if not items:
                return [], "live", "upstream returned no items"
            return items, "live", None
        except Exception as exc:
            return [], "live", f"upstream failed: {type(exc).__name__}: {str(exc)[:100]}"

    def _parse_rss(
        self, xml_text: str, topic: str, limit: int,
    ) -> List[Dict[str, Any]]:
        """Parse RSS 2.0 or Atom. Returns list of raw item dicts."""
        import xml.etree.ElementTree as ET
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return []

        items = []
        # RSS 2.0: <rss><channel><item>
        for item in root.iter("item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            desc = (item.findtext("description") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            if not title or not link:
                continue
            items.append({
                "headline": title[:512],
                "summary": desc[:2000],
                "url": link[:1024],
                "publisher": self._extract_publisher(link),
                "source_tier": "t3",
                "published_at": self._parse_pubdate(pub_date),
                "retrieved_at": time.time(),
                "topic": topic,
                "assets": [],
                "stance": "neutral",
            })
            if len(items) >= limit:
                break

        # Atom: <feed><entry>
        if not items:
            for entry in root.iter("{http://www.w3.org/2005/Atom}entry"):
                title = (entry.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
                link_el = entry.find("{http://www.w3.org/2005/Atom}link")
                link = link_el.get("href", "") if link_el is not None else ""
                summary = (entry.findtext("{http://www.w3.org/2005/Atom}summary") or "").strip()
                pub = (entry.findtext("{http://www.w3.org/2005/Atom}published") or "").strip()
                if not title or not link:
                    continue
                items.append({
                    "headline": title[:512],
                    "summary": summary[:2000],
                    "url": link[:1024],
                    "publisher": self._extract_publisher(link),
                    "source_tier": "t3",
                    "published_at": self._parse_pubdate(pub),
                    "retrieved_at": time.time(),
                    "topic": topic,
                    "assets": [],
                    "stance": "neutral",
                })
                if len(items) >= limit:
                    break

        return items

    def _extract_publisher(self, url: str) -> str:
        from urllib.parse import urlparse
        try:
            host = urlparse(url).hostname or ""
            return host.replace("www.", "")[:256] or "unknown"
        except Exception:
            return "unknown"

    def _parse_pubdate(self, s: str) -> float:
        if not s:
            return time.time()
        try:
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(s).timestamp()
        except Exception:
            pass
        try:
            from datetime import datetime
            return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
        except Exception:
            return time.time()


    async def health(self, db: AsyncSession) -> Dict[str, Any]:
        """Feed health — what the frontend needs to render LIVE vs SEED honestly."""
        import os
        total = int((await db.execute(
            select(func.count(OracleNewsItemModel.id))
        )).scalar_one())
        latest = (await db.execute(
            select(OracleNewsItemModel).order_by(
                desc(OracleNewsItemModel.retrieved_at)).limit(1)
        )).scalars().first()
        rss_url = os.environ.get("HARMOS_NEWS_RSS_URL")
        return {
            "feed_mode": latest.feed_mode if latest else "seed",
            "upstream_configured": bool(rss_url),
            "upstream_url_masked": (
                rss_url.split("//")[-1].split("/")[0] if rss_url else None),
            "item_count": total,
            "last_fetch_at": latest.retrieved_at if latest else None,
            "last_fetch_iso": (
                time.strftime("%Y-%m-%dT%H:%M:%SZ",
                              time.gmtime(latest.retrieved_at))
                if latest else None),
            "as_of": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }


oracle_news_service = OracleNewsService()
