"""Twitter/X collector using Tweepy v2 API.

Monitors specified accounts and keyword searches for Iran-related investment signals.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import tweepy

from iran_intel.collectors.base import BaseCollector, CollectedItem
from iran_intel.storage.models import SourceType

logger = logging.getLogger(__name__)

# Keywords the bot uses to find relevant tweets beyond the followed accounts.
IRAN_SEARCH_QUERIES = [
    "Iran economy",
    "Iran sanctions",
    "Iran investment",
    "Iran rial",
    "Iran oil",
    "Iran gold",
    "Iran inflation",
    "Iran stock market",
    "Iran agriculture",
    "Iran real estate",
    "Iran export",
    "Iran import",
    "بورس ایران",
    "اقتصاد ایران",
    "تحریم ایران",
    "دلار ایران",
    "طلا ایران",
]


class TwitterCollector(BaseCollector):
    """Collects tweets from specified accounts and Iran-related keyword searches."""

    def __init__(self, bearer_token: str) -> None:
        super().__init__("twitter", SourceType.TWITTER)
        self.bearer_token = bearer_token
        self.client: tweepy.Client | None = None

    async def is_available(self) -> bool:
        if not self.bearer_token:
            return False
        try:
            self.client = tweepy.Client(bearer_token=self.bearer_token, wait_on_rate_limit=True)
            return True
        except Exception as e:
            logger.warning(f"Twitter client init failed: {e}")
            return False

    def _ensure_client(self) -> tweepy.Client:
        if self.client is None:
            self.client = tweepy.Client(
                bearer_token=self.bearer_token, wait_on_rate_limit=True
            )
        return self.client

    async def collect(self, sources: list[str]) -> list[CollectedItem]:
        """Collect tweets from user handles and keyword searches.

        `sources` should be a list of Twitter usernames (without @).
        """
        items: list[CollectedItem] = []
        client = self._ensure_client()

        # 1) Collect from specified user timelines
        for username in sources:
            try:
                user_resp = client.get_user(username=username)
                if not user_resp or not user_resp.data:
                    continue
                user_id = user_resp.data.id
                since = datetime.now(timezone.utc) - timedelta(hours=1)
                tweets = client.get_users_tweets(
                    id=user_id,
                    max_results=10,
                    start_time=since.isoformat(),
                    tweet_fields=["created_at", "text", "lang"],
                )
                if tweets and tweets.data:
                    for tweet in tweets.data:
                        items.append(
                            CollectedItem(
                                source_type=SourceType.TWITTER,
                                source_name=f"@{username}",
                                content=tweet.text,
                                author=username,
                                source_url=f"https://x.com/{username}/status/{tweet.id}",
                                language=getattr(tweet, "lang", None),
                            )
                        )
            except tweepy.TooManyRequests:
                logger.warning("Twitter rate limit hit, pausing user timeline fetch.")
                break
            except Exception as e:
                logger.error(f"Error fetching tweets from @{username}: {e}")

        # 2) Keyword search for discovery
        for query in IRAN_SEARCH_QUERIES[:5]:  # Limit to avoid rate limits
            try:
                results = client.search_recent_tweets(
                    query=query,
                    max_results=10,
                    tweet_fields=["created_at", "text", "author_id", "lang"],
                )
                if results and results.data:
                    for tweet in results.data:
                        items.append(
                            CollectedItem(
                                source_type=SourceType.TWITTER,
                                source_name=f"search:{query}",
                                content=tweet.text,
                                author=str(tweet.author_id),
                                source_url=f"https://x.com/i/status/{tweet.id}",
                                language=getattr(tweet, "lang", None),
                            )
                        )
            except tweepy.TooManyRequests:
                logger.warning("Twitter rate limit hit during search, stopping.")
                break
            except Exception as e:
                logger.error(f"Error searching Twitter for '{query}': {e}")

        logger.info(f"Twitter collector gathered {len(items)} items.")
        return items
