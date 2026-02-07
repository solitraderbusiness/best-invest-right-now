"""News website collector using httpx + BeautifulSoup.

Scrapes headlines and article summaries from Iranian and international financial news sites.
"""

from __future__ import annotations

import logging

import httpx
from bs4 import BeautifulSoup

from iran_intel.collectors.base import BaseCollector, CollectedItem
from iran_intel.storage.models import SourceType

logger = logging.getLogger(__name__)

# Default news sites to scrape (headline + summary extraction)
DEFAULT_NEWS_SOURCES: dict[str, dict] = {
    # Iranian sources
    "https://www.irna.ir/service/economic": {
        "name": "IRNA Economy",
        "lang": "fa",
        "headline_selector": "li.news a",
    },
    "https://www.isna.ir/service/Economy": {
        "name": "ISNA Economy",
        "lang": "fa",
        "headline_selector": "li.items a",
    },
    "https://www.tasnimnews.com/fa/economy": {
        "name": "Tasnim Economy",
        "lang": "fa",
        "headline_selector": "article a",
    },
    # International sources
    "https://financialtribune.com/": {
        "name": "Financial Tribune",
        "lang": "en",
        "headline_selector": "h2 a, h3 a",
    },
    "https://www.al-monitor.com/iran": {
        "name": "Al-Monitor Iran",
        "lang": "en",
        "headline_selector": "h2 a, h3 a",
    },
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,fa;q=0.8",
}


class NewsCollector(BaseCollector):
    """Scrapes news headlines from configured websites."""

    def __init__(self) -> None:
        super().__init__("news", SourceType.NEWS)

    async def is_available(self) -> bool:
        return True  # Always available (just needs internet)

    async def collect(self, sources: list[str]) -> list[CollectedItem]:
        """Collect headlines from news websites.

        `sources` can be URLs. If a URL matches DEFAULT_NEWS_SOURCES, use its config;
        otherwise, use generic headline extraction.
        """
        items: list[CollectedItem] = []

        # Merge explicit sources with defaults
        urls_to_scrape: dict[str, dict] = dict(DEFAULT_NEWS_SOURCES)
        for url in sources:
            if url not in urls_to_scrape:
                urls_to_scrape[url] = {
                    "name": url,
                    "lang": "en",
                    "headline_selector": "h1 a, h2 a, h3 a, article a",
                }

        async with httpx.AsyncClient(
            headers=HEADERS, timeout=20.0, follow_redirects=True
        ) as client:
            for url, config in urls_to_scrape.items():
                try:
                    resp = await client.get(url)
                    resp.raise_for_status()
                    soup = BeautifulSoup(resp.text, "html.parser")
                    headlines = soup.select(config["headline_selector"])

                    for tag in headlines[:15]:
                        text = tag.get_text(strip=True)
                        if len(text) < 10:
                            continue
                        href = tag.get("href", "")
                        if href and not href.startswith("http"):
                            # Resolve relative URLs
                            from urllib.parse import urljoin

                            href = urljoin(url, href)

                        items.append(
                            CollectedItem(
                                source_type=SourceType.NEWS,
                                source_name=config["name"],
                                content=text,
                                author=None,
                                source_url=href or url,
                                language=config.get("lang", "en"),
                            )
                        )
                except httpx.HTTPStatusError as e:
                    logger.warning(f"HTTP {e.response.status_code} from {url}")
                except Exception as e:
                    logger.error(f"Error scraping {url}: {e}")

        logger.info(f"News collector gathered {len(items)} items.")
        return items
