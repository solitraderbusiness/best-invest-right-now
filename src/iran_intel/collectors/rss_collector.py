"""RSS/Atom feed collector using feedparser.

Monitors RSS feeds from news sites, blogs, and institutional publications.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import feedparser
import httpx

from iran_intel.collectors.base import BaseCollector, CollectedItem
from iran_intel.storage.models import SourceType

logger = logging.getLogger(__name__)

# Default RSS feeds for Iran economy and global macro
DEFAULT_RSS_FEEDS: dict[str, str] = {
    # International
    "https://feeds.reuters.com/reuters/businessNews": "Reuters Business",
    "https://feeds.bbci.co.uk/news/business/rss.xml": "BBC Business",
    "https://www.ft.com/?format=rss": "Financial Times",
    "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml": "NYT Business",
    # Oil / Commodities
    "https://oilprice.com/rss/main": "OilPrice",
    # Iran-focused
    "https://financialtribune.com/rss": "Financial Tribune RSS",
    "https://www.al-monitor.com/rss": "Al-Monitor RSS",
}


class RSSCollector(BaseCollector):
    """Collects articles from RSS/Atom feeds."""

    def __init__(self) -> None:
        super().__init__("rss", SourceType.RSS)

    async def is_available(self) -> bool:
        return True

    async def collect(self, sources: list[str]) -> list[CollectedItem]:
        """Collect entries from RSS feeds.

        `sources` should be RSS feed URLs. They are merged with the default feeds.
        """
        items: list[CollectedItem] = []
        cutoff = datetime.now(timezone.utc) - timedelta(hours=2)

        # Merge user sources with defaults
        feeds: dict[str, str] = dict(DEFAULT_RSS_FEEDS)
        for url in sources:
            if url not in feeds:
                feeds[url] = url  # Use URL as name if not in defaults

        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            for feed_url, feed_name in feeds.items():
                try:
                    resp = await client.get(feed_url)
                    parsed = feedparser.parse(resp.text)
                    for entry in parsed.entries[:10]:
                        # Check publication date if available
                        published = entry.get("published_parsed") or entry.get("updated_parsed")
                        if published:
                            pub_dt = datetime(*published[:6], tzinfo=timezone.utc)
                            if pub_dt < cutoff:
                                continue

                        title = entry.get("title", "")
                        summary = entry.get("summary", "")
                        content = f"{title}. {summary}" if summary else title
                        if len(content.strip()) < 10:
                            continue

                        items.append(
                            CollectedItem(
                                source_type=SourceType.RSS,
                                source_name=feed_name,
                                content=content[:2000],  # Cap length
                                author=entry.get("author"),
                                source_url=entry.get("link"),
                                language="en",
                            )
                        )
                except Exception as e:
                    logger.error(f"Error fetching RSS feed {feed_url}: {e}")

        logger.info(f"RSS collector gathered {len(items)} items.")
        return items
